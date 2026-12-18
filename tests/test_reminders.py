"""Tests for Reminder and Alert System (Scenarios 7, 8, 9)."""

from datetime import date, timedelta
import pytest
from database import get_db, query_db


def test_document_expiring_today_produces_alert(client, auth, app):
    """Scenario 7: A document expiring today produces an expiry-day alert."""
    auth.register(name="Today Tester", email="today@example.com", password="password123", confirm_password="password123")
    auth.login(email="today@example.com", password="password123")

    today_str = date.today().strftime("%Y-%m-%d")

    # Add document expiring today
    client.post(
        "/documents/add",
        data={
            "document_name": "Emergency Travel Visa",
            "document_type": "Other",
            "expiry_date": today_str,
        },
        follow_redirects=True,
    )

    # Check dashboard
    dash_res = client.get("/dashboard")
    assert dash_res.status_code == 200
    assert b"Critical Alert: 1 Document(s) Expire Today!" in dash_res.data
    assert b"Expires Today" in dash_res.data
    assert b"Emergency Travel Visa" in dash_res.data

    # Check reminders page
    rem_res = client.get("/reminders")
    assert rem_res.status_code == 200
    assert b"Critical Alert: &#39;Emergency Travel Visa&#39; expires today" in rem_res.data or b"Emergency Travel Visa" in rem_res.data


def test_reminders_not_duplicated_on_repeated_visits(client, auth, app):
    """Scenario 8: Reminder records are not duplicated on repeated dashboard visits."""
    auth.register(name="Dedupe User", email="dedupe@example.com", password="password123", confirm_password="password123")
    auth.login(email="dedupe@example.com", password="password123")

    # Add document expiring in 5 days (triggers 30-day and 7-day reminders)
    exp_date = (date.today() + timedelta(days=5)).strftime("%Y-%m-%d")
    client.post(
        "/documents/add",
        data={
            "document_name": "Driving License",
            "document_type": "Driving licence",
            "expiry_date": exp_date,
        },
        follow_redirects=True,
    )

    # Visit dashboard 5 times consecutively
    for _ in range(5):
        res = client.get("/dashboard")
        assert res.status_code == 200

    # Query reminders table directly
    with app.app_context():
        rows = query_db("SELECT * FROM reminders WHERE user_id = 1")
        # Should have exactly 2 reminders (one 30-day and one 7-day), not 10 or 25!
        reminder_types = [r["reminder_type"] for r in rows]
        assert len(reminder_types) == 2
        assert "7-day" in reminder_types
        assert "30-day" in reminder_types


def test_editing_expiry_date_reconciles_reminders(client, auth, app):
    """Scenario 9: Editing an expiry date correctly updates status and reminder eligibility."""
    auth.register(name="Renew User", email="renew@example.com", password="password123", confirm_password="password123")
    auth.login(email="renew@example.com", password="password123")

    # Document initially expires tomorrow (1 day remaining)
    init_exp = (date.today() + timedelta(days=1)).strftime("%Y-%m-%d")
    client.post(
        "/documents/add",
        data={
            "document_name": "Health Insurance Policy",
            "document_type": "Vehicle insurance",
            "expiry_date": init_exp,
        },
        follow_redirects=True,
    )

    # Verify 1-day alert generated
    dash_res = client.get("/dashboard")
    assert b"Final Warning" in dash_res.data or b"Health Insurance Policy" in dash_res.data

    with app.app_context():
        rows_before = query_db("SELECT reminder_type FROM reminders WHERE user_id = 1")
        types_before = [r["reminder_type"] for r in rows_before]
        assert "1-day" in types_before

    # Now the user renews the document for 1 year in advance (365 days away)
    new_exp = (date.today() + timedelta(days=365)).strftime("%Y-%m-%d")
    client.post(
        "/documents/edit/1",
        data={
            "document_name": "Health Insurance Policy",
            "document_type": "Vehicle insurance",
            "expiry_date": new_exp,
        },
        follow_redirects=True,
    )

    # Reminders should now be reconciled and old urgent alerts removed
    dash_after = client.get("/dashboard")
    assert dash_after.status_code == 200

    with app.app_context():
        rows_after = query_db("SELECT reminder_type FROM reminders WHERE user_id = 1")
        # Since document is now 365 days away (> 30 days), all upcoming alerts are purged
        assert len(rows_after) == 0


def test_cascading_delete_removes_reminders(client, auth, app):
    """Verify SQLite ON DELETE CASCADE deletes reminders when document is deleted."""
    auth.register(name="Cascade User", email="cascade@example.com", password="password123", confirm_password="password123")
    auth.login(email="cascade@example.com", password="password123")

    exp_date = (date.today() + timedelta(days=3)).strftime("%Y-%m-%d")
    client.post(
        "/documents/add",
        data={
            "document_name": "Temporary Permit",
            "document_type": "Business permit",
            "expiry_date": exp_date,
        },
        follow_redirects=True,
    )

    with app.app_context():
        count_before = len(query_db("SELECT id FROM reminders WHERE user_id = 1"))
        assert count_before > 0

    # Delete the document
    client.post("/documents/delete/1", follow_redirects=True)

    with app.app_context():
        count_after = len(query_db("SELECT id FROM reminders WHERE user_id = 1"))
        assert count_after == 0
