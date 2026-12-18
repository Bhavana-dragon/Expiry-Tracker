import "dotenv/config";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import bcrypt from "bcryptjs";
import cookieParser from "cookie-parser";
import cors from "cors";
import express from "express";
import jwt from "jsonwebtoken";
import { DatabaseSync } from "node:sqlite";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const app = express();
const port = Number(process.env.PORT || 5000);
const frontendOrigin = process.env.FRONTEND_ORIGIN || "http://localhost:5173";
const cookieSameSite = process.env.COOKIE_SAME_SITE || "lax";
const jwtSecret = process.env.JWT_SECRET;
if (!jwtSecret && process.env.NODE_ENV === "production") {
  throw new Error("JWT_SECRET must be set in production.");
}
const signingSecret = jwtSecret || "development-only-expiry-secret-change-me";
const configuredDatabase = process.env.DATABASE_PATH || "./data/documents.db";
const databasePath = path.resolve(process.cwd(), configuredDatabase);
fs.mkdirSync(path.dirname(databasePath), { recursive: true });

const db = new DatabaseSync(databasePath);
db.exec("PRAGMA foreign_keys = ON");
db.exec(`
  CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
  );
  CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    document_name TEXT NOT NULL,
    document_type TEXT NOT NULL,
    document_number TEXT,
    issue_date TEXT,
    expiry_date TEXT NOT NULL,
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
  );
  CREATE TABLE IF NOT EXISTS reminders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    document_id INTEGER NOT NULL,
    reminder_type TEXT NOT NULL,
    reminder_date TEXT NOT NULL,
    message TEXT NOT NULL,
    is_read INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE,
    UNIQUE(document_id, reminder_type)
  );
  CREATE INDEX IF NOT EXISTS idx_documents_user ON documents(user_id);
  CREATE INDEX IF NOT EXISTS idx_documents_expiry ON documents(expiry_date);
  CREATE INDEX IF NOT EXISTS idx_reminders_user ON reminders(user_id);
`);

const categories = [
  "Passport",
  "Driving licence",
  "Vehicle insurance",
  "ID card",
  "Educational certificate",
  "Business permit",
  "Other",
];
const statuses = ["Expired", "Expiring Soon", "Valid"];
const reminderInfo = {
  "expiry-day": { severity_label: "Expires Today", badge_class: "badge-danger", severity_order: 1 },
  "1-day": { severity_label: "1 Day Left", badge_class: "badge-danger", severity_order: 2 },
  "7-day": { severity_label: "7 Days Left", badge_class: "badge-warning", severity_order: 3 },
  "30-day": { severity_label: "30 Days Left", badge_class: "badge-info", severity_order: 4 },
};

app.disable("x-powered-by");
app.use(cors({ origin: frontendOrigin, credentials: true }));
app.use(express.json({ limit: "32kb" }));
app.use(cookieParser());

function todayString() {
  return new Date().toISOString().slice(0, 10);
}

function validDate(value) {
  if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const parsed = new Date(`${value}T00:00:00.000Z`);
  return !Number.isNaN(parsed.getTime()) && parsed.toISOString().slice(0, 10) === value;
}

function daysUntil(value) {
  const target = Date.parse(`${value}T00:00:00.000Z`);
  const today = Date.parse(`${todayString()}T00:00:00.000Z`);
  return Math.round((target - today) / 86400000);
}

function expiryDetails(document) {
  const days_remaining = daysUntil(document.expiry_date);
  const status = days_remaining < 0 ? "Expired" : days_remaining <= 30 ? "Expiring Soon" : "Valid";
  let expiry_message;
  if (days_remaining < 0) {
    const days = Math.abs(days_remaining);
    expiry_message = `Expired ${days} day${days === 1 ? "" : "s"} ago`;
  } else if (days_remaining === 0) {
    expiry_message = "Expires today";
  } else if (days_remaining === 1) {
    expiry_message = "Expires tomorrow (1 day remaining)";
  } else {
    expiry_message = `${days_remaining} days remaining`;
  }
  return {
    ...document,
    days_remaining,
    status,
    badge_class: status === "Valid" ? "badge-valid" : status === "Expired" ? "badge-expired" : "badge-expiring",
    expiry_message,
  };
}

