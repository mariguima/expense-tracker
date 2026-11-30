"""WSGI entry point for the combined React and Flask service."""
from run import app as api_app
from app.web import create_application


application = create_application(api_app)
