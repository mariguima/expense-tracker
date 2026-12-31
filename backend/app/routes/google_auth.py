"""Google OpenID Connect sign-in with explicit linking for existing accounts."""
import base64
import hashlib
import re
import secrets
from urllib.parse import urlencode

import requests
from flask import Blueprint, current_app, jsonify, make_response, redirect, request
from flask_jwt_extended import create_access_token, get_jwt_identity, set_access_cookies, verify_jwt_in_request
from flask_jwt_extended.exceptions import JWTExtendedException
from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2 import id_token as google_id_token
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app import bcrypt, db
from app.models.financial_settings import FinancialSettings
from app.models.user import User
from app.security import audit, limiter


google_auth_bp = Blueprint("google_auth", __name__)
FLOW_COOKIE = "google_oauth_flow"
FLOW_AGE_SECONDS = 600
AUTHORIZATION_URL = "https://accounts.google.com/o/oauth2/v2/auth"
# Google's public token endpoint is a URL, not a password.
TOKEN_URL = "https://oauth2.googleapis.com/token"  # nosec B105


def _configured():
    return bool(current_app.config["GOOGLE_CLIENT_ID"] and current_app.config["GOOGLE_CLIENT_SECRET"])


def _frontend_redirect(path, **query):
    url = current_app.config["FRONTEND_URL"].rstrip("/") + path
    if query:
        url += "?" + urlencode(query)
    response = redirect(url, code=303)
    response.delete_cookie(FLOW_COOKIE, path="/", samesite="Lax")
    return response


def _flow_serializer():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="google-oauth-flow")


def _redirect_uri():
    return current_app.config["FRONTEND_URL"].rstrip("/") + "/api/auth/google/callback"


def _start_flow(mode, user_id=None):
    state = secrets.token_urlsafe(32)
    nonce = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).rstrip(b"=").decode("ascii")
    flow = {"state": state, "nonce": nonce, "verifier": verifier, "mode": mode, "user_id": user_id}
    parameters = {
        "client_id": current_app.config["GOOGLE_CLIENT_ID"],
        "redirect_uri": _redirect_uri(),
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "nonce": nonce,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "prompt": "select_account",
    }
    authorization_url = AUTHORIZATION_URL + "?" + urlencode(parameters)
    response = (redirect(authorization_url, code=303) if mode == "signin"
                else make_response(jsonify(authorization_url=authorization_url)))
    response.set_cookie(
        FLOW_COOKIE, _flow_serializer().dumps(flow), max_age=FLOW_AGE_SECONDS,
        httponly=True, secure=current_app.config["APP_ENV"] == "production",
        samesite="Lax", path="/",
    )
    return response


@google_auth_bp.get("/auth/google/start")
@limiter.limit("10 per minute", override_defaults=False)
def start():
    if not _configured():
        return _frontend_redirect("/login", google_error="unavailable")
    return _start_flow("signin")


@google_auth_bp.post("/auth/google/link/start")
@limiter.limit("10 per minute", override_defaults=False)
def link_start():
    if not _configured():
        return jsonify(error="Google sign-in is not configured yet."), 503
    user = db.session.get(User, int(get_jwt_identity()))
    if user is None:
        return jsonify(error="Please sign in again."), 401
    if user.google_sub:
        return jsonify(error="Google is already connected to this account."), 409
    return _start_flow("link", user.id)