function httpError(status, message) {
  const error = new Error(message);
  error.status = status;
  return error;
}

function sendError(res, error) {
  if (error.status) return res.status(error.status).json({ message: error.message });
  console.error(error);
  return res.status(500).json({ message: "An unexpected server error occurred." });
}

function authenticate(req, res, next) {
  const token = req.cookies.expiry_token;
  if (!token) return res.status(401).json({ message: "Please log in to continue." });
  try {
    const payload = jwt.verify(token, signingSecret);
    const user = db.prepare("SELECT id, name, email FROM users WHERE id = ?").get(payload.sub);
    if (!user) return res.status(401).json({ message: "Your session is no longer valid. Please log in again." });
    req.user = user;
    next();
  } catch {
    res.clearCookie("expiry_token", cookieOptions());
    return res.status(401).json({ message: "Your session has expired. Please log in again." });
  }
}

function cookieOptions() {
  return {
    httpOnly: true,
    sameSite: cookieSameSite,
    secure: process.env.NODE_ENV === "production" || cookieSameSite === "none",
    path: "/",
    maxAge: 7 * 24 * 60 * 60 * 1000,
  };
}

function issueSession(res, user) {
  const token = jwt.sign({ sub: user.id }, signingSecret, { expiresIn: "7d" });
  res.cookie("expiry_token", token, cookieOptions());
}

function validateDocument(body) {
  const document_name = typeof body.document_name === "string" ? body.document_name.trim() : "";
  const document_type = typeof body.document_type === "string" ? body.document_type.trim() : "";
  const document_number = typeof body.document_number === "string" ? body.document_number.trim() || null : null;
  const issue_date = typeof body.issue_date === "string" ? body.issue_date.trim() || null : null;
  const expiry_date = typeof body.expiry_date === "string" ? body.expiry_date.trim() : "";
  const notes = typeof body.notes === "string" ? body.notes.trim() || null : null;
  if (!document_name) throw httpError(400, "Document name is required.");
  if (!document_type) throw httpError(400, "Document type is required.");
  if (!categories.includes(document_type)) throw httpError(400, "Invalid document type selected.");
  if (!expiry_date) throw httpError(400, "Expiry date is required.");
  if (!validDate(expiry_date)) throw httpError(400, "Expiry date is invalid. Please use YYYY-MM-DD format.");
  if (issue_date && !validDate(issue_date)) throw httpError(400, "Issue date is invalid. Please use YYYY-MM-DD format.");
  if (issue_date && issue_date > expiry_date) throw httpError(400, "Issue date cannot be later than the expiry date.");
  return { document_name, document_type, document_number, issue_date, expiry_date, notes };
}

