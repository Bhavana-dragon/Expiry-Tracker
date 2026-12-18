"""Reminder and Alert Service for Personal Document Expiry Reminder System.

Handles automatic generation, reconciliation, deduplication, and retrieval
of in-application document expiry reminders.
"""

from datetime import date
from typing import List, Dict, Any, Optional
from expiry_service import calculate_days_remaining, enrich_document

# Reminder Interval Types
REMINDER_TYPE_EXPIRY_DAY = "expiry-day"
REMINDER_TYPE_1_DAY = "1-day"
REMINDER_TYPE_7_DAY = "7-day"
REMINDER_TYPE_30_DAY = "30-day"

REMINDER_SEVERITY_MAP = {
    REMINDER_TYPE_EXPIRY_DAY: {"label": "Expires Today", "badge": "badge-danger", "order": 1},
    REMINDER_TYPE_1_DAY: {"label": "1 Day Left", "badge": "badge-danger", "order": 2},
    REMINDER_TYPE_7_DAY: {"label": "7 Days Left", "badge": "badge-warning", "order": 3},
    REMINDER_TYPE_30_DAY: {"label": "30 Days Left", "badge": "badge-info", "order": 4},
}


def sync_reminders_for_user(user_id: int, db_conn, today: Optional[date] = None) -> None:
    """Synchronize reminders for all documents owned by user_id.
    
    Generates new reminders where eligible, avoids duplicates via UNIQUE constraints,
    and reconciles reminders when dates have been modified.
    """
    if today is None:
        today = date.today()
    today_str = today.strftime("%Y-%m-%d")

    # Fetch all documents for this user
    cursor = db_conn.execute(
        "SELECT id, document_name, expiry_date FROM documents WHERE user_id = ?",
        (user_id,)
    )
    docs = cursor.fetchall()

    for doc in docs:
        doc_id = doc["id"]
        doc_name = doc["document_name"]
        expiry_str = doc["expiry_date"]

        try:
            days = calculate_days_remaining(expiry_str, today=today)
        except Exception:
            continue

        # Reconcile / prune reminders that no longer match the current days_remaining
        # e.g., if user renewed document (days > 30), remove upcoming alerts
        invalid_types = []
        if days > 30:
            invalid_types = [REMINDER_TYPE_30_DAY, REMINDER_TYPE_7_DAY, REMINDER_TYPE_1_DAY, REMINDER_TYPE_EXPIRY_DAY]
        elif days > 7:
            invalid_types = [REMINDER_TYPE_7_DAY, REMINDER_TYPE_1_DAY, REMINDER_TYPE_EXPIRY_DAY]
        elif days > 1:
            invalid_types = [REMINDER_TYPE_1_DAY, REMINDER_TYPE_EXPIRY_DAY]
        elif days > 0:
            invalid_types = [REMINDER_TYPE_EXPIRY_DAY]
        elif days < 0:
            # Document is already expired; upcoming alerts are no longer active
            invalid_types = [REMINDER_TYPE_30_DAY, REMINDER_TYPE_7_DAY, REMINDER_TYPE_1_DAY, REMINDER_TYPE_EXPIRY_DAY]

        if invalid_types:
            placeholders = ",".join("?" for _ in invalid_types)
            db_conn.execute(
                f"DELETE FROM reminders WHERE document_id = ? AND reminder_type IN ({placeholders})",
                [doc_id] + invalid_types
            )

        # Generate eligible reminders
        eligible = []
        if days == 0:
            eligible.append((
                REMINDER_TYPE_EXPIRY_DAY,
                f"Critical Alert: '{doc_name}' expires today ({expiry_str})! Please take immediate renewal action."
            ))
        elif days == 1:
            eligible.append((
                REMINDER_TYPE_1_DAY,
                f"Final Warning: '{doc_name}' expires tomorrow ({expiry_str})!"
            ))

        if 0 <= days <= 7:
            eligible.append((
                REMINDER_TYPE_7_DAY,
                f"Urgent Reminder: '{doc_name}' expires in {days} day{'s' if days != 1 else ''} ({expiry_str})."
            ))

        if 0 <= days <= 30:
            eligible.append((
                REMINDER_TYPE_30_DAY,
                f"Upcoming Expiry: '{doc_name}' expires in {days} days on {expiry_str}."
            ))

        # Insert eligible reminders if not already recorded (idempotent INSERT OR IGNORE)
        for r_type, msg in eligible:
            db_conn.execute(
                """
                INSERT OR IGNORE INTO reminders 
                (user_id, document_id, reminder_type, reminder_date, message, is_read)
                VALUES (?, ?, ?, ?, ?, 0)
                """,
                (user_id, doc_id, r_type, today_str, msg)
            )

    db_conn.commit()


def get_user_reminders(user_id: int, db_conn, today: Optional[date] = None, unread_only: bool = False) -> List[Dict[str, Any]]:
    """Retrieve all reminders for the user, joined with document details.
    
    Returns list enriched with document metadata and sorted by urgency.
    """
    if today is None:
        today = date.today()

    query = """
        SELECT 
            r.id, r.user_id, r.document_id, r.reminder_type, r.reminder_date, 
            r.message, r.is_read, r.created_at,
            d.document_name, d.document_type, d.expiry_date, d.document_number
        FROM reminders r
        JOIN documents d ON r.document_id = d.id
        WHERE r.user_id = ?
    """
    args = [user_id]

    if unread_only:
        query += " AND r.is_read = 0"

    cursor = db_conn.execute(query, args)
    rows = cursor.fetchall()

    reminders = []
    for row in rows:
        r_dict = dict(row)
        r_type = r_dict["reminder_type"]
        meta = REMINDER_SEVERITY_MAP.get(r_type, {"label": r_type, "badge": "badge-secondary", "order": 99})
        r_dict["severity_label"] = meta["label"]
        r_dict["badge_class"] = meta["badge"]
        r_dict["severity_order"] = meta["order"]

        # Calculate current live days remaining for the referenced document
        try:
            r_dict["days_remaining"] = calculate_days_remaining(r_dict["expiry_date"], today=today)
        except Exception:
            r_dict["days_remaining"] = 0

        reminders.append(r_dict)

    # Sort primarily by severity order (urgent first), then by days remaining
    reminders.sort(key=lambda x: (x["severity_order"], x["days_remaining"]))
    return reminders


def dismiss_reminder(reminder_id: int, user_id: int, db_conn) -> bool:
    """Mark a reminder as dismissed/read or delete it safely with user ownership check."""
    cur = db_conn.execute(
        "UPDATE reminders SET is_read = 1 WHERE id = ? AND user_id = ?",
        (reminder_id, user_id)
    )
    db_conn.commit()
    return cur.rowcount > 0


def delete_reminder(reminder_id: int, user_id: int, db_conn) -> bool:
    """Delete a reminder record safely with user ownership check."""
    cur = db_conn.execute(
        "DELETE FROM reminders WHERE id = ? AND user_id = ?",
        (reminder_id, user_id)
    )
    db_conn.commit()
    return cur.rowcount > 0
