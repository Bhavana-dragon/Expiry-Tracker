/**
 * Personal Document Expiry Reminder System
 * Vanilla JavaScript UI Controller
 * 
 * Handles mobile drawer, live date validation, delete confirmation modal,
 * view toggling, and instant client-side table filtering.
 */

document.addEventListener("DOMContentLoaded", () => {
    initMobileNavigation();
    initPasswordToggle();
    initDateValidation();
    initDeleteModal();
    initViewModeToggle();
    initClientFilter();
});

/* -------------------------------------------------------------
   1. Mobile Sidebar Navigation
   ------------------------------------------------------------- */
function initMobileNavigation() {
    const sidebar = document.getElementById("appSidebar");
    const toggleBtn = document.getElementById("mobileMenuToggle");
    const closeBtn = document.getElementById("sidebarCloseBtn");
    const overlay = document.getElementById("sidebarOverlay");

    if (!sidebar || !toggleBtn) return;

    function openSidebar() {
        sidebar.classList.add("sidebar-open");
        if (overlay) overlay.classList.add("active");
        document.body.style.overflow = "hidden";
    }

    function closeSidebar() {
        sidebar.classList.remove("sidebar-open");
        if (overlay) overlay.classList.remove("active");
        document.body.style.overflow = "";
    }

    toggleBtn.addEventListener("click", openSidebar);
    if (closeBtn) closeBtn.addEventListener("click", closeSidebar);
    if (overlay) overlay.addEventListener("click", closeSidebar);

    // Close on Escape key
    document.addEventListener("keydown", (e) => {
        if (e.key === "Escape" && sidebar.classList.contains("sidebar-open")) {
            closeSidebar();
        }
    });
}

/* -------------------------------------------------------------
   2. Password Visibility Toggle
   ------------------------------------------------------------- */
function initPasswordToggle() {
    const toggleBtn = document.getElementById("togglePasswordBtn");
    const passwordInput = document.getElementById("password");

    if (!toggleBtn || !passwordInput) return;

    toggleBtn.addEventListener("click", () => {
        const isPassword = passwordInput.getAttribute("type") === "password";
        passwordInput.setAttribute("type", isPassword ? "text" : "password");
        toggleBtn.setAttribute("aria-label", isPassword ? "Hide password" : "Show password");
        toggleBtn.style.color = isPassword ? "var(--color-primary)" : "var(--text-muted)";
    });
}

/* -------------------------------------------------------------
   3. Live Date Validation (Issue Date <= Expiry Date)
   ------------------------------------------------------------- */
function initDateValidation() {
    const docForm = document.getElementById("documentForm");
    const issueDateInput = document.getElementById("issue_date");
    const expiryDateInput = document.getElementById("expiry_date");
    const feedbackBox = document.getElementById("dateValidationFeedback");
    const messageSpan = document.getElementById("dateValidationMessage");

    if (!docForm || !expiryDateInput) return;

    function validateDates() {
        const issueVal = issueDateInput ? issueDateInput.value : "";
        const expiryVal = expiryDateInput.value;

        if (issueVal && expiryVal) {
            const issueDate = new Date(issueVal);
            const expiryDate = new Date(expiryVal);

            if (issueDate > expiryDate) {
                if (feedbackBox && messageSpan) {
                    messageSpan.textContent = "Issue date cannot be later than expiry date.";
                    feedbackBox.style.display = "flex";
                }
                expiryDateInput.setCustomValidity("Expiry date must be on or after issue date.");
                return false;
            }
        }

        if (feedbackBox) {
            feedbackBox.style.display = "none";
        }
        expiryDateInput.setCustomValidity("");
        return true;
    }

    if (issueDateInput) {
        issueDateInput.addEventListener("change", validateDates);
    }
    expiryDateInput.addEventListener("change", validateDates);

    docForm.addEventListener("submit", (e) => {
        if (!validateDates()) {
            e.preventDefault();
            if (expiryDateInput) expiryDateInput.focus();
        }
    });
}

