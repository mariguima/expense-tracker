"""Serve the built React app beside the Flask API on one origin."""
from pathlib import Path

from flask import Flask, abort, request, send_from_directory
from werkzeug.middleware.dispatcher import DispatcherMiddleware


FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"

FRONTEND_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self'; "
        "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cache-Control": "no-store",
}


def create_frontend_app(dist_dir=FRONTEND_DIST, production=False):
    dist_dir = Path(dist_dir).resolve()
    if not (dist_dir / "index.html").is_file():
        raise RuntimeError("Build the React frontend before starting the production server.")

    frontend = Flask(
        "expense_tracker_frontend",
        static_folder=str(dist_dir / "assets"),
        static_url_path="/assets",
    )

    @frontend.after_request
    def add_security_headers(response):
        response.headers.update(FRONTEND_HEADERS)
        if production:
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        return response

    @frontend.get("/")
    @frontend.get("/<path:path>")
    def serve_frontend(path=""):
        if path:
            file_path = dist_dir / path
            if file_path.is_file() and file_path.resolve().is_relative_to(dist_dir):
                return send_from_directory(dist_dir, path)
            # Missing assets must be a real 404, not the React HTML document.
            if "." in Path(path).name:
                abort(404)
        return send_from_directory(dist_dir, "index.html")

    return frontend


def create_application(api_app, dist_dir=FRONTEND_DIST):
    frontend = create_frontend_app(dist_dir, api_app.config["APP_ENV"] == "production")
    return DispatcherMiddleware(frontend.wsgi_app, {"/api": api_app.wsgi_app})
