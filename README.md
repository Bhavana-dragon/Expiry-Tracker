# Personal Document Expiry Reminder System

> **College PBL Mini Project** &bull; Full-Stack Web Application  
> Includes a separate **React frontend + Node.js/Express API** and the original **Flask** implementation.

---

## React frontend and Node.js backend

A separate React + Node.js version of the app is available in `frontend/` and `backend/`. It provides registration/login, a dashboard, document management with search and filtering, expiry status, reminders, and account deletion. Its SQLite database is separate from the legacy Flask database by default.

The Node.js backend requires **Node.js 22.5 or newer** (it uses the built-in SQLite module).

### Start the backend

```powershell
cd backend
Copy-Item .env.example .env
npm install
npm run dev
```

The API listens at `http://localhost:5000`. Set a unique `JWT_SECRET` in `backend/.env` before deployment.

### Start the frontend

In another terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api` requests to the backend. Configure `FRONTEND_ORIGIN` in the backend environment to the frontend's exact origin; if they are deployed on different sites, use HTTPS and set `COOKIE_SAME_SITE=none`.

The original Flask app and its tests remain available below as the legacy implementation.

---

## 1. Project Overview

The **Personal Document Expiry Reminder System** is a responsive web application designed to help individuals manage, monitor, and stay ahead of expiration deadlines for important personal and legal documents (e.g., passports, driving licences, vehicle insurance policies, ID cards, business permits, and educational certificates).

Unlike static spreadsheets or generic calendar entries, the application features an automated, server-side **Expiry Tracking Engine** that dynamically calculates remaining days, assigns real-time status badges, generates deduplicated in-app alerts at critical milestone intervals (30-day, 7-day, 1-day, and on the day of expiry), and isolates records on a strict per-user basis.

---

## 2. Key Modules & Functional Architecture

### Module 1: User Authentication & Security
- **User Registration & Login**: Account creation with full name, unique email address, password hashing, and confirmation validation.
- **Session-Based Authentication**: Secure session cookies managed by Flask with `HttpOnly` and `SameSite` flags.
- **Password Security**: Passwords are never stored in plain text; salted hashes are generated and verified using `werkzeug.security` (PBKDF2/scrypt).
- **Data Isolation**: Strict ownership enforcement (`WHERE user_id = ?`) across all read, update, and delete queries.
- **CSRF Defense**: Robust form protection using `Flask-WTF` CSRF tokens.

### Module 2: Document Management (CRUD)
- **Create**: Add documents with name, category, optional document number, optional issue date, required expiry date, and optional notes.
- **Read**: Interactive table and responsive card-grid view options.
- **Update**: Edit metadata or renew expiry dates with pre-filled forms.
- **Delete**: Confirmation modal dialog preventing accidental loss, with SQLite `ON DELETE CASCADE` support for associated alerts.
- **Dual-Layer Validation**: Prevents invalid date formats and strictly blocks issue dates later than expiry dates (`issue_date <= expiry_date`).

### Module 3: Dynamic Expiry Tracking Engine
- **Server-Side Date Engine**: Date math powered by Python’s standard `datetime.date` objects to eliminate timezone and daylight saving discrepancies.
- **Status Classification Rules**:
  - `Valid`: Expiry date is strictly more than 30 days away (`days_remaining > 30`).
  - `Expiring Soon`: Expiry date is today or within the next 30 days (`0 <= days_remaining <= 30`).
  - `Expired`: Expiry date is in the past (`days_remaining < 0`).
- **Dynamic Messaging**: Human-readable indicators:
  - `"Expires today"` (0 days remaining)
  - `"Expires tomorrow (1 day remaining)"` (1 day remaining)
  - `"{X} days remaining"` (X > 1)
  - `"Expired {X} days ago"` (X < 0)

### Module 4: In-Application Reminder & Alert System
- **Interval Milestone Alerts**:
  - `30-day`: Milestone alert for documents due within 30 days.
  - `7-day`: Urgent alert when 7 days or fewer remain.
  - `1-day`: Final warning on the day before expiration.
  - `expiry-day`: Critical banner triggered on the exact expiration day.
- **Deduplication Engine**: Backed by a SQLite `UNIQUE(document_id, reminder_type)` constraint and idempotent `INSERT OR IGNORE` logic.
- **Smart Reconciliation**: Whenever a document is renewed or edited, obsolete upcoming alerts are automatically cleared and recalculated.
- **Dedicated Overdue Section**: Highlights expired documents requiring renewal.

### Module 5: Status Dashboard
- **Personalized Header**: Greeting displaying the active user's name and current date.
- **Summary Metrics**: Live counters for *Total Documents*, *Valid Documents*, *Expiring Soon*, and *Expired Documents*.
- **Alert Banners**: High-priority alert banner when any document expires today.
- **Quick Actions & Recent Activity**: Immediate links to add documents, search documents, or view recent additions.

### Module 6: Search, Filtering & Sorting
- **Real-Time Client & Server Search**: Find records by document name or document number.
- **Category Filter**: Filter by Passport, Driving licence, Vehicle insurance, ID card, Educational certificate, Business permit, or Other.
- **Status Filter**: View All, Valid, Expiring Soon, or Expired.
- **Sorting Options**: Nearest expiry first, latest expiry first, alphabetical (A-Z / Z-A), or newest additions.
- **View Modes**: One-click toggle between full tabular view and responsive card grid.

---

## 3. Technology Stack

| Layer | Technology | Rationale / PBL Justification |
| :--- | :--- | :--- |
| **Backend Framework** | Python 3 (Flask 3.1+) | Lightweight, modular, student-friendly, highly maintainable |
| **Database** | SQLite3 (Python built-in `sqlite3`) | Zero-configuration, zero-cloud dependency, local file persistence |
| **Authentication & Hashing** | Flask Session + Werkzeug Security | Industry-standard password hashing, safe session isolation |
| **CSRF Security** | Flask-WTF / WTForms | Robust Cross-Site Request Forgery mitigation on state-changing requests |
| **Frontend UI** | Semantic HTML5 | Clean structure with proper labels and semantic tags |
| **Styling** | Vanilla CSS3 | Custom Navy Blue & White palette, responsive design tokens, no external framework bloat |
| **Interactions** | Vanilla JavaScript (ES6) | Client-side date validation, delete modal controller, live keystroke filter |
| **Testing** | Pytest 9+ | 17 comprehensive automated unit and integration tests |

---

## 4. Project Directory Structure

```text
expiry/
├── app.py                     # Flask application factory, routes, and controllers
├── database.py                # SQLite connection, schema DDL, and parameterized helpers
├── expiry_service.py          # Pure Python date calculations, status derivation, validation
├── reminder_service.py        # In-app reminder generation, deduplication, reconciliation
├── requirements.txt           # Project dependencies
├── pytest.ini                 # Pytest path and execution configuration
├── .gitignore                 # Excludes instance databases, __pycache__, and secrets
├── .env.example               # Template environment configuration
├── instance/
│   └── documents.db           # SQLite database file (created automatically on first launch)
├── templates/
│   ├── base.html              # Master layout with responsive sidebar, topbar & modals
│   ├── login.html             # User login card with password toggle
│   ├── register.html          # Registration card with client-side hints
│   ├── dashboard.html         # Metric cards, overdue section, alerts & recent docs
│   ├── documents.html         # Filterable document repository with table/card view
│   ├── add_document.html      # Add document form with live date validation
│   ├── edit_document.html     # Edit document form with live status preview
│   ├── reminders.html         # Dedicated in-app reminder management page
│   ├── 404.html               # Custom 404 Not Found error page
│   ├── 403.html               # Custom 403 Forbidden error page
│   └── 500.html               # Custom 500 Server Error page
├── static/
│   ├── css/
│   │   └── style.css          # Navy-blue & white design system, responsive grid
│   └── js/
│       └── main.js            # Live date checking, modal logic, and UI toggles
└── tests/
    ├── conftest.py            # Temporary SQLite fixture and test client setup
    ├── test_auth.py           # Registration, login, duplicate email, and validation tests
    ├── test_documents.py      # CRUD, cross-user isolation, search/filter tests
    ├── test_expiry.py         # 60-day, 20-day, past-day calculations & date rules
    └── test_reminders.py      # Expiry alerts, deduplication & renewal reconciliation