function syncReminders(userId) {
  const today = todayString();
  const rows = db.prepare("SELECT id, document_name, expiry_date FROM documents WHERE user_id = ?").all(userId);
  const removeByDocument = db.prepare("DELETE FROM reminders WHERE document_id = ? AND reminder_type = ?");
  const insertReminder = db.prepare(`
    INSERT OR IGNORE INTO reminders (user_id, document_id, reminder_type, reminder_date, message)
    VALUES (?, ?, ?, ?, ?)
  `);
  db.exec("BEGIN IMMEDIATE");
  try {
    for (const document of rows) {
      const days = daysUntil(document.expiry_date);
      let obsolete = [];
      if (days > 30 || days < 0) obsolete = ["30-day", "7-day", "1-day", "expiry-day"];
      else if (days > 7) obsolete = ["7-day", "1-day", "expiry-day"];
      else if (days > 1) obsolete = ["1-day", "expiry-day"];
      else if (days > 0) obsolete = ["expiry-day"];
      for (const type of obsolete) removeByDocument.run(document.id, type);

      const eligible = [];
      if (days === 0) {
        eligible.push(["expiry-day", `Critical Alert: '${document.document_name}' expires today (${document.expiry_date})! Please take immediate renewal action.`]);
      } else if (days === 1) {
        eligible.push(["1-day", `Final Warning: '${document.document_name}' expires tomorrow (${document.expiry_date})!`]);
      }
      if (days >= 0 && days <= 7) {
        eligible.push(["7-day", `Urgent Reminder: '${document.document_name}' expires in ${days} day${days === 1 ? "" : "s"} (${document.expiry_date}).`]);
      }
      if (days >= 0 && days <= 30) {
        eligible.push(["30-day", `Upcoming Expiry: '${document.document_name}' expires in ${days} days on ${document.expiry_date}.`]);
      }
      for (const [type, message] of eligible) {
        insertReminder.run(userId, document.id, type, today, message);
      }
    }
    db.exec("COMMIT");
  } catch (error) {
    db.exec("ROLLBACK");
    throw error;
  }
}

function listReminders(userId) {
  return db.prepare(`
    SELECT r.id, r.user_id, r.document_id, r.reminder_type, r.reminder_date, r.message, r.is_read, r.created_at,
           d.document_name, d.document_type, d.expiry_date, d.document_number
    FROM reminders r JOIN documents d ON d.id = r.document_id
    WHERE r.user_id = ?
  `).all(userId).map((reminder) => ({
    ...reminder,
    ...reminderInfo[reminder.reminder_type],
    days_remaining: daysUntil(reminder.expiry_date),
  })).sort((a, b) => a.severity_order - b.severity_order || a.days_remaining - b.days_remaining);
}

app.get("/api/health", (_req, res) => res.json({ status: "ok" }));

app.post("/api/auth/register", (req, res) => {
  try {
    const name = typeof req.body.name === "string" ? req.body.name.trim() : "";
    const email = typeof req.body.email === "string" ? req.body.email.trim().toLowerCase() : "";
    const password = typeof req.body.password === "string" ? req.body.password : "";
    const confirmPassword = typeof req.body.confirm_password === "string" ? req.body.confirm_password : "";
    if (!name) throw httpError(400, "Full name is required.");
    if (!email || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) throw httpError(400, "A valid email address is required.");
    if (password.length < 6) throw httpError(400, "Password must be at least 6 characters long.");
    if (password !== confirmPassword) throw httpError(400, "Password and confirmation password do not match.");
    if (db.prepare("SELECT id FROM users WHERE email = ?").get(email)) {
      throw httpError(409, "An account with this email already exists. Please log in.");
    }
    const passwordHash = bcrypt.hashSync(password, 12);
    const result = db.prepare("INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)").run(name, email, passwordHash);
    res.status(201).json({ message: "Registration successful. Please log in with your credentials.", userId: result.lastInsertRowid });
  } catch (error) {
    if (error.code === "ERR_SQLITE_CONSTRAINT_UNIQUE" || error.code === "SQLITE_CONSTRAINT_UNIQUE") {
      return res.status(409).json({ message: "An account with this email already exists. Please log in." });
    }
    return sendError(res, error);
  }
});

app.post("/api/auth/login", (req, res) => {
  try {
    const email = typeof req.body.email === "string" ? req.body.email.trim().toLowerCase() : "";
    const password = typeof req.body.password === "string" ? req.body.password : "";
    if (!email || !password) throw httpError(400, "Please provide both email and password.");
    const user = db.prepare("SELECT id, name, email, password_hash FROM users WHERE email = ?").get(email);
    if (!user || !bcrypt.compareSync(password, user.password_hash)) throw httpError(401, "Invalid email or password. Please try again.");
    issueSession(res, user);
    res.json({ user: { id: user.id, name: user.name, email: user.email } });
  } catch (error) {
    sendError(res, error);
  }
});

