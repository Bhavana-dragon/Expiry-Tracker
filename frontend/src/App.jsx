import { useCallback, useEffect, useState } from "react";
import { Link, Navigate, NavLink, Route, Routes, useLocation, useNavigate, useParams } from "react-router-dom";

const categoryList = [
  "Passport",
  "Driving licence",
  "Vehicle insurance",
  "ID card",
  "Educational certificate",
  "Business permit",
  "Other",
];

async function request(path, options = {}) {
  const response = await fetch(`/api${path}`, {
    credentials: "include",
    headers: { "Content-Type": "application/json", ...options.headers },
    ...options,
  });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(body.message || "The request could not be completed.");
  return body;
}

function App() {
  const [user, setUser] = useState(null);
  const [checking, setChecking] = useState(true);
  const [notice, setNotice] = useState("");
  const location = useLocation();

  useEffect(() => {
    request("/auth/me")
      .then(({ user: currentUser }) => setUser(currentUser))
      .catch(() => setUser(null))
      .finally(() => setChecking(false));
  }, []);

  const notify = useCallback((message) => {
    setNotice(message);
    window.setTimeout(() => setNotice(""), 3800);
  }, []);

  if (checking) return <div className="loading-screen">Loading your workspace…</div>;

  return (
    <>
      {notice && <div className="toast" role="status">{notice}</div>}
      <Routes>
        <Route path="/login" element={user ? <Navigate to="/dashboard" replace /> : <AuthPage mode="login" onAuth={setUser} notify={notify} />} />
        <Route path="/register" element={user ? <Navigate to="/dashboard" replace /> : <AuthPage mode="register" onAuth={setUser} notify={notify} />} />
        <Route path="/*" element={user ? <AppLayout user={user} onLogout={() => setUser(null)} notify={notify} /> : <Navigate to="/login" state={{ from: location }} replace />} />
      </Routes>
    </>
  );
}