```

---

## 5. Prerequisites & Installation

### Requirements
- Python 3.9, 3.10, 3.11, or 3.12 installed on your operating system.
- Standard terminal (PowerShell, Command Prompt, Bash, or Zsh).

### Step 1: Clone or Navigate to the Workspace
```bash
cd "c:\Users\rabha\OneDrive\Desktop\expiry"
```

### Step 2: (Optional but Recommended) Create a Virtual Environment
```bash
# Windows
python -m venv venv
venv\Scripts\activate

# macOS / Linux
python3 -m venv venv
source venv/bin/activate
```

### Step 3: Install Required Dependencies
```bash
pip install -r requirements.txt
```

---

## 6. Environment Configuration

Copy `.env.example` to `.env` if you wish to override defaults:
```bash
# Optional: Set a custom development secret key
SECRET_KEY=my-pbl-project-secret-key-2026
```

If no `.env` file is present, the application uses sensible development defaults.

---

## 7. Starting the Web Application

To launch the server locally:
```bash
python app.py
```

Output:
```text
 * Serving Flask app 'app'
 * Debug mode: on
 * Running on http://127.0.0.1:5000
```

Open your browser and navigate to:
👉 **[http://127.0.0.1:5000](http://127.0.0.1:5000)**

*Note: Database tables and indexes in `instance/documents.db` are initialized automatically on startup.*

---

## 8. Running Automated Tests

Run the full test suite with `pytest`:
```bash
pytest -v
```

All 17 test cases will run against a temporary in-memory/file test database, validating:
1. User registration, login, and logout.
2. Duplicate email rejection.
3. Document creation, editing, and deletion.
4. Expiry date 60 days away producing `Valid` status.
5. Expiry date 20 days away producing `Expiring Soon` status.
6. Past expiry date producing `Expired` status.
7. Expiry today producing an immediate `expiry-day` critical alert.
8. Non-duplication of reminder records across repeated visits.
9. Automatic reconciliation of reminders upon date edits.
10. Search, filtering, and sorting functionality.
11. Cross-user isolation (User A cannot view, edit, or delete User B's documents).
12. Validation error handling for malformed input.
13. Graceful handling of empty databases and empty user profiles.

---

## 9. Sample Demonstration Workflow (For PBL Evaluation)

For an effective college viva / project demonstration, follow this step-by-step walkthrough:

1. **User Registration**:
   - Navigate to `http://127.0.0.1:5000/register`.
   - Register an account (e.g., `Demo Student`, `student@college.edu`, `Secret123!`).
   - Demonstrate server validation by trying to register with a duplicate email or mismatched passwords.

