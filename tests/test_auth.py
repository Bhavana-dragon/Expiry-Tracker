"""Tests for User Authentication Module (Scenarios 1, 2, 12)."""

import pytest


def test_user_can_register_login_and_logout(client, auth):
    """Scenario 1: A user can register, log in and log out."""
    # 1. Register
    reg_response = auth.register(
        name="Alice Wonderland",
        email="alice@example.com",
        password="secretpassword123",
        confirm_password="secretpassword123"
    )
    assert reg_response.status_code == 200
    assert b"Registration successful" in reg_response.data

    # 2. Login
    login_response = auth.login(
        email="alice@example.com",
        password="secretpassword123"
    )
    assert login_response.status_code == 200
    assert b"Welcome back, Alice Wonderland" in login_response.data
    assert b"Overview Dashboard" in login_response.data

    # 3. Logout
    logout_response = auth.logout()
    assert logout_response.status_code == 200
    assert b"successfully logged out" in logout_response.data

    # Verify protected route redirects to login after logout
    dash_response = client.get("/dashboard", follow_redirects=True)
    assert b"Please log in to access this page" in dash_response.data


def test_duplicate_email_registration_rejected(client, auth):
    """Scenario 2: Duplicate email registration is rejected."""
    # Register first user
    auth.register(
        name="Bob Builder",
        email="bob@example.com",
        password="password123",
        confirm_password="password123"
    )

    # Attempt to register with the same email
    dup_response = auth.register(
        name="Bob Clone",
        email="bob@example.com",
        password="anotherpassword",
        confirm_password="anotherpassword"
    )
    assert dup_response.status_code == 200
    assert b"An account with this email already exists" in dup_response.data


def test_invalid_registration_and_login_validation_messages(client, auth):
    """Scenario 12: Invalid form submissions produce useful validation messages."""
    # Missing name
    res = auth.register(name="", email="valid@example.com", password="password123", confirm_password="password123")
    assert b"Full name is required" in res.data

    # Invalid email
    res = auth.register(name="User", email="invalidemail", password="password123", confirm_password="password123")
    assert b"A valid email address is required" in res.data

    # Passwords do not match
    res = auth.register(name="User", email="user@example.com", password="password123", confirm_password="mismatch")
    assert b"Password and confirmation password do not match" in res.data

    # Password too short
    res = auth.register(name="User", email="user@example.com", password="123", confirm_password="123")
    assert b"Password must be at least 6 characters long" in res.data

    # Wrong credentials during login
    res = auth.login(email="nonexistent@example.com", password="password123")
    assert b"Invalid email or password" in res.data
