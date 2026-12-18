"""Flask Application for Personal Document Expiry Reminder System.

Provides user authentication, document CRUD, dynamic expiry tracking,
in-app reminders, responsive status dashboard, and search/filtering.
"""

import os
from functools import wraps
from datetime import date
from flask import (
    Flask, render_template, request, redirect, url_for,
    flash, session, g, abort, jsonify, send_from_directory
)

from werkzeug.security import generate_password_hash, check_password_hash
from flask_wtf.csrf import CSRFProtect, CSRFError

from database import get_db, close_db, init_db, query_db, execute_db
from expiry_service import (
    DOCUMENT_CATEGORIES,
    STATUS_EXPIRED,
    STATUS_EXPIRING_SOON,
    STATUS_VALID,
    enrich_document,
    validate_document_dates,
)
from reminder_service import (
    sync_reminders_for_user,
    get_user_reminders,
    dismiss_reminder,
    delete_reminder,
)

csrf = CSRFProtect()


def create_app(test_config=None):
    """Application factory for Personal Document Expiry Reminder System."""
    app = Flask(__name__, instance_relative_config=True)

    # Configuration defaults
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-secret-key-pbl-project-2026-expiry-tracker"),
        DATABASE=os.path.join(app.instance_path, "documents.db"),
        WTF_CSRF_ENABLED=True,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )

    if test_config is not None:
        app.config.update(test_config)

    # Ensure the instance folder exists
    try:
        os.makedirs(app.instance_path, exist_ok=True)
    except OSError:
        pass

    # Initialize extensions and database teardown
    csrf.init_app(app)
    app.teardown_appcontext(close_db)

    # Initialize SQLite database on startup
    with app.app_context():
        init_db(app.config.get("DATABASE"))

    # -------------------------------------------------------------
    # Context Processors & Decorators
    # -------------------------------------------------------------

    @app.context_processor
    def inject_global_data():
        """Inject common variables into all Jinja2 templates."""
        return {
            "current_user_id": session.get("user_id"),
            "current_user_name": session.get("user_name"),
            "document_categories": DOCUMENT_CATEGORIES,
            "today_date": date.today().strftime("%Y-%m-%d"),
        }

    def login_required(view):
        """Decorator to restrict access to authenticated users only."""
        @wraps(view)
        def wrapped_view(**kwargs):
            if session.get("user_id") is None:
                flash("Please log in to access this page.", "warning")
                return redirect(url_for("login"))
            return view(**kwargs)
        return wrapped_view

    # -------------------------------------------------------------
    # Authentication Routes (Module 1)
    # -------------------------------------------------------------

    @app.route("/")
    def index():
        """Root entry point: redirect to dashboard if logged in, else to login."""
        if session.get("user_id"):
            return redirect(url_for("dashboard"))
        return redirect(url_for("login"))

    @app.route("/register", methods=["GET", "POST"])
    def register():
        """User registration with name, email, password, and confirmation."""
        if session.get("user_id"):
            return redirect(url_for("dashboard"))

        if request.method == "POST":
            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            confirm_password = request.form.get("confirm_password", "")

            # Server-side validation
            errors = []
            if not name:
                errors.append("Full name is required.")
            if not email or "@" not in email:
                errors.append("A valid email address is required.")
            if not password:
                errors.append("Password is required.")
            elif len(password) < 6:
                errors.append("Password must be at least 6 characters long.")
            if password != confirm_password:
                errors.append("Password and confirmation password do not match.")

            if not errors:
                db = get_db()
                existing = query_db("SELECT id FROM users WHERE email = ?", (email,), one=True)
                if existing:
                    errors.append("An account with this email already exists. Please log in.")
                else:
                    password_hash = generate_password_hash(password)
                    try:
                        execute_db(
                            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                            (name, email, password_hash)
                        )
                        flash("Registration successful! Please log in with your credentials.", "success")
                        return redirect(url_for("login"))
                    except Exception as e:
                        errors.append(f"An unexpected error occurred during registration: {str(e)}")

            for error in errors:
                flash(error, "danger")

        return render_template("register.html")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        """User login using email and password."""
        if session.get("user_id"):
            return redirect(url_for("dashboard"))

        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")

            if not email or not password:
                flash("Please provide both email and password.", "danger")
                return render_template("login.html")

            user = query_db("SELECT * FROM users WHERE email = ?", (email,), one=True)
            if user is None or not check_password_hash(user["password_hash"], password):
                flash("Invalid email or password. Please try again.", "danger")
                return render_template("login.html")

            # Regenerate session to protect against session fixation
            session.clear()
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session["user_email"] = user["email"]

            flash(f"Welcome back, {user['name']}!", "success")
            return redirect(url_for("dashboard"))

        return render_template("login.html")

    @app.route("/logout", methods=["POST"])
    def logout():
        """Log out the current user and clear session."""
        session.clear()
        flash("You have been successfully logged out.", "info")
        return redirect(url_for("login"))

    # -------------------------------------------------------------
    # Status Dashboard Route (Module 5)
    # -------------------------------------------------------------

    @app.route("/dashboard")
    @login_required
    def dashboard():
        """User dashboard displaying document summaries, reminders, and alerts."""
        user_id = session["user_id"]
        db = get_db()

        # Recalculate and synchronize reminders on dashboard load
        sync_reminders_for_user(user_id, db)

        # Retrieve all documents for the logged in user
        rows = query_db(
            "SELECT * FROM documents WHERE user_id = ? ORDER BY expiry_date ASC",
            (user_id,)
        )
        documents = [enrich_document(r) for r in rows]

        # Calculate dashboard metrics
        total_count = len(documents)
        valid_count = sum(1 for d in documents if d["status"] == STATUS_VALID)
        expiring_count = sum(1 for d in documents if d["status"] == STATUS_EXPIRING_SOON)
        expired_count = sum(1 for d in documents if d["status"] == STATUS_EXPIRED)

        # Separate overdue documents for high-visibility warning section
        overdue_documents = [d for d in documents if d["status"] == STATUS_EXPIRED]

        # Documents expiring today
        expires_today_documents = [d for d in documents if d["days_remaining"] == 0]

        # Retrieve active in-app reminders
        reminders = get_user_reminders(user_id, db, unread_only=True)

        # Fetch recent documents (sorted by created_at DESC)
        recent_rows = query_db(
            "SELECT * FROM documents WHERE user_id = ? ORDER BY id DESC LIMIT 5",
            (user_id,)
        )
        recent_documents = [enrich_document(r) for r in recent_rows]

        return render_template(
            "dashboard.html",
            total_count=total_count,
            valid_count=valid_count,
            expiring_count=expiring_count,
            expired_count=expired_count,
            documents=documents,
            recent_documents=recent_documents,
            overdue_documents=overdue_documents,
            expires_today_documents=expires_today_documents,
            reminders=reminders,
        )

    # -------------------------------------------------------------
    # Document Management Routes (Module 2, 3, 6)
    # -------------------------------------------------------------

    @app.route("/documents")
    @login_required
    def documents():
        """View all documents with search, filter, and sort options."""
        user_id = session["user_id"]
        db = get_db()

        # Ensure reminders are synchronized
        sync_reminders_for_user(user_id, db)

        # Retrieve search and filter parameters from request args
        search_query = request.args.get("search", "").strip()
        filter_type = request.args.get("type", "").strip()
        filter_status = request.args.get("status", "").strip()
        sort_by = request.args.get("sort", "expiry_asc").strip()

        # Base query ensures user isolation
        sql = "SELECT * FROM documents WHERE user_id = ?"
        params = [user_id]

        if filter_type and filter_type in DOCUMENT_CATEGORIES:
            sql += " AND document_type = ?"
            params.append(filter_type)

        if search_query:
            sql += " AND (document_name LIKE ? OR document_number LIKE ?)"
            params.extend([f"%{search_query}%", f"%{search_query}%"])

        # Sorting applied at database level where applicable
        if sort_by == "expiry_desc":
            sql += " ORDER BY expiry_date DESC"
        elif sort_by == "name_asc":
            sql += " ORDER BY document_name COLLATE NOCASE ASC"
        elif sort_by == "name_desc":
            sql += " ORDER BY document_name COLLATE NOCASE DESC"
        elif sort_by == "newest":
            sql += " ORDER BY id DESC"
        else:  # Default: nearest expiry first
            sql += " ORDER BY expiry_date ASC"

        rows = query_db(sql, params)
        all_docs = [enrich_document(r) for r in rows]

        # Dynamic status filtering (since status is computed dynamically)
        if filter_status and filter_status in [STATUS_VALID, STATUS_EXPIRING_SOON, STATUS_EXPIRED]:
            filtered_docs = [d for d in all_docs if d["status"] == filter_status]
        else:
            filtered_docs = all_docs

        return render_template(
            "documents.html",
            documents=filtered_docs,
            search_query=search_query,
            filter_type=filter_type,
            filter_status=filter_status,
            sort_by=sort_by,
            total_user_docs=len(all_docs),
        )

    @app.route("/documents/add", methods=["GET", "POST"])
    @login_required
    def add_document():
        """Add a new document record."""
        user_id = session["user_id"]

        if request.method == "POST":
            name = request.form.get("document_name", "").strip()
            doc_type = request.form.get("document_type", "").strip()
            doc_number = request.form.get("document_number", "").strip() or None
            issue_date = request.form.get("issue_date", "").strip() or None
            expiry_date = request.form.get("expiry_date", "").strip()
            notes = request.form.get("notes", "").strip() or None

            errors = []
            if not name:
                errors.append("Document name is required.")
            if not doc_type:
                errors.append("Document type is required.")
            elif doc_type not in DOCUMENT_CATEGORIES:
                errors.append("Invalid document type selected.")

            is_valid_dates, date_err = validate_document_dates(issue_date, expiry_date)
            if not is_valid_dates:
                errors.append(date_err)

            if errors:
                for error in errors:
                    flash(error, "danger")
                return render_template(
                    "add_document.html",
                    form_data=request.form
                )

            # Insert document using parameterized SQL
            db = get_db()
            execute_db(
                """
                INSERT INTO documents (
                    user_id, document_name, document_type, document_number,
                    issue_date, expiry_date, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (user_id, name, doc_type, doc_number, issue_date, expiry_date, notes)
            )

            # Synchronize reminders immediately for the user
            sync_reminders_for_user(user_id, db)

            flash(f"Document '{name}' added successfully!", "success")
            return redirect(url_for("documents"))

        return render_template("add_document.html", form_data={})

    @app.route("/documents/edit/<int:doc_id>", methods=["GET", "POST"])
    @login_required
    def edit_document(doc_id):
        """Edit an existing document owned by the authenticated user."""
        user_id = session["user_id"]
        db = get_db()

        # Strict user isolation check
        doc = query_db(
            "SELECT * FROM documents WHERE id = ? AND user_id = ?",
            (doc_id, user_id),
            one=True
        )
        if doc is None:
            flash("Document not found or access denied.", "danger")
            return redirect(url_for("documents"))

        if request.method == "POST":
            name = request.form.get("document_name", "").strip()
            doc_type = request.form.get("document_type", "").strip()
            doc_number = request.form.get("document_number", "").strip() or None
            issue_date = request.form.get("issue_date", "").strip() or None
            expiry_date = request.form.get("expiry_date", "").strip()
            notes = request.form.get("notes", "").strip() or None

            errors = []
            if not name:
                errors.append("Document name is required.")
            if not doc_type:
                errors.append("Document type is required.")
            elif doc_type not in DOCUMENT_CATEGORIES:
                errors.append("Invalid document type selected.")

            is_valid_dates, date_err = validate_document_dates(issue_date, expiry_date)
            if not is_valid_dates:
                errors.append(date_err)

            if errors:
                for error in errors:
                    flash(error, "danger")
                return render_template(
                    "edit_document.html",
                    document=enrich_document(doc),
                    form_data=request.form
                )

            # Update document record
            execute_db(
                """
                UPDATE documents SET
                    document_name = ?,
                    document_type = ?,
                    document_number = ?,
                    issue_date = ?,
                    expiry_date = ?,
                    notes = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ? AND user_id = ?
                """,
                (name, doc_type, doc_number, issue_date, expiry_date, notes, doc_id, user_id)
            )

            # Reconcile reminders when document dates are modified
            sync_reminders_for_user(user_id, db)

            flash(f"Document '{name}' updated successfully!", "success")
            return redirect(url_for("documents"))

        return render_template(
            "edit_document.html",
            document=enrich_document(doc),
            form_data=doc
        )

    @app.route("/documents/delete/<int:doc_id>", methods=["POST"])
    @login_required
    def delete_document(doc_id):
        """Delete a document with user ownership verification."""
        user_id = session["user_id"]
        db = get_db()

        doc = query_db(
            "SELECT document_name FROM documents WHERE id = ? AND user_id = ?",
            (doc_id, user_id),
            one=True
        )
        if doc is None:
            flash("Document not found or access denied.", "danger")
            return redirect(url_for("documents"))

        # SQLite foreign key cascading automatically cleans up dependent reminders
        execute_db("DELETE FROM documents WHERE id = ? AND user_id = ?", (doc_id, user_id))
        flash(f"Document '{doc['document_name']}' was successfully deleted.", "info")
        return redirect(url_for("documents"))

    # -------------------------------------------------------------
    # Reminder System Routes (Module 4)
    # -------------------------------------------------------------

    @app.route("/reminders")
    @login_required
    def reminders():
        """View all active and historical in-app reminders for the user."""
        user_id = session["user_id"]
        db = get_db()

        # Recalculate and sync reminders
        sync_reminders_for_user(user_id, db)

        all_reminders = get_user_reminders(user_id, db, unread_only=False)
        unread_reminders = [r for r in all_reminders if r["is_read"] == 0]
        read_reminders = [r for r in all_reminders if r["is_read"] == 1]

        return render_template(
            "reminders.html",
            reminders=all_reminders,
            unread_reminders=unread_reminders,
            read_reminders=read_reminders,
        )

    @app.route("/reminders/dismiss/<int:reminder_id>", methods=["POST"])
    @login_required
    def dismiss_reminder_route(reminder_id):
        """Dismiss an active reminder."""
        user_id = session["user_id"]
        db = get_db()
        success = dismiss_reminder(reminder_id, user_id, db)
        if success:
            flash("Reminder dismissed.", "info")
        else:
            flash("Could not dismiss reminder.", "warning")
        return redirect(request.referrer or url_for("reminders"))

    @app.route("/reminders/delete/<int:reminder_id>", methods=["POST"])
    @login_required
    def delete_reminder_route(reminder_id):
        """Permanently delete a reminder record."""
        user_id = session["user_id"]
        db = get_db()
        success = delete_reminder(reminder_id, user_id, db)
        if success:
            flash("Reminder removed.", "info")
        return redirect(url_for("reminders"))

    # -------------------------------------------------------------
    # Google Play Store Compliance & PWA Routes
    # -------------------------------------------------------------

    @app.route("/privacy-policy")
    def privacy_policy():
        """Public Privacy Policy URL required for Google Play Store listing."""
        return render_template("privacy_policy.html")

    @app.route("/account/delete", methods=["GET"])
    @login_required
    def delete_account_page():
        """Account deletion confirmation page (Google Play Account Deletion Policy)."""
        return render_template("delete_account.html")

    @app.route("/account/delete", methods=["POST"])
    @login_required
    def delete_account_post():
        """Permanently delete user account and all cascaded data."""
        user_id = session["user_id"]
        password = request.form.get("password", "")

        user = query_db("SELECT password_hash FROM users WHERE id = ?", (user_id,), one=True)
        if not user or not check_password_hash(user["password_hash"], password):
            flash("Incorrect password. Account deletion aborted.", "danger")
            return redirect(url_for("delete_account_page"))

        # SQLite foreign key cascading deletes all documents and reminders
        execute_db("DELETE FROM users WHERE id = ?", (user_id,))
        session.clear()
        flash("Your account and all associated document data have been permanently deleted.", "info")
        return redirect(url_for("register"))

    @app.route("/.well-known/assetlinks.json")
    def assetlinks():
        """Digital Asset Links endpoint for Android Trusted Web Activity verification."""
        return send_from_directory("static", "assetlinks.json", mimetype="application/json")

    @app.route("/sw.js")
    def service_worker():
        """Serve service worker from root origin for full-scope PWA caching."""
        return send_from_directory("static", "sw.js", mimetype="application/javascript")

    # -------------------------------------------------------------
    # Error Handlers
    # -------------------------------------------------------------


    @app.errorhandler(404)
    def page_not_found(e):
        return render_template("404.html"), 404

    @app.errorhandler(403)
    def access_forbidden(e):
        return render_template("403.html"), 403

    @app.errorhandler(500)
    def internal_server_error(e):
        return render_template("500.html"), 500

    @app.errorhandler(CSRFError)
    def handle_csrf_error(e):
        flash(f"Security validation failed: {e.description}. Please try again.", "danger")
        return redirect(request.referrer or url_for("login"))

    return app


app = create_app()

if __name__ == "__main__":
    # Host on 127.0.0.1:5000 in debug mode for local development
    app.run(host="127.0.0.1", port=5000, debug=True)