app.post("/api/auth/logout", (_req, res) => {
  res.clearCookie("expiry_token", cookieOptions());
  res.json({ message: "You have been successfully logged out." });
});

app.get("/api/auth/me", authenticate, (req, res) => res.json({ user: req.user }));

app.delete("/api/auth/account", authenticate, (req, res) => {
  try {
    const password = typeof req.body.password === "string" ? req.body.password : "";
    const record = db.prepare("SELECT password_hash FROM users WHERE id = ?").get(req.user.id);
    if (!record || !bcrypt.compareSync(password, record.password_hash)) {
      throw httpError(400, "Incorrect password. Account deletion aborted.");
    }
    db.prepare("DELETE FROM users WHERE id = ?").run(req.user.id);
    res.clearCookie("expiry_token", cookieOptions());
    res.json({ message: "Your account and all associated document data have been permanently deleted." });
  } catch (error) {
    sendError(res, error);
  }
});

app.get("/api/meta", (_req, res) => res.json({ categories, statuses }));

app.get("/api/dashboard", authenticate, (req, res) => {
  try {
    syncReminders(req.user.id);
    const documents = db.prepare("SELECT * FROM documents WHERE user_id = ? ORDER BY expiry_date ASC").all(req.user.id).map(expiryDetails);
    const reminders = listReminders(req.user.id).filter((reminder) => reminder.is_read === 0);
    const recent_documents = db.prepare("SELECT * FROM documents WHERE user_id = ? ORDER BY id DESC LIMIT 5").all(req.user.id).map(expiryDetails);
    res.json({
      total_count: documents.length,
      valid_count: documents.filter((item) => item.status === "Valid").length,
      expiring_count: documents.filter((item) => item.status === "Expiring Soon").length,
      expired_count: documents.filter((item) => item.status === "Expired").length,
      documents,
      recent_documents,
      overdue_documents: documents.filter((item) => item.status === "Expired"),
      expires_today_documents: documents.filter((item) => item.days_remaining === 0),
      reminders,
    });
  } catch (error) {
    sendError(res, error);
  }
});

app.get("/api/documents", authenticate, (req, res) => {
  try {
    syncReminders(req.user.id);
    const search = typeof req.query.search === "string" ? req.query.search.trim() : "";
    const type = typeof req.query.type === "string" ? req.query.type.trim() : "";
    const status = typeof req.query.status === "string" ? req.query.status.trim() : "";
    const sort = typeof req.query.sort === "string" ? req.query.sort : "expiry_asc";
    let sql = "SELECT * FROM documents WHERE user_id = ?";
    const params = [req.user.id];
    if (categories.includes(type)) {
      sql += " AND document_type = ?";
      params.push(type);
    }
    if (search) {
      sql += " AND (document_name LIKE ? COLLATE NOCASE OR document_number LIKE ? COLLATE NOCASE)";
      params.push(`%${search}%`, `%${search}%`);
    }
    const sortOrder = {
      expiry_desc: "expiry_date DESC",
      name_asc: "document_name COLLATE NOCASE ASC",
      name_desc: "document_name COLLATE NOCASE DESC",
      newest: "id DESC",
    };
    sql += ` ORDER BY ${sortOrder[sort] || "expiry_date ASC"}`;
    const allDocuments = db.prepare(sql).all(...params).map(expiryDetails);
    const documents = statuses.includes(status) ? allDocuments.filter((item) => item.status === status) : allDocuments;
    res.json({ documents, total_user_docs: allDocuments.length });
  } catch (error) {
    sendError(res, error);
  }
});