function AuthPage({ mode, onAuth, notify }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();
  const register = mode === "register";

  async function submit(event) {
    event.preventDefault();
    setError("");
    setBusy(true);
    const form = Object.fromEntries(new FormData(event.currentTarget).entries());
    try {
      if (register) {
        await request("/auth/register", { method: "POST", body: JSON.stringify(form) });
        notify("Account created. Please sign in.");
        navigate("/login");
      } else {
        const result = await request("/auth/login", { method: "POST", body: JSON.stringify(form) });
        onAuth(result.user);
        navigate("/dashboard");
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="auth-page">
      <div className="auth-brand"><span className="brand-mark">E</span><span>Expiry Tracker</span></div>
      <section className="auth-card">
        <div className="eyebrow">{register ? "GET STARTED" : "WELCOME BACK"}</div>
        <h1>{register ? "Create your account" : "Sign in to your account"}</h1>
        <p className="muted">{register ? "Keep every important document and deadline in one place." : "Your documents and upcoming deadlines are waiting."}</p>
        {error && <div className="alert alert-error" role="alert">{error}</div>}
        <form className="form-stack" onSubmit={submit}>
          {register && <Field label="Full name" name="name" autoComplete="name" required />}
          <Field label="Email address" name="email" type="email" autoComplete="email" required />
          <Field label="Password" name="password" type="password" autoComplete={register ? "new-password" : "current-password"} minLength={6} required />
          {register && <Field label="Confirm password" name="confirm_password" type="password" autoComplete="new-password" minLength={6} required />}
          <button className="button button-primary button-wide" disabled={busy}>{busy ? "Please wait…" : register ? "Create account" : "Sign in"}</button>
        </form>
        <p className="auth-switch">
          {register ? "Already have an account?" : "New to Expiry Tracker?"}{" "}
          <Link to={register ? "/login" : "/register"}>{register ? "Sign in" : "Create an account"}</Link>
        </p>
      </section>
      <p className="auth-footnote">Private by design · Your records belong to you</p>
    </main>
  );
}

function AppLayout({ user, onLogout, notify }) {
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  async function logout() {
    setBusy(true);
    try {
      await request("/auth/logout", { method: "POST" });
      onLogout();
      navigate("/login");
    } catch (error) {
      notify(error.message);
      setBusy(false);
    }
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <Link className="brand" to="/dashboard"><span className="brand-mark">E</span><span>Expiry Tracker</span></Link>
        <div className="nav-caption">WORKSPACE</div>
        <nav className="side-nav">
          <NavLink to="/dashboard">◫ <span>Overview</span></NavLink>
          <NavLink to="/documents">▤ <span>My documents</span></NavLink>
          <NavLink to="/reminders">◷ <span>Reminders</span></NavLink>
          <NavLink to="/account">⚙ <span>Account</span></NavLink>
        </nav>
        <div className="sidebar-bottom">
          <div className="user-chip"><span className="avatar">{user.name.charAt(0).toUpperCase()}</span><div><strong>{user.name}</strong><small>{user.email}</small></div></div>
          <button className="logout-button" onClick={logout} disabled={busy}>↪ <span>{busy ? "Signing out…" : "Sign out"}</span></button>
        </div>
      </aside>
      <main className="main-area">
        <header className="topbar"><div className="mobile-brand"><span className="brand-mark">E</span> Expiry Tracker</div><span className="topbar-date">{new Date().toLocaleDateString(undefined, { weekday: "long", month: "long", day: "numeric" })}</span></header>
        <div className="page-content">
          <Routes>
            <Route path="dashboard" element={<Dashboard notify={notify} />} />
            <Route path="documents" element={<Documents notify={notify} />} />
            <Route path="documents/new" element={<DocumentForm notify={notify} />} />
            <Route path="documents/:id/edit" element={<DocumentForm notify={notify} />} />
            <Route path="reminders" element={<Reminders notify={notify} />} />
            <Route path="account" element={<Account user={user} onDeleted={onLogout} notify={notify} />} />
            <Route path="*" element={<Navigate to="/dashboard" replace />} />
          </Routes>
        </div>
      </main>
    </div>
  );
}

function PageHeading({ eyebrow, title, description, action }) {
  return <div className="page-heading"><div><div className="eyebrow">{eyebrow}</div><h1>{title}</h1>{description && <p className="muted">{description}</p>}</div>{action}</div>;
}

function Dashboard({ notify }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => { request("/dashboard").then(setData).catch((err) => setError(err.message)); }, []);
  if (error) return <ErrorState message={error} />;
  if (!data) return <Loading />;

  return (
    <>
      <PageHeading eyebrow="YOUR OVERVIEW" title="Overview dashboard" description="A clear view of your documents and what needs attention." action={<Link className="button button-primary" to="/documents/new">＋ Add document</Link>} />
      {data.expires_today_documents.length > 0 && <div className="alert alert-error"><strong>Critical alert:</strong> {data.expires_today_documents.length} document{data.expires_today_documents.length !== 1 ? "s" : ""} expire today. Review and renew them now.</div>}
      <div className="stats-grid">
        <Stat label="Total documents" value={data.total_count} icon="▤" tone="blue" />
        <Stat label="Valid" value={data.valid_count} icon="✓" tone="green" />
        <Stat label="Expiring soon" value={data.expiring_count} icon="◷" tone="amber" />
        <Stat label="Expired" value={data.expired_count} icon="!" tone="red" />
      </div>
      <div className="dashboard-grid">
        <section className="panel"><div className="panel-heading"><div><h2>Needs attention</h2><p className="muted">Expired documents to review</p></div><Link to="/documents?status=Expired">View all →</Link></div>
          {data.overdue_documents.length ? <DocumentRows documents={data.overdue_documents.slice(0, 4)} /> : <EmptyState title="All caught up!" text="No expired documents need your attention." />}
        </section>
        <section className="panel"><div className="panel-heading"><div><h2>Upcoming reminders</h2><p className="muted">Unread expiry alerts</p></div><Link to="/reminders">View all →</Link></div>
          {data.reminders.length ? <div className="reminder-mini-list">{data.reminders.slice(0, 4).map((item) => <div className="reminder-mini" key={item.id}><span className={`reminder-dot ${item.badge_class}`} /><div><strong>{item.document_name}</strong><small>{item.severity_label} · {item.days_remaining < 0 ? "Expired" : item.days_remaining === 0 ? "Today" : `${item.days_remaining} days`}</small></div></div>)}</div> : <EmptyState title="All caught up!" text="No unread reminders right now." />}
        </section>
      </div>
      <section className="panel section-gap"><div className="panel-heading"><div><h2>Recently added</h2><p className="muted">Your latest documents</p></div><Link to="/documents">Browse documents →</Link></div>
        {data.recent_documents.length ? <DocumentTable documents={data.recent_documents} /> : <EmptyState title="No documents yet" text="Add a document to start tracking its expiry date." action={<Link className="button button-primary" to="/documents/new">Add your first document</Link>} />}
      </section>
    </>
  );
}

function Stat({ label, value, icon, tone }) {
  return <div className="stat-card"><span className={`stat-icon ${tone}`}>{icon}</span><div><div className="stat-value">{value}</div><div className="stat-label">{label}</div></div></div>;
}

function Documents({ notify }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const location = useLocation();
  const query = new URLSearchParams(location.search);
  const [filters, setFilters] = useState({ search: query.get("search") || "", type: query.get("type") || "", status: query.get("status") || "", sort: query.get("sort") || "expiry_asc" });
  const [refresh, setRefresh] = useState(0);

  useEffect(() => {
    const params = new URLSearchParams(Object.entries(filters).filter(([, value]) => value));
    request(`/documents?${params}`).then(setData).catch((err) => setError(err.message));
  }, [filters, refresh]);

  async function removeDocument(document) {
    if (!window.confirm(`Delete "${document.document_name}"? This cannot be undone.`)) return;
    try {
      const result = await request(`/documents/${document.id}`, { method: "DELETE" });
      notify(result.message);
      setRefresh((value) => value + 1);
    } catch (err) { notify(err.message); }
  }

  return <>
    <PageHeading eyebrow="YOUR LIBRARY" title="My documents" description={data ? `${data.total_user_docs} document${data.total_user_docs === 1 ? "" : "s"} in your collection` : "Search, sort and manage your important documents."} action={<Link className="button button-primary" to="/documents/new">＋ Add document</Link>} />
    <section className="panel">
      <div className="filter-bar">
        <label className="search-field"><span>⌕</span><input aria-label="Search documents" placeholder="Search name or number…" value={filters.search} onChange={(e) => setFilters({ ...filters, search: e.target.value })} /></label>
        <select aria-label="Filter by category" value={filters.type} onChange={(e) => setFilters({ ...filters, type: e.target.value })}><option value="">All categories</option>{categoryList.map((item) => <option key={item}>{item}</option>)}</select>
        <select aria-label="Filter by status" value={filters.status} onChange={(e) => setFilters({ ...filters, status: e.target.value })}><option value="">All statuses</option><option>Valid</option><option>Expiring Soon</option><option>Expired</option></select>
        <select aria-label="Sort documents" value={filters.sort} onChange={(e) => setFilters({ ...filters, sort: e.target.value })}><option value="expiry_asc">Nearest expiry</option><option value="expiry_desc">Latest expiry</option><option value="name_asc">Name A–Z</option><option value="name_desc">Name Z–A</option><option value="newest">Recently added</option></select>
      </div>
      {error ? <ErrorState message={error} /> : !data ? <Loading /> : data.documents.length ? <DocumentTable documents={data.documents} onDelete={removeDocument} /> : <EmptyState title="No matching documents found" text={data.total_user_docs ? "Try changing your search or filters." : "Add a document to get started."} action={<Link className="button button-primary" to="/documents/new">＋ Add document</Link>} />}
    </section>
  </>;
}

function DocumentTable({ documents, onDelete }) {
  return <div className="table-wrap"><table><thead><tr><th>DOCUMENT</th><th>CATEGORY</th><th>EXPIRY DATE</th><th>STATUS</th><th /></tr></thead><tbody>
    {documents.map((document) => <tr key={document.id}><td><div className="document-title">{document.document_name}</div><div className="table-subtitle">{document.document_number || document.expiry_message}</div></td><td>{document.document_type}</td><td>{formatDate(document.expiry_date)}<div className="table-subtitle">{document.expiry_message}</div></td><td><StatusBadge status={document.status} /></td><td className="row-actions"><Link className="text-button" to={`/documents/${document.id}/edit`}>Edit</Link>{onDelete && <button className="text-button danger-text" onClick={() => onDelete(document)}>Delete</button>}</td></tr>)}
  </tbody></table></div>;
}

function DocumentRows({ documents }) {
  return <div className="simple-list">{documents.map((doc) => <Link className="simple-row" to={`/documents/${doc.id}/edit`} key={doc.id}><span className="doc-square">▤</span><span className="simple-row-main"><strong>{doc.document_name}</strong><small>{doc.document_type} · {doc.expiry_message}</small></span><StatusBadge status={doc.status} /></Link>)}</div>;
}

function DocumentForm({ notify }) {
  const { id } = useParams();
  const navigate = useNavigate();
  const editing = Boolean(id);
  const [document, setDocument] = useState({ document_name: "", document_type: "", document_number: "", issue_date: "", expiry_date: "", notes: "" });
  const [loading, setLoading] = useState(editing);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (!editing) return;
    request(`/documents/${id}`).then(({ document: item }) => setDocument(Object.fromEntries(["document_name", "document_type", "document_number", "issue_date", "expiry_date", "notes"].map((key) => [key, item[key] || ""])))).catch((err) => setError(err.message)).finally(() => setLoading(false));
  }, [editing, id]);

  function update(event) { setDocument({ ...document, [event.target.name]: event.target.value }); }
  async function submit(event) {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      const result = await request(editing ? `/documents/${id}` : "/documents", { method: editing ? "PUT" : "POST", body: JSON.stringify(document) });
      notify(result.message);
      navigate("/documents");
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }
  if (loading) return <Loading />;
  return <>
    <PageHeading eyebrow={editing ? "UPDATE RECORD" : "NEW RECORD"} title={editing ? "Edit document" : "Add a document"} description="Keep the details up to date so your expiry reminders stay accurate." />
    <section className="panel form-panel">
      {error && <div className="alert alert-error" role="alert">{error}</div>}
      <form className="form-stack" onSubmit={submit}>
        <div className="form-grid">
          <Field label="Document name" name="document_name" value={document.document_name} onChange={update} placeholder="e.g. International passport" required />
          <label className="field"><span>Category</span><select name="document_type" value={document.document_type} onChange={update} required><option value="">Select a category</option>{categoryList.map((category) => <option key={category}>{category}</option>)}</select></label>
          <Field label="Document number (optional)" name="document_number" value={document.document_number} onChange={update} placeholder="Enter document number" />
          <Field label="Issue date (optional)" name="issue_date" type="date" value={document.issue_date} onChange={update} />
          <Field label="Expiry date" name="expiry_date" type="date" value={document.expiry_date} onChange={update} required />
          <label className="field field-full"><span>Notes (optional)</span><textarea name="notes" rows="4" value={document.notes} onChange={update} placeholder="Add any useful notes…" /></label>
        </div>
        <div className="form-actions"><Link className="button button-secondary" to="/documents">Cancel</Link><button className="button button-primary" disabled={busy}>{busy ? "Saving…" : editing ? "Save changes" : "Add document"}</button></div>
      </form>
    </section>
  </>;
}

