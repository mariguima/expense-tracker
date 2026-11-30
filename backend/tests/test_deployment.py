import tempfile
import unittest
from pathlib import Path

from werkzeug.test import Client
from werkzeug.wrappers import Response

from app import create_app, db
from app.web import create_application


class DeploymentRoutingTest(unittest.TestCase):
    def test_frontend_and_api_share_an_origin_without_crossing_routes(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            dist = Path(temp_dir)
            (dist / "index.html").write_text("<html>Expense Tracker</html>", encoding="utf-8")
            (dist / "assets").mkdir()
            (dist / "assets" / "app.js").write_text("console.log('ready')", encoding="utf-8")
            api = create_app({
                "TESTING": True,
                "APP_ENV": "development",
                "SECRET_KEY": "test-secret-at-least-thirty-two-characters-long",
                "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
                "RATELIMIT_ENABLED": False,
                "JWT_TOKEN_LOCATION": ["cookies"],
            })
            with api.app_context():
                db.create_all()
            client = Client(create_application(api, dist), Response)

            home = client.get("/", buffered=True)
            self.assertEqual(home.status_code, 200)
            self.assertIn(b"Expense Tracker", home.data)
            self.assertIn("script-src 'self'", home.headers["Content-Security-Policy"])
            self.assertEqual(client.get("/signup", buffered=True).status_code, 200)
            self.assertEqual(client.get("/dashboard", buffered=True).status_code, 200)
            self.assertEqual(client.get("/assets/app.js", buffered=True).mimetype, "text/javascript")
            self.assertEqual(client.get("/assets/missing.js", buffered=True).status_code, 404)

            health = client.get("/api/health", buffered=True)
            self.assertEqual(health.status_code, 200)
            self.assertEqual(health.json, {"status": "ok"})
            self.assertEqual(client.get("/api/profile", buffered=True).status_code, 401)
            self.assertEqual(client.get("/api/missing", buffered=True).mimetype, "application/json")

            signup = client.post("/api/signup", json={
                "first_name": "Test", "last_name": "Person",
                "email": "test@example.com", "password": "a-long-local-password-123",
            })
            self.assertEqual(signup.status_code, 201, signup.json)
            login = client.post("/api/login", json={
                "email": "test@example.com", "password": "a-long-local-password-123",
            })
            self.assertEqual(login.status_code, 200, login.json)
            self.assertIn("access_token_cookie", login.headers.get("Set-Cookie", ""))
            profile = client.get("/api/profile")
            self.assertEqual(profile.status_code, 200, profile.json)

            with api.app_context():
                db.session.remove()
                db.drop_all()
                db.engine.dispose()


if __name__ == "__main__":
    unittest.main()