app.post("/api/documents", authenticate, (req, res) => {
  try {
    const document = validateDocument(req.body);
    const result = db.prepare(`
      INSERT INTO documents (user_id, document_name, document_type, document_number, issue_date, expiry_date, notes)
      VALUES (?, ?, ?, ?, ?, ?, ?)
    `).run(req.user.id, document.document_name, document.document_type, document.document_number, document.issue_date, document.expiry_date, document.notes);
    syncReminders(req.user.id);
    const created = db.prepare("SELECT * FROM documents WHERE id = ? AND user_id = ?").get(result.lastInsertRowid, req.user.id);
    res.status(201).json({ document: expiryDetails(created), message: `Document '${document.document_name}' added successfully.` });
  } catch (error) {
    sendError(res, error);
  }
});

app.get("/api/documents/:id", authenticate, (req, res) => {
  const document = db.prepare("SELECT * FROM documents WHERE id = ? AND user_id = ?").get(Number(req.params.id), req.user.id);
  if (!document) return res.status(404).json({ message: "Document not found or access denied." });
  res.json({ document: expiryDetails(document) });
});

app.put("/api/documents/:id", authenticate, (req, res) => {
  try {
    const id = Number(req.params.id);
    const existing = db.prepare("SELECT id FROM documents WHERE id = ? AND user_id = ?").get(id, req.user.id);
    if (!existing) throw httpError(404, "Document not found or access denied.");
    const document = validateDocument(req.body);
    db.prepare(`
      UPDATE documents SET document_name = ?, document_type = ?, document_number = ?, issue_date = ?,
        expiry_date = ?, notes = ?, updated_at = CURRENT_TIMESTAMP
      WHERE id = ? AND user_id = ?
    `).run(document.document_name, document.document_type, document.document_number, document.issue_date, document.expiry_date, document.notes, id, req.user.id);
    syncReminders(req.user.id);
    const updated = db.prepare("SELECT * FROM documents WHERE id = ? AND user_id = ?").get(id, req.user.id);
    res.json({ document: expiryDetails(updated), message: `Document '${document.document_name}' updated successfully.` });
  } catch (error) {
    sendError(res, error);
  }
});

app.delete("/api/documents/:id", authenticate, (req, res) => {
  const id = Number(req.params.id);
  const document = db.prepare("SELECT document_name FROM documents WHERE id = ? AND user_id = ?").get(id, req.user.id);
  if (!document) return res.status(404).json({ message: "Document not found or access denied." });
  db.prepare("DELETE FROM documents WHERE id = ? AND user_id = ?").run(id, req.user.id);
  res.json({ message: `Document '${document.document_name}' was successfully deleted.` });
});

app.get("/api/reminders", authenticate, (req, res) => {
  try {
    syncReminders(req.user.id);
    res.json({ reminders: listReminders(req.user.id) });
  } catch (error) {
    sendError(res, error);
  }
});

app.patch("/api/reminders/:id/dismiss", authenticate, (req, res) => {
  const result = db.prepare("UPDATE reminders SET is_read = 1 WHERE id = ? AND user_id = ?").run(Number(req.params.id), req.user.id);
  if (!result.changes) return res.status(404).json({ message: "Reminder not found." });
  res.json({ message: "Reminder dismissed." });
});

app.delete("/api/reminders/:id", authenticate, (req, res) => {
  const result = db.prepare("DELETE FROM reminders WHERE id = ? AND user_id = ?").run(Number(req.params.id), req.user.id);
  if (!result.changes) return res.status(404).json({ message: "Reminder not found." });
  res.json({ message: "Reminder removed." });
});

app.use("/api", (_req, res) => res.status(404).json({ message: "API endpoint not found." }));
app.use((error, _req, res, _next) => sendError(res, error));

const server = app.listen(port, () => {
  console.log(`Expiry Tracker API listening on http://localhost:${port}`);
});

for (const signal of ["SIGINT", "SIGTERM"]) {
  process.on(signal, () => {
    server.close(() => {
      db.close();
      process.exit(0);
    });
  });
}
