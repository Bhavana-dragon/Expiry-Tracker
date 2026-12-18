"""Test configuration and fixtures for Personal Document Expiry Reminder System."""

import os
import sys
import tempfile
import pytest

# Ensure root directory is on Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import create_app
from database import init_db



@pytest.fixture
def app():
    """Create and configure a clean Flask application instance for testing."""
    db_fd, db_path = tempfile.mkstemp(suffix=".db")

    app = create_app({
        "TESTING": True,
        "DATABASE": db_path,
        "SECRET_KEY": "test-secret-key-12345",
        "WTF_CSRF_ENABLED": False,  # Disable CSRF in tests for direct post requests
    })

    with app.app_context():
        init_db(db_path)

    yield app

    os.close(db_fd)
    try:
        os.unlink(db_path)
    except OSError:
        pass


@pytest.fixture
def client(app):
    """A test client for sending HTTP requests."""
    return app.test_client()


class AuthActions:
    """Helper methods for authentication actions in tests."""
    def __init__(self, client):
        self._client = client

    def register(self, name="Test User", email="test@example.com", password="password123", confirm_password="password123"):
        return self._client.post(
            "/register",
            data={
                "name": name,
                "email": email,
                "password": password,
                "confirm_password": confirm_password,
            },
            follow_redirects=True,
        )

    def login(self, email="test@example.com", password="password123"):
        return self._client.post(
            "/login",
            data={
                "email": email,
                "password": password,
            },
            follow_redirects=True,
        )

    def logout(self):
        return self._client.post("/logout", follow_redirects=True)


@pytest.fixture
def auth(client):
    return AuthActions(client)
