import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from app import create_app, db
from app.models.user import User


class GoogleAuthTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app({
            "TESTING": True, "APP_ENV": "development",
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "SECRET_KEY": "isolated-test-secret-at-least-32-characters",
            "JWT_SECRET_KEY": "isolated-jwt-secret-at-least-32-characters",
            "JWT_TOKEN_LOCATION": ["cookies"], "JWT_COOKIE_CSRF_PROTECT": True,
            "BCRYPT_LOG_ROUNDS": 4, "RATELIMIT_ENABLED": False,
            "FRONTEND_URL": "http://localhost:5173",
            "GOOGLE_CLIENT_ID": "test-client", "GOOGLE_CLIENT_SECRET": "test-secret",
        })
        self.context = self.app.app_context()
        self.context.push()
        db.create_all()
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.context.pop()

    def start(self):
        response = self.client.get("/auth/google/start")
        self.assertEqual(response.status_code, 303)
        params = parse_qs(urlsplit(response.location).query)
        self.assertEqual(params["redirect_uri"], ["http://localhost:5173/api/auth/google/callback"])
        self.assertEqual(params["code_challenge_method"], ["S256"])
        self.assertIn("HttpOnly", response.headers.get("Set-Cookie"))
        return params

    def complete(self, params, *, email="new@example.com", subject="google-123", **claim_changes):
        claims = {
            "sub": subject, "email": email, "email_verified": True,
            "nonce": params["nonce"][0], "given_name": "New", "family_name": "Person",
        }
        claims.update(claim_changes)
        with patch("app.routes.google_auth.requests.post") as exchange, patch(
            "app.routes.google_auth.google_id_token.verify_oauth2_token", return_value=claims
        ):
            exchange.return_value.json.return_value = {"id_token": "verified-by-mock"}
            result = self.client.get("/auth/google/callback", query_string={
                "state": params["state"][0], "code": "authorization-code",
            })
            self.assertEqual(exchange.call_args.args[0], "https://oauth2.googleapis.com/token")
            self.assertEqual(exchange.call_args.kwargs["data"]["redirect_uri"], params["redirect_uri"][0])
        return result

    def test_google_signin_creates_session_and_user(self):
        result = self.complete(self.start())
        self.assertEqual(result.status_code, 303)
        self.assertEqual(result.location, "http://localhost:5173/auth/google/complete")
        self.assertIsNotNone(self.client.get_cookie("access_token_cookie"))
        self.assertIsNone(self.client.get_cookie("google_oauth_flow"))
        profile = self.client.get("/profile")
        self.assertEqual(profile.status_code, 200)
        self.assertEqual(profile.json["user"]["email"], "new@example.com")
        self.assertTrue(profile.json["user"]["google_connected"])
        self.assertIsNotNone(db.session.get(User, 1).financial_settings)

    def test_invalid_state_does_not_exchange_code(self):
        self.start()
        with patch("app.routes.google_auth.requests.post") as exchange:
            result = self.client.get("/auth/google/callback?state=wrong&code=test")
        exchange.assert_not_called()
        self.assertIn("google_error=failed", result.location)

    def test_invalid_nonce_is_rejected(self):
        result = self.complete(self.start(), nonce="wrong")
        self.assertIn("google_error=failed", result.location)
        self.assertIsNone(self.client.get_cookie("access_token_cookie"))

    def test_existing_email_requires_explicit_link(self):
        signup = self.client.post("/signup", json={
            "first_name": "Existing", "last_name": "Person", "email": "new@example.com",
            "password": "long-password-for-testing",
        })
        self.assertEqual(signup.status_code, 201)
        result = self.complete(self.start())
        self.assertIn("google_error=link_required", result.location)
        self.assertIsNone(db.session.get(User, 1).google_sub)

    def test_account_owner_can_link_then_sign_in(self):
        self.client.post("/signup", json={
            "first_name": "Existing", "last_name": "Person", "email": "new@example.com",
            "password": "long-password-for-testing",
        })
        login = self.client.post("/login", json={
            "email": "new@example.com", "password": "long-password-for-testing",
        })
        self.assertEqual(login.status_code, 200)
        csrf = self.client.get_cookie("csrf_access_token").value
        start = self.client.post("/auth/google/link/start", json={}, headers={"X-CSRF-TOKEN": csrf})
        self.assertEqual(start.status_code, 200)
        params = parse_qs(urlsplit(start.json["authorization_url"]).query)
        result = self.complete(params)
        self.assertIn("google_linked=1", result.location)
        self.assertEqual(db.session.get(User, 1).google_sub, "google-123")
        self.client.post("/logout", json={}, headers={"X-CSRF-TOKEN": csrf})
        result = self.complete(self.start())
        self.assertEqual(result.location, "http://localhost:5173/auth/google/complete")
        self.assertEqual(db.session.query(User).count(), 1)


if __name__ == "__main__":
    unittest.main()