def _verified_google_identity(code, flow):
    token_response = requests.post(TOKEN_URL, data={
        "code": code,
        "client_id": current_app.config["GOOGLE_CLIENT_ID"],
        "client_secret": current_app.config["GOOGLE_CLIENT_SECRET"],
        "redirect_uri": _redirect_uri(),
        "grant_type": "authorization_code",
        "code_verifier": flow["verifier"],
    }, timeout=10)
    token_response.raise_for_status()
    token_data = token_response.json()
    token = token_data.get("id_token") if isinstance(token_data, dict) else None
    if not isinstance(token, str):
        raise ValueError("Missing Google ID token")
    claims = google_id_token.verify_oauth2_token(
        token, GoogleRequest(), current_app.config["GOOGLE_CLIENT_ID"], clock_skew_in_seconds=10,
    )
    subject = claims.get("sub")
    email = claims.get("email")
    nonce = claims.get("nonce")
    if (not isinstance(subject, str) or not 1 <= len(subject) <= 255 or
            not isinstance(email, str) or not 1 <= len(email) <= 254 or
            not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email.strip()) or
            claims.get("email_verified") is not True or
            not isinstance(nonce, str) or not secrets.compare_digest(nonce, flow["nonce"])):
        raise ValueError("Google identity was not verified")
    return subject, email.strip().lower(), claims


def _new_user(subject, email, claims):
    first_name = str(claims.get("given_name") or claims.get("name") or email.split("@", 1)[0]).strip()[:255] or "Google"
    last_name = str(claims.get("family_name") or "User").strip()[:255] or "User"
    # Google-only accounts have no usable password until they set one by email reset.
    password_hash = bcrypt.generate_password_hash(secrets.token_urlsafe(48)).decode("utf-8")
    user = User(first_name=first_name, last_name=last_name, email=email,
                password_hash=password_hash, google_sub=subject)
    user.financial_settings = FinancialSettings()
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return None
    return user


@google_auth_bp.get("/auth/google/callback")
@limiter.limit("20 per minute", override_defaults=False)
def callback():
    try:
        flow = _flow_serializer().loads(request.cookies.get(FLOW_COOKIE, ""), max_age=FLOW_AGE_SECONDS)
        state = request.args.get("state", "")
        if not isinstance(flow, dict) or not state or not secrets.compare_digest(state, flow["state"]):
            raise ValueError("Invalid Google login state")
    except (BadSignature, SignatureExpired, KeyError, ValueError, TypeError):
        return _frontend_redirect("/login", google_error="failed")

    failure_path = "/profile" if flow.get("mode") == "link" else "/login"
    if request.args.get("error"):
        return _frontend_redirect(failure_path, google_error="cancelled")
    code = request.args.get("code", "")
    if not code or len(code) > 4096 or not _configured():
        return _frontend_redirect(failure_path, google_error="failed")
    try:
        subject, email, claims = _verified_google_identity(code, flow)
    except (requests.RequestException, GoogleAuthError, ValueError, KeyError, TypeError):
        current_app.logger.warning("Google sign-in verification failed")
        return _frontend_redirect(failure_path, google_error="failed")

    if flow.get("mode") == "link":
        try:
            verify_jwt_in_request()
            user = db.session.get(User, int(get_jwt_identity()))
        except (JWTExtendedException, ValueError, TypeError):
            user = None
        if user is None or user.id != flow.get("user_id"):
            return _frontend_redirect("/login", google_error="expired")
        if user.email.lower() != email:
            return _frontend_redirect("/profile", google_error="email_mismatch")
        other = db.session.execute(select(User).where(User.google_sub == subject)).scalar_one_or_none()
        if other is not None and other.id != user.id:
            return _frontend_redirect("/profile", google_error="already_linked")
        user.google_sub = subject
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            return _frontend_redirect("/profile", google_error="failed")
        audit("google_account_linked", user.id)
        return _frontend_redirect("/profile", google_linked="1")

    user = db.session.execute(select(User).where(User.google_sub == subject)).scalar_one_or_none()
    if user is None:
        existing = db.session.execute(select(User).where(func.lower(User.email) == email)).scalar_one_or_none()
        if existing is not None:
            return _frontend_redirect("/login", google_error="link_required")
        user = _new_user(subject, email, claims)
        if user is None:
            return _frontend_redirect("/login", google_error="failed")
        audit("google_signup_success", user.id)
    else:
        audit("google_login_success", user.id)

    response = _frontend_redirect("/auth/google/complete")
    token = create_access_token(identity=str(user.id))
    set_access_cookies(response, token)
    return response