2. **Login & Empty State**:
   - Log in with `student@college.edu`.
   - Observe the empty dashboard state: all counters are 0, with friendly call-to-action cards.

3. **Add Sample Documents**:
   - **Document 1 (Valid)**:
     - Name: `International Passport`
     - Category: `Passport`
     - Expiry: Any date 1–5 years into the future.
     - *Result*: Displays green `Valid` status badge.
   - **Document 2 (Expiring Soon)**:
     - Name: `Car Insurance Policy`
     - Category: `Vehicle insurance`
     - Expiry: 15 days from today.
     - *Result*: Displays amber `Expiring Soon` badge and schedules a 30-day reminder.
   - **Document 3 (Expires Today)**:
     - Name: `College Library Card`
     - Category: `Educational certificate`
     - Expiry: Today's date.
     - *Result*: Displays red badge, triggers high-priority "Expires Today" banner on Dashboard.
   - **Document 4 (Expired / Overdue)**:
     - Name: `Expired Driving Licence`
     - Category: `Driving licence`
     - Expiry: 30 days in the past.
     - *Result*: Displays in the dedicated "Overdue Documents" dashboard section.

4. **Demonstrate Reminder Reconciliation**:
   - Navigate to `/documents`.
   - Click **Edit** on `Car Insurance Policy`.
   - Change the expiry date to 2 years ahead (simulate renewal).
   - Click **Save Changes**.
   - Return to `/reminders` or `/dashboard`: observe that old urgent alerts were dynamically cleared!

5. **Demonstrate Search & Filter**:
   - In `/documents`, type "Passport" into the search bar: instantly filters the view.
   - Select Category: "Vehicle insurance" to see category filtering.
   - Toggle between **Table View** and **Cards View**.

6. **Demonstrate Cross-User Isolation**:
   - Click **Sign Out**.
   - Register a second user (e.g., `Second User`, `user2@college.edu`).
   - Log in as the second user: observe that User 1's documents are completely hidden. Attempting to access `/documents/edit/1` directly returns an access denied error.

---

## 10. Security Highlights for Project Defense

1. **SQL Injection Defense**: Every single query utilizes parameterized `?` placeholders with `sqlite3`.
2. **Password Security**: Passwords salted and hashed with `werkzeug.security`.
3. **Session Security**: Session cookies marked `HttpOnly` and `SameSite=Lax`.
4. **IDOR / BOLA Prevention**: Ownership verification on every read, update, and delete endpoint.
5. **Cascading Integrity**: SQLite foreign key constraints enabled via `PRAGMA foreign_keys = ON;`.