function Reminders({ notify }) {
  const [reminders, setReminders] = useState(null);
  const [error, setError] = useState("");
  const [refresh, setRefresh] = useState(0);
  useEffect(() => { request("/reminders").then(({ reminders: items }) => setReminders(items)).catch((err) => setError(err.message)); }, [refresh]);

  async function perform(id, action) {
    try {
      const result = await request(`/reminders/${id}${action === "dismiss" ? "/dismiss" : ""}`, { method: action === "dismiss" ? "PATCH" : "DELETE" });
      notify(result.message);
      setRefresh((value) => value + 1);
    } catch (err) { notify(err.message); }
  }
  return <>
    <PageHeading eyebrow="STAY ON TRACK" title="Reminders" description="Alerts generated from your upcoming document expiry dates." />
    <section className="panel">{error ? <ErrorState message={error} /> : !reminders ? <Loading /> : reminders.length ? <div className="reminder-list">{reminders.map((item) => <article className={`reminder-card ${item.is_read ? "is-read" : ""}`} key={item.id}><div className={`reminder-icon ${item.badge_class}`}>◷</div><div className="reminder-content"><div className="reminder-title-row"><h3>{item.document_name}</h3><span className={`status-badge ${item.badge_class}`}>{item.severity_label}</span></div><p>{item.message}</p><small>{item.document_type} · Expires {formatDate(item.expiry_date)}</small></div><div className="reminder-actions">{!item.is_read && <button className="text-button" onClick={() => perform(item.id, "dismiss")}>Mark read</button>}<button className="text-button danger-text" onClick={() => perform(item.id, "delete")}>Remove</button></div></article>)}</div> : <EmptyState title="No reminders yet" text="We’ll show alerts here when one of your documents is approaching expiry." />}</section>
  </>;
}

