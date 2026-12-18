"""Expiry Tracking Engine for Personal Document Expiry Reminder System.

Handles date parsing, days remaining calculations, dynamic status derivation,
and date range validation using Python's standard datetime.date.
"""

from datetime import date, datetime
from typing import Optional, Tuple, Dict, Any

STATUS_EXPIRED = "Expired"
STATUS_EXPIRING_SOON = "Expiring Soon"
STATUS_VALID = "Valid"

# Document Categories supported by the application
DOCUMENT_CATEGORIES = [
    "Passport",
    "Driving licence",
    "Vehicle insurance",
    "ID card",
    "Educational certificate",
    "Business permit",
    "Other",
]


def parse_date(date_str: Optional[str]) -> Optional[date]:
    """Parse a date string formatted as YYYY-MM-DD into a datetime.date object."""
    if not date_str:
        return None
    try:
        return datetime.strptime(date_str.strip(), "%Y-%m-%d").date()
    except (ValueError, AttributeError):
        return None


def calculate_days_remaining(expiry_date_val: Any, today: Optional[date] = None) -> int:
    """Calculate the remaining days from today's date to the document's expiry date.
    
    Uses pure date objects to prevent timezone and daylight saving discrepancies.
    """
    if today is None:
        today = date.today()

    if isinstance(expiry_date_val, str):
        parsed = parse_date(expiry_date_val)
        if not parsed:
            raise ValueError(f"Invalid expiry date string: {expiry_date_val}")
        expiry_date_val = parsed
    elif isinstance(expiry_date_val, datetime):
        expiry_date_val = expiry_date_val.date()
    elif not isinstance(expiry_date_val, date):
        raise TypeError("expiry_date_val must be a date, datetime, or YYYY-MM-DD string")

    return (expiry_date_val - today).days


def derive_status(days_remaining: int) -> str:
    """Derive document status automatically based on days remaining.
    
    Status Rules:
    - Expired: expiry date is before today (days_remaining < 0)
    - Expiring Soon: expiry date is today or within the next 30 days (0 <= days_remaining <= 30)
    - Valid: expiry date is more than 30 days away (days_remaining > 30)
    """
    if days_remaining < 0:
        return STATUS_EXPIRED
    elif days_remaining <= 30:
        return STATUS_EXPIRING_SOON
    else:
        return STATUS_VALID


def get_status_badge_class(status: str) -> str:
    """Return CSS badge class corresponding to document status."""
    if status == STATUS_VALID:
        return "badge-valid"
    elif status == STATUS_EXPIRING_SOON:
        return "badge-expiring"
    elif status == STATUS_EXPIRED:
        return "badge-expired"
    return "badge-secondary"


def get_expiry_message(days_remaining: int) -> str:
    """Return user-friendly descriptive message for document expiry."""
    if days_remaining < 0:
        days_ago = abs(days_remaining)
        return f"Expired {days_ago} day{'s' if days_ago != 1 else ''} ago"
    elif days_remaining == 0:
        return "Expires today"
    elif days_remaining == 1:
        return "Expires tomorrow (1 day remaining)"
    else:
        return f"{days_remaining} days remaining"


def validate_document_dates(
    issue_date_str: Optional[str],
    expiry_date_str: Optional[str]
) -> Tuple[bool, Optional[str]]:
    """Validate issue and expiry dates.
    
    Rules:
    - Expiry date is required and must follow YYYY-MM-DD format.
    - If issue date is provided, it must follow YYYY-MM-DD format.
    - Issue date must not be later than expiry date.
    """
    if not expiry_date_str or not expiry_date_str.strip():
        return False, "Expiry date is required."

    exp_date = parse_date(expiry_date_str)
    if not exp_date:
        return False, "Expiry date is invalid. Please use YYYY-MM-DD format."

    if issue_date_str and issue_date_str.strip():
        iss_date = parse_date(issue_date_str)
        if not iss_date:
            return False, "Issue date is invalid. Please use YYYY-MM-DD format."
        if iss_date > exp_date:
            return False, "Issue date cannot be later than the expiry date."

    return True, None


def enrich_document(doc_data: Any, today: Optional[date] = None) -> Dict[str, Any]:
    """Enrich document dictionary with dynamically calculated expiry metrics.
    
    Accepts sqlite3.Row or dict and returns a clean dictionary.
    """
    if hasattr(doc_data, "keys"):
        doc = dict(doc_data)
    else:
        doc = dict(doc_data)

    expiry_str = doc.get("expiry_date")
    if expiry_str:
        try:
            days_remaining = calculate_days_remaining(expiry_str, today=today)
            status = derive_status(days_remaining)
            badge_class = get_status_badge_class(status)
            message = get_expiry_message(days_remaining)
        except Exception:
            days_remaining = 0
            status = "Unknown"
            badge_class = "badge-secondary"
            message = "Unknown expiry"
    else:
        days_remaining = 0
        status = "Unknown"
        badge_class = "badge-secondary"
        message = "No expiry date"

    doc["days_remaining"] = days_remaining
    doc["status"] = status
    doc["badge_class"] = badge_class
    doc["expiry_message"] = message

    return doc