/* -------------------------------------------------------------
   4. Delete Confirmation Modal
   ------------------------------------------------------------- */
function initDeleteModal() {
    const modal = document.getElementById("confirmationModal");
    const modalMessage = document.getElementById("modalMessage");
    const modalForm = document.getElementById("modalConfirmForm");
    const cancelBtn = document.getElementById("modalCancelBtn");
    const closeBtn = document.getElementById("modalCloseBtn");

    if (!modal || !modalForm) return;

    function openModal(docId, docName) {
        modalMessage.innerHTML = `Are you sure you want to delete <strong>${escapeHtml(docName)}</strong>?<br><span style="font-size: 0.88rem; color: var(--text-muted); margin-top: 0.4rem; display: block;">This will permanently remove the record and all associated reminder alerts.</span>`;
        modalForm.action = `/documents/delete/${docId}`;
        modal.style.display = "flex";
        document.body.style.overflow = "hidden";
        if (cancelBtn) cancelBtn.focus();
    }

    function closeModal() {
        modal.style.display = "none";
        document.body.style.overflow = "";
    }

    // Attach to all delete buttons
    document.querySelectorAll(".btn-delete-doc").forEach((btn) => {
        btn.addEventListener("click", () => {
            const docId = btn.getAttribute("data-doc-id");
            const docName = btn.getAttribute("data-doc-name") || "this document";
            openModal(docId, docName);
        });
    });

    if (cancelBtn) cancelBtn.addEventListener("click", closeModal);
    if (closeBtn) closeBtn.addEventListener("click", closeModal);

    modal.addEventListener("click", (e) => {
        if (e.target === modal) closeModal();
    });

    document.addEventListener("keydown", (e) => {
        if (e.key === "Escape" && modal.style.display === "flex") {
            closeModal();
        }
    });
}

/* -------------------------------------------------------------
   5. View Mode Toggle (Table / Card Grid)
   ------------------------------------------------------------- */
function initViewModeToggle() {
    const tableBtn = document.getElementById("viewModeTableBtn");
    const cardsBtn = document.getElementById("viewModeCardsBtn");
    const tableView = document.getElementById("tableViewContainer");
    const cardsView = document.getElementById("cardsViewContainer");

    if (!tableBtn || !cardsBtn || !tableView || !cardsView) return;

    function setView(mode) {
        if (mode === "cards") {
            tableView.style.display = "none";
            cardsView.style.display = "block";
            cardsBtn.classList.add("active");
            tableBtn.classList.remove("active");
            localStorage.setItem("docViewMode", "cards");
        } else {
            tableView.style.display = "block";
            cardsView.style.display = "none";
            tableBtn.classList.add("active");
            cardsBtn.classList.remove("active");
            localStorage.setItem("docViewMode", "table");
        }
    }

    // Load saved preference
    const savedMode = localStorage.getItem("docViewMode") || "table";
    setView(savedMode);

    tableBtn.addEventListener("click", () => setView("table"));
    cardsBtn.addEventListener("click", () => setView("cards"));
}

/* -------------------------------------------------------------
   6. Client-Side Instant Table Filtering (Enhancement)
   ------------------------------------------------------------- */
function initClientFilter() {
    const searchInput = document.getElementById("searchInput");
    const rows = document.querySelectorAll(".doc-row");

    if (!searchInput || rows.length === 0) return;

    // Fast client-side keystroke filter on the current result set
    searchInput.addEventListener("input", () => {
        const query = searchInput.value.trim().toLowerCase();

        rows.forEach((row) => {
            const name = row.getAttribute("data-name") || "";
            const textContent = row.textContent.toLowerCase();
            if (!query || name.includes(query) || textContent.includes(query)) {
                row.style.display = "";
            } else {
                row.style.display = "none";
            }
        });
    });
}

/**
 * Utility function to prevent XSS in modal messages
 */
function escapeHtml(str) {
    if (!str) return "";
    return str
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}
