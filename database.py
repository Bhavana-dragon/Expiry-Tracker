"""Database connection and initialization module for Personal Document Expiry Reminder System.

Handles SQLite connection management, foreign key enforcement,
schema creation, and safe parameterized query execution.
"""

import os
import sqlite3
from flask import current_app, g

SCHEMA = """
-- Users table: stores authenticated user accounts
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Documents table: stores document metadata for each user
CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    document_name TEXT NOT NULL,
    document_type TEXT NOT NULL,
    document_number TEXT,
    issue_date TEXT,
    expiry_date TEXT NOT NULL,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);

-- Reminders table: stores calculated upcoming/today alerts
CREATE TABLE IF NOT EXISTS reminders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    document_id INTEGER NOT NULL,
    reminder_type TEXT NOT NULL, -- '30-day', '7-day', '1-day', 'expiry-day'
    reminder_date TEXT NOT NULL, -- Date string YYYY-MM-DD
    message TEXT NOT NULL,
    is_read INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
    FOREIGN KEY (document_id) REFERENCES documents (id) ON DELETE CASCADE,
    UNIQUE(document_id, reminder_type)
);

-- Performance and lookup indexes
CREATE INDEX IF NOT EXISTS idx_documents_user ON documents(user_id);
CREATE INDEX IF NOT EXISTS idx_documents_expiry ON documents(expiry_date);
CREATE INDEX IF NOT EXISTS idx_reminders_user ON reminders(user_id);
CREATE INDEX IF NOT EXISTS idx_reminders_doc ON reminders(document_id);
"""


def get_db():
    """Retrieve or create an SQLite database connection for the current request.
    
    Enforces foreign key constraints and provides dict-like row access.
    """
    if "db" not in g:
        db_path = current_app.config.get("DATABASE")
        if not db_path:
            db_path = os.path.join(current_app.instance_path, "documents.db")

        # Ensure instance directory exists
        os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)

        g.db = sqlite3.connect(
            db_path,
            detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES
        )
        g.db.row_factory = sqlite3.Row
        # Crucial for SQLite foreign key cascading support
        g.db.execute("PRAGMA foreign_keys = ON;")
    return g.db


def close_db(e=None):
    """Close the database connection at the end of the request."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(db_path=None):
    """Initialize database tables and indexes.
    
    Can be called directly or during Flask application setup.
    """
    if db_path is None:
        db_path = current_app.config.get("DATABASE")
        if not db_path:
            db_path = os.path.join(current_app.instance_path, "documents.db")

    os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON;")
    with conn:
        conn.executescript(SCHEMA)
    conn.close()


def query_db(query, args=(), one=False):
    """Helper function to execute safe parameterized SELECT queries."""
    cur = get_db().execute(query, args)
    rv = cur.fetchall()
    cur.close()
    return (rv[0] if rv else None) if one else rv


def execute_db(query, args=(), commit=True):
    """Helper function to execute safe parameterized INSERT, UPDATE, DELETE queries.
    
    Returns the cursor rowid for INSERT operations.
    """
    db = get_db()
    cur = db.execute(query, args)
    if commit:
        db.commit()
    last_id = cur.lastrowid
    cur.close()
    return last_id
