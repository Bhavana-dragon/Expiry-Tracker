"""Tests for Expiry Tracking Engine (Scenarios 4, 5, 6)."""

from datetime import date, timedelta
import pytest
from expiry_service import (
    calculate_days_remaining,
    derive_status,
    get_expiry_message,
    validate_document_dates,
    enrich_document,
    STATUS_VALID,
    STATUS_EXPIRING_SOON,
    STATUS_EXPIRED,
)


def test_expiry_date_60_days_away_produces_valid_status():
    """Scenario 4: An expiry date 60 days away produces Valid status."""
    today = date(2026, 1, 1)
    expiry = today + timedelta(days=60)
    
    days = calculate_days_remaining(expiry, today=today)
    assert days == 60
    
    status = derive_status(days)
    assert status == STATUS_VALID
    
    msg = get_expiry_message(days)
    assert "60 days remaining" in msg


def test_expiry_date_20_days_away_produces_expiring_soon_status():
    """Scenario 5: An expiry date 20 days away produces Expiring Soon status."""
    today = date(2026, 1, 1)
    expiry = today + timedelta(days=20)
    
    days = calculate_days_remaining(expiry, today=today)
    assert days == 20
    
    status = derive_status(days)
    assert status == STATUS_EXPIRING_SOON
    
    msg = get_expiry_message(days)
    assert "20 days remaining" in msg


def test_expiry_date_in_past_produces_expired_status():
    """Scenario 6: An expiry date in the past produces Expired status."""
    today = date(2026, 1, 10)
    expiry = today - timedelta(days=5)
    
    days = calculate_days_remaining(expiry, today=today)
    assert days == -5
    
    status = derive_status(days)
    assert status == STATUS_EXPIRED
    
    msg = get_expiry_message(days)
    assert msg == "Expired 5 days ago"


def test_expiry_today_and_tomorrow_messages():
    """Verify special messages for 0 and 1 days remaining."""
    today = date(2026, 5, 1)
    
    # 0 days remaining (Expires today)
    days_today = calculate_days_remaining(today, today=today)
    assert days_today == 0
    assert derive_status(days_today) == STATUS_EXPIRING_SOON
    assert get_expiry_message(days_today) == "Expires today"

    # 1 day remaining (Expires tomorrow)
    days_tomorrow = calculate_days_remaining(today + timedelta(days=1), today=today)
    assert days_tomorrow == 1
    assert derive_status(days_tomorrow) == STATUS_EXPIRING_SOON
    assert "Expires tomorrow" in get_expiry_message(days_tomorrow)


def test_date_range_validation():
    """Test validation preventing issue dates later than expiry dates."""
    # Valid: issue before expiry
    valid, err = validate_document_dates("2025-01-01", "2026-01-01")
    assert valid is True
    assert err is None

    # Valid: same day
    valid, err = validate_document_dates("2026-01-01", "2026-01-01")
    assert valid is True
    assert err is None

    # Invalid: issue date after expiry date
    valid, err = validate_document_dates("2026-06-01", "2026-01-01")
    assert valid is False
    assert "Issue date cannot be later than the expiry date" in err

    # Invalid: empty expiry date
    valid, err = validate_document_dates("2025-01-01", "")
    assert valid is False
    assert "Expiry date is required" in err


def test_enrich_document_helper():
    """Verify enrich_document correctly sets calculated attributes."""
    today = date(2026, 1, 1)
    doc_data = {
        "id": 1,
        "document_name": "Passport",
        "expiry_date": (today + timedelta(days=45)).strftime("%Y-%m-%d"),
    }
    enriched = enrich_document(doc_data, today=today)
    assert enriched["days_remaining"] == 45
    assert enriched["status"] == STATUS_VALID
    assert enriched["badge_class"] == "badge-valid"