function Account({ user, onDeleted, notify }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();
  async function submit(event) {
    event.preventDefault();
    if (!window.confirm("Permanently delete your account and all document data?")) return;
    setBusy(true);
    setError("");
    try {
      const password = new FormData(event.currentTarget).get("password");
      const result = await request("/auth/account", { method: "DELETE", body: JSON.stringify({ password }) });
      onDeleted();
      notify(result.message);
      navigate("/register");
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }
  return <><PageHeading eyebrow="SETTINGS" title="Account" description="Manage your profile and account data." /><section className="panel account-panel"><h2>Profile</h2><p><strong>Name</strong><span>{user.name}</span></p><p><strong>Email</strong><span>{user.email}</span></p></section><section className="panel account-panel delete-panel"><h2>Delete account</h2><p className="muted">This permanently deletes your account, documents and reminders.</p>{error && <div className="alert alert-error">{error}</div>}<form className="form-stack delete-form" onSubmit={submit}><Field label="Confirm your password" name="password" type="password" required /><button className="button button-danger" disabled={busy}>{busy ? "Deleting…" : "Permanently delete account"}</button></form></section></>;
}

function Field({ label, ...props }) {
  return <label className="field"><span>{label}</span><input {...props} /></label>;
}
function StatusBadge({ status }) { return <span className={`status-badge ${status === "Valid" ? "badge-valid" : status === "Expired" ? "badge-expired" : "badge-expiring"}`}>{status}</span>; }
function EmptyState({ title, text, action }) { return <div className="empty-state"><span className="empty-icon">▤</span><h3>{title}</h3><p>{text}</p>{action}</div>; }
function ErrorState({ message }) { return <div className="alert alert-error" role="alert">{message}</div>; }
function Loading() { return <div className="inline-loading">Loading…</div>; }
function formatDate(value) { return new Date(`${value}T00:00:00`).toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" }); }

export default App;
