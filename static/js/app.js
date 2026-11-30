// ==========================================================================
// KIANVISION HEALTH — Core Frontend Application Logic
// Care, Connected. Healthcare, Simplified.
// ==========================================================================

// Application State
let currentPortal = "patient"; // "patient", "doctor", "admin"
let currentUser = null;        // Authenticated user object
let currentRole = null;        // "Patient", "Doctor", "Admin"
let csrfToken = "";

let globalDoctors = [];
let globalPatients = [];
let globalAppointments = [];

// API Request Wrapper with CSRF and Session Support
async function apiRequest(endpoint, options = {}) {
  const headers = options.headers || {};
  const method = (options.method || "GET").toUpperCase();
  if (method !== "GET" && method !== "HEAD") {
    headers["Content-Type"] = "application/json";
  }
  if (csrfToken) {
    headers["X-CSRF-Token"] = csrfToken;
  }

  // Strictly rely on verified server-side session cookies (HttpOnly, SameSite=Lax)
  options.headers = headers;
  options.credentials = "same-origin"; // Ensure session cookie is sent

  try {
    const res = await fetch(endpoint, options);
    const contentType = res.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
      const data = await res.json();
      return { ok: res.ok, status: res.status, data };
    }
    const text = await res.text();
    return { ok: res.ok, status: res.status, data: text };
  } catch (err) {
    console.error("API Request Error:", err);
    return { ok: false, status: 0, data: { error: "Network connection error" } };
  }
}

// Initialize Application on DOM Ready
document.addEventListener("DOMContentLoaded", async () => {
  // Fetch CSRF Token
  const csrfRes = await apiRequest("/api/auth/csrf");
  if (csrfRes.ok && csrfRes.data.csrf_token) {
    csrfToken = csrfRes.data.csrf_token;
  }

  // Check Current Session
  await checkAuthSession();

  // Load Initial Doctors
  await loadDoctors();

  // Initialize booking date to today
  const today = new Date().toISOString().split("T")[0];
  const bookDateInput = document.getElementById("bookDate");
  if (bookDateInput) {
    bookDateInput.value = today;
    bookDateInput.min = today;
  }
  const rescheduleDateInput = document.getElementById("rescheduleDate");
  if (rescheduleDateInput) {
    rescheduleDateInput.min = today;
  }

  // Populate Demo Quick-Pick Buttons
  renderDemoQuickPicks();

  // Set up periodic notifications check (every 30 seconds)
  setInterval(() => {
    if (currentUser) {
      loadNotifications();
    }
  }, 30000);
});

// -----------------------------------------------------------------------------
// Authentication & Session Management
// -----------------------------------------------------------------------------
async function checkAuthSession() {
  const res = await apiRequest("/api/auth/me");
  if (res.ok && res.data.authenticated) {
    currentUser = res.data.user;
    currentRole = res.data.role;
    if (res.data.csrf_token) csrfToken = res.data.csrf_token;
    updateAuthUI();

    // Auto-navigate to user's portal
    const targetPortal = currentRole.toLowerCase();
    switchPortal(targetPortal);
    loadNotifications();
  } else {
    currentUser = null;
    currentRole = null;
    updateAuthUI();
  }
}

function toggleProfileDropdown() {
  const dropdown = document.getElementById("userProfileDropdown");
  if (!dropdown) return;
  dropdown.classList.toggle("show");
}

function closeProfileDropdown() {
  const dropdown = document.getElementById("userProfileDropdown");
  if (dropdown) dropdown.classList.remove("show");
}

// Close dropdown when clicking outside
document.addEventListener("click", (e) => {
  const wrapper = document.getElementById("userProfileWrapper");
  if (wrapper && !wrapper.contains(e.target)) {
    closeProfileDropdown();
  }
});

function pluralize(count, singular, plural) {
  return count === 1 ? singular : plural;
}

function formatFullDate(dateStr) {
  if (!dateStr) return "";
  try {
    const parts = dateStr.split("-");
    if (parts.length === 3) {
      const year = parseInt(parts[0], 10);
      const month = parseInt(parts[1], 10) - 1;
      const day = parseInt(parts[2], 10);
      const d = new Date(year, month, day);
      return d.toLocaleDateString("en-US", { weekday: "long", year: "numeric", month: "long", day: "numeric" });
    }
    return dateStr;
  } catch (e) {
    return dateStr;
  }
}

function getDoctorInitial(name) {
  if (!name) return "D";
  const clean = name.replace(/^Dr\.\s*/i, "").trim();
  return clean ? clean.charAt(0).toUpperCase() : "D";
}

// -----------------------------------------------------------------------------
// Authentication Layout & Role Tab Switching
// -----------------------------------------------------------------------------
function switchAuthRole(role) {
  const authLayout = document.getElementById("authLayout");
  if (authLayout) authLayout.setAttribute("data-auth-role", role);
  const roles = ["patient", "doctor", "admin"];
  roles.forEach(r => {
    const tab = document.getElementById(`authTab${capitalize(r)}`);
    const card = document.getElementById(`authCard${capitalize(r)}`);
    const isActive = (r === role);
    if (tab) {
      tab.classList.toggle("active", isActive);
      tab.setAttribute("aria-selected", isActive ? "true" : "false");
    }
    if (card) {
      card.classList.toggle("active", isActive);
      card.style.display = isActive ? "block" : "none";
    }
  });
}

function togglePasswordVisibility(inputId, btn) {
  const input = document.getElementById(inputId);
  if (!input) return;
  const isPassword = input.type === "password";
  input.type = isPassword ? "text" : "password";
  const icon = btn.querySelector("i");
  if (icon) {
    icon.className = isPassword ? "fa-regular fa-eye-slash" : "fa-regular fa-eye";
  }
}

function updateAuthUI() {
  const authLayout = document.getElementById("authLayout");
  const authenticatedApp = document.getElementById("authenticatedApp");
  const nameEl = document.getElementById("userDisplayName");
  const roleEl = document.getElementById("userRoleLabel");
  const avatarEl = document.getElementById("userAvatar");
  const logoutBtn = document.getElementById("btnLogout");
  const dropdownNameEl = document.getElementById("dropdownUserName");
  const dropdownEmailEl = document.getElementById("dropdownUserEmail");
  const dropdownItemsEl = document.getElementById("dropdownRoleItems");
  const roleSelectorPill = document.getElementById("portalRoleSelector");
  const triggerEl = document.getElementById("userProfileTrigger");

  if (currentUser) {
    if (authLayout) authLayout.style.display = "none";
    if (authenticatedApp) authenticatedApp.style.display = "flex";

    if (nameEl) nameEl.textContent = currentUser.name || "User";
    if (roleEl) roleEl.innerHTML = `${capitalize(currentRole)} <i class="fa-solid fa-chevron-down role-caret"></i>`;
    if (triggerEl) {
      const titleText = `${capitalize(currentRole)} Account Menu`;
      triggerEl.setAttribute("title", titleText);
      triggerEl.setAttribute("aria-label", titleText);
    }
    if (avatarEl) {
      avatarEl.textContent = (currentRole && currentRole.toLowerCase() === "doctor")
        ? getDoctorInitial(currentUser.name)
        : (currentUser.name || "U").charAt(0).toUpperCase();
    }
    if (logoutBtn) logoutBtn.style.display = "block";
    if (dropdownNameEl) dropdownNameEl.textContent = currentUser.name || "User";
    if (dropdownEmailEl) {
      if (currentRole && currentRole.toLowerCase() === "doctor") {
        dropdownEmailEl.textContent = `${currentUser.specialization || "Physician"} • Verified`;
      } else {
        dropdownEmailEl.textContent = currentUser.email || `${capitalize(currentRole)} Account`;
      }
    }

    // Hide top portal switcher whenever user is authenticated
    if (roleSelectorPill) {
      roleSelectorPill.style.display = "none";
    }

    // Role-specific dropdown navigation links
    if (dropdownItemsEl) {
      const role = (currentRole || "").toLowerCase();
      if (role === "doctor") {
        dropdownItemsEl.innerHTML = `
          <a href="#doctor-dashboard" class="profile-dropdown-item" onclick="showDoctorTab('dashboard'); closeProfileDropdown();">
            <i class="fa-solid fa-chart-pie"></i> Clinical Dashboard
          </a>
          <a href="#doctor-queue" class="profile-dropdown-item" onclick="showDoctorTab('queue'); closeProfileDropdown();">
            <i class="fa-solid fa-list-check"></i> Today's Queue
          </a>
          <a href="#doctor-appointments" class="profile-dropdown-item" onclick="showDoctorTab('appointments'); closeProfileDropdown();">
            <i class="fa-solid fa-calendar-days"></i> All Consultations
          </a>
          <a href="#doctor-completed" class="profile-dropdown-item" onclick="showDoctorTab('completed'); closeProfileDropdown();">
            <i class="fa-solid fa-clipboard-check"></i> Completed Records
          </a>
          <a href="#doctor-patients" class="profile-dropdown-item" onclick="showDoctorTab('patients'); closeProfileDropdown();">
            <i class="fa-solid fa-hospital-user"></i> Patient Directory
          </a>
          <a href="#doctor-schedule" class="profile-dropdown-item" onclick="showDoctorTab('schedule'); closeProfileDropdown();">
            <i class="fa-solid fa-clock"></i> Schedule & Hours
          </a>
          <a href="#doctor-profile" class="profile-dropdown-item" onclick="showDoctorTab('profile'); closeProfileDropdown();">
            <i class="fa-solid fa-id-card-clip"></i> My Profile
          </a>
        `;
      } else if (role === "patient") {
        dropdownItemsEl.innerHTML = `
          <a href="#patient-dashboard" class="profile-dropdown-item" onclick="showPatientTab('dashboard'); closeProfileDropdown();">
            <i class="fa-solid fa-chart-pie"></i> Patient Dashboard
          </a>
          <a href="#patient-profile" class="profile-dropdown-item" onclick="showPatientTab('profile'); closeProfileDropdown();">
            <i class="fa-regular fa-user"></i> My Profile
          </a>
          <a href="#patient-appointments" class="profile-dropdown-item" onclick="showPatientTab('appointments'); closeProfileDropdown();">
            <i class="fa-regular fa-calendar-check"></i> My Appointments
          </a>
          <a href="#patient-prescriptions" class="profile-dropdown-item" onclick="showPatientTab('prescriptions'); closeProfileDropdown();">
            <i class="fa-solid fa-prescription-bottle-medical"></i> Prescriptions
          </a>
          <a href="#patient-history" class="profile-dropdown-item" onclick="showPatientTab('history'); closeProfileDropdown();">
            <i class="fa-solid fa-clock-rotate-left"></i> Medical History
          </a>
        `;
      } else if (role === "admin") {
        dropdownItemsEl.innerHTML = `
          <a href="#admin-overview" class="profile-dropdown-item" onclick="showAdminTab('overview'); closeProfileDropdown();">
            <i class="fa-solid fa-chart-pie"></i> Operations Overview
          </a>
          <a href="#admin-appointments" class="profile-dropdown-item" onclick="showAdminTab('appointments'); closeProfileDropdown();">
            <i class="fa-solid fa-calendar-days"></i> All Appointments
          </a>
          <a href="#admin-doctors" class="profile-dropdown-item" onclick="showAdminTab('doctors'); closeProfileDropdown();">
            <i class="fa-solid fa-user-doctor"></i> Doctor Management
          </a>
          <a href="#admin-patients" class="profile-dropdown-item" onclick="showAdminTab('patients'); closeProfileDropdown();">
            <i class="fa-solid fa-hospital-user"></i> Patient Directory
          </a>
          <a href="#admin-analytics" class="profile-dropdown-item" onclick="showAdminTab('analytics'); closeProfileDropdown();">
            <i class="fa-solid fa-chart-line"></i> Operational Analytics
          </a>
          <a href="#admin-audit" class="profile-dropdown-item" onclick="showAdminTab('audit'); closeProfileDropdown();">
            <i class="fa-solid fa-fingerprint"></i> Audit Trail
          </a>
        `;
      }
    }
  } else {
    if (authLayout) authLayout.style.display = "flex";
    if (authenticatedApp) authenticatedApp.style.display = "none";

    if (nameEl) nameEl.textContent = "Sign In";
    if (roleEl) roleEl.innerHTML = `Guest <i class="fa-solid fa-chevron-down role-caret"></i>`;
    if (avatarEl) avatarEl.textContent = "G";
    if (logoutBtn) logoutBtn.style.display = "none";
    if (dropdownNameEl) dropdownNameEl.textContent = "Guest";
    if (dropdownEmailEl) dropdownEmailEl.textContent = "Not signed in";
    if (roleSelectorPill) roleSelectorPill.style.display = "none";
    if (dropdownItemsEl) dropdownItemsEl.innerHTML = "";
    if (triggerEl) {
      triggerEl.setAttribute("title", "Account Menu");
      triggerEl.setAttribute("aria-label", "Account Menu");
    }
  }

  // Update portal view visibility based on auth
  renderPortalViews();
}

async function handleLogout() {
  await apiRequest("/api/auth/logout", { method: "POST" });
  currentUser = null;
  currentRole = null;
  window.location.hash = "";
  
  // Clear any passwords in auth form
  const pPass = document.getElementById("patientLoginPassword");
  if (pPass) pPass.value = "";
  const dPass = document.getElementById("doctorLoginPassword");
  if (dPass) dPass.value = "";
  const aPass = document.getElementById("adminPasswordInput");
  if (aPass) aPass.value = "";

  updateAuthUI();
  showToast("You have been signed out.", "info");
}

function closeMobileSidebar() {
  const sidebar = document.getElementById("appSidebar");
  if (sidebar && sidebar.classList.contains("mobile-open")) {
    sidebar.classList.remove("mobile-open");
  }
}

// -----------------------------------------------------------------------------
// Portal & Navigation Switching
// -----------------------------------------------------------------------------
function switchPortal(portal) {
  currentPortal = portal;

  // Update center pills
  const pBtn = document.getElementById("btnRolePatient");
  const dBtn = document.getElementById("btnRoleDoctor");
  const aBtn = document.getElementById("btnRoleAdmin");
  if (pBtn) pBtn.classList.toggle("active", portal === "patient");
  if (dBtn) dBtn.classList.toggle("active", portal === "doctor");
  if (aBtn) aBtn.classList.toggle("active", portal === "admin");

  // Update visible sidebar menu
  const pNav = document.getElementById("navMenuPatient");
  const dNav = document.getElementById("navMenuDoctor");
  const aNav = document.getElementById("navMenuAdmin");
  if (pNav) pNav.style.display = portal === "patient" ? "flex" : "none";
  if (dNav) dNav.style.display = portal === "doctor" ? "flex" : "none";
  if (aNav) aNav.style.display = portal === "admin" ? "flex" : "none";

  // Cleanly navigate to role's default dashboard and set hash
  if (portal === "patient") {
    showPatientTab("dashboard");
    window.location.hash = "patient-dashboard";
  } else if (portal === "doctor") {
    showDoctorTab("dashboard");
    window.location.hash = "doctor-dashboard";
  } else if (portal === "admin") {
    showAdminTab("overview");
    window.location.hash = "admin-overview";
  }

  renderPortalViews();
}

function renderPortalViews() {
  const authLayout = document.getElementById("authLayout");
  const authenticatedApp = document.getElementById("authenticatedApp");

  if (!currentUser) {
    document.body.classList.remove("role-doctor");
    if (authLayout) authLayout.style.display = "flex";
    if (authenticatedApp) authenticatedApp.style.display = "none";
    return;
  }

  if (authLayout) authLayout.style.display = "none";
  if (authenticatedApp) authenticatedApp.style.display = "flex";

  const pRole = (currentRole || "").toLowerCase();
  document.body.classList.toggle("role-doctor", pRole === "doctor");
  const portalPatient = document.getElementById("portalPatient");
  const portalDoctor = document.getElementById("portalDoctor");
  const portalAdmin = document.getElementById("portalAdmin");

  if (portalPatient) portalPatient.style.display = (currentPortal === "patient") ? "block" : "none";
  if (portalDoctor) portalDoctor.style.display = (currentPortal === "doctor") ? "block" : "none";
  if (portalAdmin) portalAdmin.style.display = (currentPortal === "admin") ? "block" : "none";

  if (currentPortal === "patient" && pRole === "patient") {
    loadPatientDashboard();
  } else if (currentPortal === "doctor" && pRole === "doctor") {
    loadDoctorDashboard();
  } else if (currentPortal === "admin" && pRole === "admin") {
    loadAdminOverview();
  }
}

function toggleSidebar() {
  const sidebar = document.getElementById("appSidebar");
  if (sidebar) sidebar.classList.toggle("mobile-open");
}

// Sub-Tab Switchers
function showPatientTab(tabName) {
  closeMobileSidebar();
  const tabs = ["dashboard", "book", "doctors", "appointments", "prescriptions", "history", "profile"];
  tabs.forEach(t => {
    const el = document.getElementById("tabPatient" + capitalize(t));
    if (el) el.classList.toggle("active", t === tabName);
  });
  // Update sidebar active link
  document.querySelectorAll("#navMenuPatient .nav-item").forEach(a => {
    a.classList.toggle("active", a.getAttribute("href") === `#patient-${tabName}`);
  });

  if (tabName === "appointments") loadPatientAppointments();
  if (tabName === "prescriptions") loadPatientPrescriptions();
  if (tabName === "history") loadPatientHistory();
  if (tabName === "doctors") renderDoctorDirectory();
  if (tabName === "book") renderBookingDoctorSelection();
  if (tabName === "profile") loadPatientProfile();
}

function showDoctorTab(tabName) {
  closeMobileSidebar();
  const tabs = ["dashboard", "queue", "appointments", "completed", "patients", "schedule", "profile"];
  tabs.forEach(t => {
    const el = document.getElementById("tabDoctor" + capitalize(t));
    if (el) el.classList.toggle("active", t === tabName);
  });
  document.querySelectorAll("#navMenuDoctor .nav-item").forEach(a => {
    a.classList.toggle("active", a.getAttribute("href") === `#doctor-${tabName}`);
  });

  if (tabName === "queue") loadDoctorQueue();
  if (tabName === "appointments") loadDoctorAllAppointments();
  if (tabName === "completed") loadDoctorCompleted();
  if (tabName === "patients") loadDoctorPatients();
  if (tabName === "schedule") loadDoctorSchedule();
  if (tabName === "profile") loadDoctorProfileForm();
}

function showAdminTab(tabName) {
  closeMobileSidebar();
  const tabs = ["overview", "doctors", "patients", "appointments", "analytics", "audit"];
  tabs.forEach(t => {
    const el = document.getElementById("tabAdmin" + capitalize(t));
    if (el) el.classList.toggle("active", t === tabName);
  });
  document.querySelectorAll("#navMenuAdmin .nav-item").forEach(a => {
    a.classList.toggle("active", a.getAttribute("href") === `#admin-${tabName}`);
  });

  if (tabName === "doctors") loadAdminDoctors();
  if (tabName === "patients") loadAdminPatients();
  if (tabName === "appointments") loadAdminAppointments();
  if (tabName === "analytics") loadAdminAnalytics();
  if (tabName === "audit") loadAdminAuditLogs();
}

// Role-Based Hash Synchronization
window.addEventListener("hashchange", () => {
  if (!currentUser) return;
  const hash = (window.location.hash || "").replace("#", "");
  if (!hash) return;
  const role = (currentRole || "").toLowerCase();

  if (role === "patient") {
    if (hash.startsWith("patient-")) {
      showPatientTab(hash.replace("patient-", ""));
    } else {
      window.location.hash = "patient-dashboard";
    }
  } else if (role === "doctor") {
    if (hash.startsWith("doctor-")) {
      showDoctorTab(hash.replace("doctor-", ""));
    } else {
      window.location.hash = "doctor-dashboard";
    }
  } else if (role === "admin") {
    if (hash.startsWith("admin-")) {
      showAdminTab(hash.replace("admin-", ""));
    } else {
      window.location.hash = "admin-overview";
    }
  }
});

// -----------------------------------------------------------------------------
// UI Utilities & Accessibility
// -----------------------------------------------------------------------------
function setBtnLoading(btn, isLoading) {
  if (!btn) return;
  if (isLoading) {
    btn.classList.add("is-loading");
    btn.disabled = true;
  } else {
    btn.classList.remove("is-loading");
    btn.disabled = false;
  }
}

// Global Accessibility: Close active modals on Escape key
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    document.querySelectorAll(".modal-backdrop.show").forEach(m => {
      m.classList.remove("show");
    });
  }
});

// -----------------------------------------------------------------------------
// Authentication Handlers
// -----------------------------------------------------------------------------
async function handlePatientAuthSubmit(e) {
  e.preventDefault();
  const btn = e.target.querySelector("button[type='submit']");
  setBtnLoading(btn, true);
  try {
    const ident = document.getElementById("patientLoginIdent").value.trim();
    const pass = document.getElementById("patientLoginPassword").value.trim() || "password123";

    const res = await apiRequest("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ role: "Patient", identifier: ident, password: pass })
    });

    if (res.ok && res.data.success) {
      currentUser = res.data.user;
      currentRole = "Patient";
      if (res.data.csrf_token) csrfToken = res.data.csrf_token;
      updateAuthUI();
      switchPortal("patient");
      showToast(`Welcome back, ${currentUser.name}!`, "success");
      loadNotifications();
    } else {
      showToast(res.data.error || "Authentication failed", "error");
    }
  } finally {
    setBtnLoading(btn, false);
  }
}

async function handleDoctorAuthSubmit(e) {
  e.preventDefault();
  const btn = e.target.querySelector("button[type='submit']");
  setBtnLoading(btn, true);
  try {
    const ident = document.getElementById("doctorLoginIdent").value.trim();
    const pass = document.getElementById("doctorLoginPassword").value.trim() || "password123";

    const res = await apiRequest("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ role: "Doctor", identifier: ident, password: pass })
    });

    if (res.ok && res.data.success) {
      currentUser = res.data.user;
      currentRole = "Doctor";
      if (res.data.csrf_token) csrfToken = res.data.csrf_token;
      updateAuthUI();
      switchPortal("doctor");
      const docSalutation = currentUser.name.startsWith("Dr.") ? currentUser.name : `Dr. ${currentUser.name}`;
      showToast(`Welcome, ${docSalutation}!`, "success");
      loadNotifications();
    } else {
      showToast(res.data.error || "Authentication failed", "error");
    }
  } finally {
    setBtnLoading(btn, false);
  }
}

async function handleAdminAuthSubmit(e) {
  e.preventDefault();
  const btn = e.target.querySelector("button[type='submit']");
  setBtnLoading(btn, true);
  try {
    const pass = document.getElementById("adminPasswordInput").value.trim();

    const res = await apiRequest("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ role: "Admin", identifier: "admin", password: pass })
    });

    if (res.ok && res.data.success) {
      currentUser = res.data.user;
      currentRole = "Admin";
      if (res.data.csrf_token) csrfToken = res.data.csrf_token;
      updateAuthUI();
      switchPortal("admin");
      showToast("Hospital Administrator authenticated.", "success");
      loadNotifications();
    } else {
      showToast(res.data.error || "Invalid administrator credentials", "error");
    }
  } finally {
    setBtnLoading(btn, false);
  }
}

function renderDemoQuickPicks() {
  const patientQuick = document.getElementById("patientQuickSelect");
  if (patientQuick) {
    patientQuick.innerHTML = `
      <button type="button" class="chip-btn" onclick="quickLoginPatient('1')"><i class="fa-solid fa-user"></i> Alice Smith (#1)</button>
      <button type="button" class="chip-btn" onclick="quickLoginPatient('2')"><i class="fa-solid fa-user"></i> Bob Miller (#2)</button>
      <button type="button" class="chip-btn" onclick="quickLoginPatient('3')"><i class="fa-solid fa-user"></i> Chloe Garcia (#3)</button>
    `;
  }

  const doctorQuick = document.getElementById("doctorQuickSelect");
  if (doctorQuick) {
    doctorQuick.innerHTML = `
      <button type="button" class="chip-btn" onclick="quickLoginDoctor('1')"><i class="fa-solid fa-stethoscope"></i> Dr. Sarah Jenkins (Cardiology)</button>
      <button type="button" class="chip-btn" onclick="quickLoginDoctor('2')"><i class="fa-solid fa-stethoscope"></i> Dr. Rajesh Sharma (Neurology)</button>
      <button type="button" class="chip-btn" onclick="quickLoginDoctor('3')"><i class="fa-solid fa-stethoscope"></i> Dr. Emily Chen (Pediatrics)</button>
    `;
  }
}

function quickLoginPatient(id) {
  const ident = document.getElementById("patientLoginIdent");
  const pass = document.getElementById("patientLoginPassword");
  if (ident) ident.value = id;
  if (pass) pass.value = "password123";
  const form = document.getElementById("patientAuthForm");
  if (form) form.dispatchEvent(new Event("submit", { cancelable: true }));
}

function quickLoginDoctor(id) {
  const ident = document.getElementById("doctorLoginIdent");
  const pass = document.getElementById("doctorLoginPassword");
  if (ident) ident.value = id;
  if (pass) pass.value = "password123";
  const form = document.getElementById("doctorAuthForm");
  if (form) form.dispatchEvent(new Event("submit", { cancelable: true }));
}

function quickLoginAdmin() {
  const pass = document.getElementById("adminPasswordInput");
  if (pass) pass.value = "admin123";
  const form = document.getElementById("adminAuthForm");
  if (form) form.dispatchEvent(new Event("submit", { cancelable: true }));
}

// -----------------------------------------------------------------------------
// In-App Notifications
// -----------------------------------------------------------------------------
async function loadNotifications() {
  if (!currentUser) return;
  const res = await apiRequest("/api/notifications");
  if (res.ok && Array.isArray(res.data)) {
    renderNotifications(res.data);
  }
}

function renderNotifications(notifs) {
  const badge = document.getElementById("notifBadge");
  const list = document.getElementById("notificationList");
  const unreadCount = notifs.filter(n => !n.is_read).length;

  if (unreadCount > 0) {
    badge.textContent = unreadCount;
    badge.style.display = "flex";
  } else {
    badge.style.display = "none";
  }

  if (notifs.length === 0) {
    list.innerHTML = `<div class="empty-notif">No notifications yet.</div>`;
    return;
  }

  list.innerHTML = notifs.map(n => `
    <div class="notif-item ${n.is_read ? '' : 'unread'}" onclick="markNotificationRead(${n.id})">
      <div class="notif-icon"><i class="fa-solid fa-bell"></i></div>
      <div class="notif-content">
        <strong>${escapeHtml(n.title)}</strong>
        <p>${escapeHtml(n.message)}</p>
        <span class="notif-time">${formatTimestamp(n.created_at)}</span>
      </div>
    </div>
  `).join("");
}

async function markNotificationRead(id) {
  await apiRequest(`/api/notifications/${id}/read`, { method: "POST" });
  loadNotifications();
}

async function markAllNotificationsAsRead() {
  await apiRequest("/api/notifications/read-all", { method: "POST" });
  loadNotifications();
}

function toggleNotificationDropdown() {
  const dd = document.getElementById("notificationDropdown");
  dd.classList.toggle("show");
}

// Close notification dropdown when clicking outside
document.addEventListener("click", (e) => {
  const wrap = document.querySelector(".notification-wrapper");
  if (wrap && !wrap.contains(e.target)) {
    document.getElementById("notificationDropdown").classList.remove("show");
  }
});

// -----------------------------------------------------------------------------
// System Summary & Global Data
// -----------------------------------------------------------------------------
async function loadDoctors() {
  const res = await apiRequest("/api/doctors");
  if (res.ok && Array.isArray(res.data)) {
    globalDoctors = res.data;
  }
}

async function loadSystemSummary() {
  const res = await apiRequest("/api/summary");
  if (res.ok && res.data) {
    const s = res.data;
    const setVal = (id, val) => {
      const el = document.getElementById(id);
      if (el) el.textContent = val;
    };
    setVal("admStatPatients", s.patients || 0);
    setVal("admStatDoctors", s.active_doctors || s.doctors || 0);
    setVal("admStatScheduled", s.scheduled || 0);
    setVal("admStatCompleted", s.completed || 0);
  }
}

// -----------------------------------------------------------------------------
// PATIENT PORTAL LOGIC
// -----------------------------------------------------------------------------
async function loadPatientDashboard() {
  if (!currentUser || (currentRole && currentRole.toLowerCase() !== "patient")) return;
  const patientDisplayName = (currentUser.name || "Patient").replace(/^Patient\s*/i, "");
  document.getElementById("patientGreeting").textContent = `Welcome back, ${patientDisplayName} 👋`;
  const subEl = document.getElementById("patientSubGreeting");
  if (subEl) subEl.textContent = "Your healthcare, appointments and records in one secure place.";

  // Fetch patient appointments
  const res = await apiRequest(`/api/appointments?patient_id=${currentUser.id}`);
  let upcoming = [];
  let completed = [];
  let cancelled = [];

  if (res.ok && Array.isArray(res.data)) {
    const appts = res.data;
    upcoming = appts.filter(a => (a.status === "Scheduled" || a.status === "Rescheduled") && a.appointment_date >= todayStr());
    completed = appts.filter(a => a.status === "Completed");
    cancelled = appts.filter(a => a.status === "Cancelled");
  }

  // Fetch prescriptions
  let rxData = [];
  const rxRes = await apiRequest("/api/patients/me/prescriptions");
  if (rxRes.ok && Array.isArray(rxRes.data)) {
    rxData = rxRes.data;
  }

  // Fetch records
  let recData = [];
  const recRes = await apiRequest("/api/patients/me/records");
  if (recRes.ok && Array.isArray(recRes.data)) {
    recData = recRes.data;
  }

  // Update 4 Metrics with dynamic pluralization
  const upCount = upcoming.length;
  const compCount = completed.length;
  const rxCount = rxData.length;
  const recCount = recData.length;

  const upEl = document.getElementById("pMetricUpcoming");
  const upLbl = document.getElementById("pMetricUpcomingLabel");
  if (upEl) upEl.textContent = upCount;
  if (upLbl) upLbl.textContent = pluralize(upCount, "Upcoming visit", "Upcoming visits");

  const compEl = document.getElementById("pMetricCompleted");
  const compLbl = document.getElementById("pMetricCompletedLabel");
  if (compEl) compEl.textContent = compCount;
  if (compLbl) compLbl.textContent = pluralize(compCount, "Completed consultation", "Completed consultations");

  const rxEl = document.getElementById("pMetricPrescriptions");
  const rxLbl = document.getElementById("pMetricPrescriptionsLabel");
  if (rxEl) rxEl.textContent = rxCount;
  if (rxLbl) rxLbl.textContent = pluralize(rxCount, "Active prescription", "Active prescriptions");

  const recEl = document.getElementById("pMetricRecords");
  const recLbl = document.getElementById("pMetricRecordsLabel");
  if (recEl) recEl.textContent = recCount;
  if (recLbl) recLbl.textContent = pluralize(recCount, "Clinical record", "Clinical records");

  // Render Next Visit Hero Card
  renderNextVisitCard(upcoming[0]);

  // Render Split Section: Recent Care Activity & Available Doctors
  renderDashboardRecentCare(completed, rxData);
  renderDashboardDoctors();
}

function renderNextVisitCard(nextAppt) {
  const body = document.getElementById("nextVisitBody");
  const statusBadge = document.getElementById("nextVisitStatus");
  if (!body) return;

  if (!nextAppt) {
    if (statusBadge) statusBadge.style.display = "none";
    body.innerHTML = `
      <div class="next-consultation-empty">
        <div class="empty-icon-wrap">
          <i class="fa-regular fa-calendar-check"></i>
        </div>
        <div class="empty-text-wrap">
          <h4>No upcoming consultation</h4>
          <p>Book your next visit with a certified healthcare specialist.</p>
        </div>
        <button type="button" class="btn btn-primary" onclick="showPatientTab('book')">
          <i class="fa-solid fa-plus"></i> Book Consultation
        </button>
      </div>
    `;
    return;
  }

  if (statusBadge) {
    statusBadge.style.display = "inline-flex";
    statusBadge.className = `status-badge ${nextAppt.status.toLowerCase()}`;
    statusBadge.innerHTML = `<span class="status-dot-sm"></span> ${nextAppt.status}`;
  }

  body.innerHTML = `
    <div class="next-consultation-populated">
      <div class="nc-main-info">
        <div class="nc-avatar">${getDoctorInitial(nextAppt.doctor_name)}</div>
        <div class="nc-details">
          <div class="nc-doc-row">
            <strong>${escapeHtml(nextAppt.doctor_name)}</strong>
          </div>
          <div class="nc-specialty"><i class="fa-solid fa-stethoscope"></i> ${escapeHtml(nextAppt.doctor_specialization || "Specialist")}</div>
          <div class="nc-schedule-meta">
            <span><i class="fa-regular fa-calendar"></i> ${formatFullDate(nextAppt.appointment_date)}</span>
            <span><i class="fa-regular fa-clock"></i> ${escapeHtml(nextAppt.time_slot)}</span>
          </div>
          ${nextAppt.notes ? `<div class="nc-schedule-meta" style="margin-top:2px;"><span><i class="fa-regular fa-comment-dots"></i> ${escapeHtml(nextAppt.notes)}</span></div>` : ""}
        </div>
      </div>
      <div class="nc-actions">
        <button type="button" class="btn btn-outline-sm" onclick="openRescheduleModal(${nextAppt.id}, ${nextAppt.doctor_id})">
          <i class="fa-regular fa-calendar"></i> Reschedule
        </button>
        <button type="button" class="btn btn-outline-sm text-danger" onclick="openCancelModal(${nextAppt.id})">
          <i class="fa-solid fa-ban"></i> Cancel
        </button>
      </div>
    </div>
  `;
}

function renderDashboardRecentCare(completedAppts, rxList) {
  const container = document.getElementById("patientDashboardRecentCare");
  if (!container) return;

  const items = [];
  (completedAppts || []).forEach(a => {
    items.push({
      type: "consultation",
      date: a.appointment_date,
      title: a.doctor_name,
      subtitle: `${a.doctor_specialization || "Consultation"} (${a.time_slot})`,
      status: "Completed"
    });
  });

  (rxList || []).forEach(r => {
    items.push({
      type: "prescription",
      date: r.date_issued || r.created_at || todayStr(),
      title: r.medication_name,
      subtitle: (() => {
        const docLabel = (r.doctor_name && r.doctor_name.startsWith("Dr.")) ? r.doctor_name : `Dr. ${r.doctor_name || "Specialist"}`;
        return r.dosage ? `${escapeHtml(r.dosage)} &bull; Prescribed by ${escapeHtml(docLabel)}` : `Prescribed by ${escapeHtml(docLabel)}`;
      })(),
      status: "Verified"
    });
  });

  // Sort descending by date
  items.sort((a, b) => (b.date > a.date ? 1 : b.date < a.date ? -1 : 0));

  if (items.length === 0) {
    container.innerHTML = `
      <div class="recent-care-empty">
        <i class="fa-solid fa-notes-medical"></i>
        <p>No recent care history recorded yet.</p>
        <button type="button" class="btn-secondary-sm" onclick="showPatientTab('book')">
          <i class="fa-solid fa-plus"></i> Book Consultation
        </button>
      </div>
    `;
    return;
  }

  container.innerHTML = `
    <div class="recent-care-list">
      ${items.slice(0, 3).map(item => `
        <div class="recent-care-item">
          <div class="rci-main">
            <div class="rci-icon">
              <i class="fa-solid ${item.type === 'consultation' ? 'fa-user-doctor' : 'fa-prescription-bottle-medical'}"></i>
            </div>
            <div class="rci-text">
              <strong>${escapeHtml(item.title)}</strong>
              <span>${item.subtitle} &bull; ${escapeHtml(item.date)}</span>
            </div>
          </div>
          <span class="status-badge ${item.status === 'Completed' ? 'completed' : 'scheduled'}">${item.status}</span>
        </div>
      `).join("")}
    </div>
  `;
}

function renderDashboardDoctors() {
  const container = document.getElementById("patientDashboardDoctorList");
  if (!container) return;
  if (!globalDoctors || globalDoctors.length === 0) {
    container.innerHTML = `<div class="empty-state">Loading medical staff...</div>`;
    return;
  }
  container.innerHTML = `
    <div class="doctor-compact-list">
      ${globalDoctors.slice(0, 3).map(d => `
        <div class="doctor-compact-card">
          <div class="dcc-avatar">${getDoctorInitial(d.name)}</div>
          <div class="dcc-info">
            <div class="dcc-header">
              <strong>${escapeHtml(d.name)}</strong>
              <span class="dcc-status"><span class="status-dot-sm"></span> Available</span>
            </div>
            <div class="dcc-spec">${escapeHtml(d.specialization)} &bull; ${d.experience} yrs exp</div>
          </div>
          <div class="dcc-actions">
            <button type="button" class="btn-secondary-sm" onclick="viewDoctorProfileModal(${d.id})">View Profile</button>
            <button type="button" class="btn-primary-sm" onclick="selectDoctorForBooking(${d.id}); showPatientTab('book');">
              <i class="fa-solid fa-plus"></i> Book
            </button>
          </div>
        </div>
      `).join("")}
    </div>
  `;
}

function viewDoctorProfileModal(doctorId) {
  const doc = (globalDoctors || []).find(d => d.id === doctorId);
  if (!doc) return;

  const modalBody = document.getElementById("doctorProfileModalBody");
  if (modalBody) {
    modalBody.innerHTML = `
      <div class="doc-modal-head">
        <div class="doc-modal-avatar">${getDoctorInitial(doc.name)}</div>
        <div class="doc-modal-details">
          <h3>${escapeHtml(doc.name)}</h3>
          <span class="doc-modal-badge">${escapeHtml(doc.specialization)}</span>
        </div>
      </div>
      <div class="doc-modal-grid">
        <div class="doc-modal-item">
          <label>Qualifications</label>
          <span>${escapeHtml(doc.qualifications || "MD, MBBS")}</span>
        </div>
        <div class="doc-modal-item">
          <label>Experience</label>
          <span>${doc.experience} Years</span>
        </div>
        <div class="doc-modal-item">
          <label>Clinical Status</label>
          <span class="text-success"><span class="status-dot-sm"></span> Accepting Patients</span>
        </div>
        <div class="doc-modal-item">
          <label>Consultation Fee</label>
          <span>$${doc.consultation_fee || 50}</span>
        </div>
      </div>
      <div class="doc-modal-bio">
        <p><strong>Clinical Focus & Bio:</strong></p>
        <p>${escapeHtml(doc.bio || "Dedicated healthcare practitioner specializing in comprehensive diagnostic assessments and evidence-based clinical management.")}</p>
      </div>
    `;
  }

  const bookBtn = document.getElementById("btnBookFromDocModal");
  if (bookBtn) {
    bookBtn.onclick = () => {
      closeModal("doctorProfileModal");
      selectDoctorForBooking(doc.id);
      showPatientTab("book");
    };
  }

  openModal("doctorProfileModal");
}

// -----------------------------------------------------------------------------
// Interactive Guided Booking
// -----------------------------------------------------------------------------
function renderBookingDoctorSelection() {
  const grid = document.getElementById("bookingDoctorGrid");
  const search = (document.getElementById("bookDoctorSearch").value || "").toLowerCase();

  const filtered = globalDoctors.filter(d => 
    d.name.toLowerCase().includes(search) || d.specialization.toLowerCase().includes(search)
  );

  if (filtered.length === 0) {
    grid.innerHTML = `<div class="empty-state">No doctors matching criteria.</div>`;
    return;
  }

  const selectedId = document.getElementById("selectedDoctorId").value;
  grid.innerHTML = filtered.map(d => `
    <div class="doctor-select-card ${selectedId == d.id ? 'selected' : ''}" onclick="selectDoctorForBooking(${d.id})">
      <div class="doc-card-head">
        <div class="doc-avatar-lg">${d.name.charAt(4) || "D"}</div>
        <div>
          <strong>${escapeHtml(d.name)}</strong>
          <div class="doc-qual-badge">${escapeHtml(d.specialization)}</div>
          <p class="text-muted" style="font-size:0.75rem; margin-top:3px;">
            ${escapeHtml(d.qualifications || "MD, MBBS")} &bull; ${d.experience} yrs exp
          </p>
        </div>
      </div>
    </div>
  `).join("");
}

function filterBookingDoctors() {
  renderBookingDoctorSelection();
}

function selectDoctorForBooking(doctorId) {
  const doc = globalDoctors.find(d => d.id === doctorId);
  if (!doc) return;

  document.getElementById("selectedDoctorId").value = doc.id;
  document.getElementById("selectedDoctorName").textContent = doc.name;
  document.getElementById("selectedDoctorSpec").textContent = `${doc.specialization} • ${doc.qualifications || "MD, MBBS"}`;

  renderBookingDoctorSelection();
  handleBookingDateChange();
}

async function handleBookingDateChange() {
  const docId = document.getElementById("selectedDoctorId").value;
  const dateVal = document.getElementById("bookDate").value;
  const container = document.getElementById("bookingSlotPills");

  if (!docId) {
    container.innerHTML = `<span class="slot-hint">Select a doctor first.</span>`;
    return;
  }
  if (!dateVal) {
    container.innerHTML = `<span class="slot-hint">Choose a valid date.</span>`;
    return;
  }

  container.innerHTML = `<span class="slot-hint">Loading slot availability...</span>`;
  const res = await apiRequest(`/api/doctors/${docId}/slots?date=${dateVal}`);

  if (res.ok && res.data.slots) {
    const slots = res.data.slots;
    container.innerHTML = slots.map(s => `
      <button type="button" class="slot-pill ${s.available ? '' : 'booked'}" 
              onclick="selectBookingSlot('${s.slot}', this)" ${s.available ? '' : 'disabled'}>
        ${s.slot}
      </button>
    `).join("");
  } else {
    container.innerHTML = `<span class="slot-hint text-danger">Failed to load doctor slots.</span>`;
  }
}

function selectBookingSlot(slot, btn) {
  document.getElementById("selectedTimeSlot").value = slot;
  document.querySelectorAll("#bookingSlotPills .slot-pill").forEach(b => b.classList.remove("active"));
  btn.classList.add("active");
  document.getElementById("btnConfirmBooking").disabled = false;
}

async function handleBookAppointmentSubmit(e) {
  e.preventDefault();
  const doctorId = document.getElementById("selectedDoctorId").value;
  const apptDate = document.getElementById("bookDate").value;
  const timeSlot = document.getElementById("selectedTimeSlot").value;
  const notes = document.getElementById("bookNotes").value.trim();

  if (!doctorId || !apptDate || !timeSlot) {
    showToast("Please select doctor, date, and slot.", "error");
    return;
  }

  const res = await apiRequest("/api/appointments", {
    method: "POST",
    body: JSON.stringify({
      patient_id: currentUser ? currentUser.id : 0,
      doctor_id: parseInt(doctorId),
      appointment_date: apptDate,
      time_slot: timeSlot,
      notes: notes
    })
  });

  if (res.ok && res.data.success) {
    showToast(res.data.message || "Appointment booked successfully!", "success");
    document.getElementById("bookNotes").value = "";
    document.getElementById("selectedTimeSlot").value = "";
    document.getElementById("btnConfirmBooking").disabled = true;
    showPatientTab("appointments");
    loadNotifications();
  } else {
    showToast(res.data.error || "Booking failed", "error");
  }
}

// -----------------------------------------------------------------------------
// Patient Appointments View & Actions
// -----------------------------------------------------------------------------
let currentPatientApptFilter = "upcoming";

async function loadPatientAppointments() {
  if (!currentUser) return;
  const res = await apiRequest(`/api/appointments?patient_id=${currentUser.id}`);
  if (res.ok && Array.isArray(res.data)) {
    globalAppointments = res.data;
    renderPatientAppointmentsList();
  }
}

function filterPatientAppts(filter, btn) {
  currentPatientApptFilter = filter;
  document.querySelectorAll("#tabPatientAppointments .pill-btn").forEach(b => b.classList.remove("active"));
  btn.classList.add("active");
  renderPatientAppointmentsList();
}

function renderPatientAppointmentsList() {
  const container = document.getElementById("patientAppointmentsList");
  let appts = globalAppointments;
  const today = todayStr();

  if (currentPatientApptFilter === "upcoming") {
    appts = appts.filter(a => (a.status === "Scheduled" || a.status === "Rescheduled") && a.appointment_date >= today);
  } else if (currentPatientApptFilter === "previous") {
    appts = appts.filter(a => a.status === "Completed" || a.status === "Cancelled" || a.appointment_date < today);
  }

  if (appts.length === 0) {
    container.innerHTML = `<div class="empty-state">No appointments found under this filter.</div>`;
    return;
  }

  container.innerHTML = appts.map(a => `
    <div class="appointment-card">
      <div class="appt-main">
        <div class="appt-date-block">
          <div class="month">${formatMonth(a.appointment_date)}</div>
          <div class="day">${formatDay(a.appointment_date)}</div>
          <div class="slot">${a.time_slot}</div>
        </div>
        <div class="appt-info">
          <strong>${escapeHtml(a.doctor_name)}</strong>
          <p><i class="fa-solid fa-stethoscope"></i> ${escapeHtml(a.doctor_specialization)}</p>
          <p><i class="fa-regular fa-comment-dots"></i> ${escapeHtml(a.notes || "General Consultation")}</p>
          ${a.diagnosis ? `<p class="text-success"><i class="fa-solid fa-notes-medical"></i> <strong>Diagnosis:</strong> ${escapeHtml(a.diagnosis)}</p>` : ''}
          ${a.cancellation_reason ? `<p class="text-danger"><i class="fa-solid fa-ban"></i> Cancelled: ${escapeHtml(a.cancellation_reason)}</p>` : ''}
        </div>
      </div>
      <div class="appt-actions">
        <span class="status-badge ${a.status.toLowerCase()}">${a.status}</span>
        ${a.status === 'Completed' ? `
          <button class="btn btn-outline-sm" onclick="openClinicalSummaryModal(${a.id})">
            <i class="fa-solid fa-file-medical"></i> Clinical Summary
          </button>
        ` : ''}
        ${(a.status === 'Scheduled' || a.status === 'Rescheduled') ? `
          <button class="btn btn-outline-sm" onclick="openRescheduleModal(${a.id}, ${a.doctor_id})">
            <i class="fa-regular fa-calendar"></i> Reschedule
          </button>
          <button class="btn btn-outline-sm text-danger" onclick="openCancelModal(${a.id})">
            <i class="fa-solid fa-ban"></i> Cancel
          </button>
        ` : ''}
      </div>
    </div>
  `).join("");
}

// -----------------------------------------------------------------------------
// Reschedule & Cancel Modals
// -----------------------------------------------------------------------------
async function openRescheduleModal(apptId, doctorId) {
  document.getElementById("rescheduleApptId").value = apptId;
  document.getElementById("rescheduleDoctorId").value = doctorId;
  document.getElementById("rescheduleReason").value = "";
  document.getElementById("rescheduleSelectedSlot").value = "";
  document.getElementById("btnConfirmReschedule").disabled = true;

  const appt = globalAppointments.find(a => a.id === apptId);
  const detailsEl = document.getElementById("rescheduleCurrentDetails");
  if (appt) {
    detailsEl.innerHTML = `Current: <strong>${appt.doctor_name}</strong> on <strong>${appt.appointment_date}</strong> at <strong>${appt.time_slot}</strong>`;
    document.getElementById("rescheduleDate").value = appt.appointment_date;
  }
  openModal("rescheduleModal");
  handleRescheduleDateChange();
}

async function handleRescheduleDateChange() {
  const docId = document.getElementById("rescheduleDoctorId").value;
  const dateVal = document.getElementById("rescheduleDate").value;
  const container = document.getElementById("rescheduleSlotPills");

  if (!docId || !dateVal) return;
  container.innerHTML = `<span class="slot-hint">Loading open slots...</span>`;
  const res = await apiRequest(`/api/doctors/${docId}/slots?date=${dateVal}`);

  if (res.ok && res.data.slots) {
    container.innerHTML = res.data.slots.map(s => `
      <button type="button" class="slot-pill ${s.available ? '' : 'booked'}"
              onclick="selectRescheduleSlot('${s.slot}', this)" ${s.available ? '' : 'disabled'}>
        ${s.slot}
      </button>
    `).join("");
  } else {
    container.innerHTML = `<span class="slot-hint text-danger">Failed to load slots.</span>`;
  }
}

function selectRescheduleSlot(slot, btn) {
  document.getElementById("rescheduleSelectedSlot").value = slot;
  document.querySelectorAll("#rescheduleSlotPills .slot-pill").forEach(b => b.classList.remove("active"));
  btn.classList.add("active");
  document.getElementById("btnConfirmReschedule").disabled = false;
}

async function handleRescheduleSubmit(e) {
  e.preventDefault();
  const apptId = document.getElementById("rescheduleApptId").value;
  const newDate = document.getElementById("rescheduleDate").value;
  const newSlot = document.getElementById("rescheduleSelectedSlot").value;
  const reason = document.getElementById("rescheduleReason").value.trim() || "Rescheduled via Portal";

  const res = await apiRequest(`/api/appointments/${apptId}/reschedule`, {
    method: "POST",
    body: JSON.stringify({
      new_date: newDate,
      new_time_slot: newSlot,
      reason: reason
    })
  });

  if (res.ok && res.data.success) {
    showToast(res.data.message || "Appointment rescheduled successfully!", "success");
    closeModal("rescheduleModal");
    if (currentPortal === "patient") loadPatientAppointments();
    if (currentPortal === "doctor") loadDoctorAllAppointments();
    if (currentPortal === "admin") loadAdminAppointments();
  } else {
    showToast(res.data.error || "Rescheduling failed", "error");
  }
}

function openCancelModal(apptId) {
  document.getElementById("cancelApptId").value = apptId;
  document.getElementById("cancelReasonInput").value = "";
  openModal("cancelModal");
}

async function handleCancelSubmit(e) {
  e.preventDefault();
  const apptId = document.getElementById("cancelApptId").value;
  const reason = document.getElementById("cancelReasonInput").value.trim() || "Cancelled via Portal";

  const res = await apiRequest(`/api/appointments/${apptId}/cancel`, {
    method: "POST",
    body: JSON.stringify({ reason: reason })
  });

  if (res.ok && res.data.success) {
    showToast("Appointment cancelled successfully. Slot has been released.", "info");
    closeModal("cancelModal");
    if (currentPortal === "patient") loadPatientAppointments();
    if (currentPortal === "doctor") loadDoctorAllAppointments();
    if (currentPortal === "admin") loadAdminAppointments();
  } else {
    showToast(res.data.error || "Cancellation failed", "error");
  }
}

// -----------------------------------------------------------------------------
// Verified Clinical Summary Modal (Printable)
// -----------------------------------------------------------------------------
async function openClinicalSummaryModal(apptId) {
  const res = await apiRequest(`/api/appointments/${apptId}/summary`);
  if (!res.ok) {
    showToast(res.data.error || "Failed to load summary", "error");
    return;
  }

  const { appointment: a, facility: f, clinical_disclaimer: d } = res.data;
  const content = document.getElementById("clinicalSummaryContent");

  content.innerHTML = `
    <div class="clinical-doc-paper">
      <div class="doc-paper-header">
        <div>
          <div class="doc-hospital-name">${escapeHtml(f.name)}</div>
          <p>${escapeHtml(f.tagline)}</p>
          <p style="font-size:0.75rem;">${escapeHtml(f.address)} &bull; Ph: ${escapeHtml(f.emergency_phone)}</p>
        </div>
        <div style="text-align:right;">
          <strong>CONSULTATION #${a.id}</strong>
          <p style="font-size:0.8rem;">Date: ${a.appointment_date}</p>
          <span class="status-badge completed">Finalized & Completed</span>
        </div>
      </div>

      <div class="two-col-grid mb-3">
        <div>
          <div class="doc-section-title">Patient Information</div>
          <p><strong>Name:</strong> ${escapeHtml(a.patient_name)}</p>
          <p><strong>Contact:</strong> ${escapeHtml(a.patient_phone)} | ${escapeHtml(a.patient_email)}</p>
          <p><strong>Age / Gender:</strong> ${a.patient_age} yrs &bull; ${a.patient_gender}</p>
        </div>
        <div>
          <div class="doc-section-title">Attending Clinician</div>
          <p><strong>Doctor:</strong> ${escapeHtml(a.doctor_name)}</p>
          <p><strong>Specialty:</strong> ${escapeHtml(a.doctor_specialization)}</p>
          <p><strong>Qualifications:</strong> ${escapeHtml(a.doctor_qualifications || "MD, MBBS")}</p>
        </div>
      </div>

      <div class="doc-section-title">Clinical Findings & Diagnosis</div>
      <p style="font-size:1rem; font-weight:600; color:var(--text-primary); margin-bottom:1rem;">
        ${escapeHtml(a.diagnosis || "No diagnosis specified.")}
      </p>

      <div class="doc-section-title">Prescription & Medication Orders</div>
      <div style="background:var(--background); border:1px solid var(--border); padding:1rem; border-radius:6px; font-family:monospace; margin-bottom:1rem;">
        ${escapeHtml(a.prescription || "None recorded.")}
      </div>

      <div class="doc-section-title">Clinical Recommendations & Lifestyle Advice</div>
      <p>${escapeHtml(a.recommendations || "Routine follow up as needed.")}</p>

      <div class="doc-disclaimer-box">
        <strong>CLINICAL RECORD DISCLAIMER:</strong> ${escapeHtml(d)}
      </div>
    </div>
  `;
  openModal("clinicalSummaryModal");
}

function printClinicalDocument() {
  window.print();
}

// -----------------------------------------------------------------------------
// Prescriptions & Medical History
// -----------------------------------------------------------------------------
async function loadPatientPrescriptions() {
  if (!currentUser) return;
  const res = await apiRequest("/api/patients/me/prescriptions");
  const container = document.getElementById("patientPrescriptionsList");
  if (res.ok && Array.isArray(res.data)) {
    if (res.data.length === 0) {
      container.innerHTML = `<div class="empty-state">No verified prescriptions found.</div>`;
      return;
    }
    container.innerHTML = res.data.map(p => `
      <div class="prescription-card">
        <div class="rx-header">
          <div>
            <strong>${escapeHtml(p.doctor_name)}</strong>
            <span style="font-size:0.75rem; color:var(--text-secondary); display:block;">${escapeHtml(p.doctor_specialization)}</span>
          </div>
          <span class="status-badge completed">${p.appointment_date}</span>
        </div>
        <div class="rx-field">
          <label>Diagnosis</label>
          <span>${escapeHtml(p.diagnosis)}</span>
        </div>
        <div class="rx-field">
          <label>Prescribed Medication</label>
          <span style="font-family:monospace; background:var(--accent-soft); padding:2px 6px; border-radius:4px;">${escapeHtml(p.prescription)}</span>
        </div>
        ${p.recommendations ? `
          <div class="rx-field">
            <label>Advice</label>
            <span>${escapeHtml(p.recommendations)}</span>
          </div>
        ` : ''}
        <button class="btn btn-outline-sm mt-2" onclick="openClinicalSummaryModal(${p.id})">
          <i class="fa-solid fa-file-medical"></i> View Full Clinical Summary
        </button>
      </div>
    `).join("");
  }
}

async function loadPatientHistory() {
  if (!currentUser) return;
  const res = await apiRequest(`/api/history?patient_id=${currentUser.id}`);
  const container = document.getElementById("patientHistoryTimeline");
  if (res.ok && Array.isArray(res.data)) {
    if (res.data.length === 0) {
      container.innerHTML = `<div class="empty-state">No medical history logs found.</div>`;
      return;
    }
    container.innerHTML = res.data.map(h => `
      <div class="timeline-item">
        <div class="timeline-dot ${h.new_status ? h.new_status.toLowerCase() : ''}"></div>
        <div class="timeline-card">
          <div class="flex-between">
            <strong>Appointment #${h.appointment_id} &bull; ${escapeHtml(h.new_status)}</strong>
            <span style="font-size:0.75rem; color:var(--text-secondary);">${formatTimestamp(h.timestamp)}</span>
          </div>
          <p style="margin-top:4px;">Doctor: <strong>${escapeHtml(h.doctor_name)}</strong> &bull; Date: ${h.appointment_date} at ${h.time_slot}</p>
          <p style="font-size:0.85rem; color:var(--text-secondary); margin-top:2px;">
            Actor: ${escapeHtml(h.changed_by)} (${escapeHtml(h.role || 'System')}) &bull; Reason: ${escapeHtml(h.reason || 'Status updated')}
          </p>
        </div>
      </div>
    `).join("");
  }
}

// -----------------------------------------------------------------------------
// Patient Profile Management
// -----------------------------------------------------------------------------
async function loadPatientProfile() {
  const res = await apiRequest("/api/patients/me");
  if (res.ok && res.data) {
    const p = res.data;
    document.getElementById("profName").value = p.name;
    document.getElementById("profEmail").value = p.email;
    document.getElementById("profPhone").value = p.phone;
    document.getElementById("profAge").value = p.age;
    document.getElementById("profGender").value = p.gender;
    document.getElementById("profPassword").value = "";
  }
}

async function handlePatientProfileUpdate(e) {
  e.preventDefault();
  const name = document.getElementById("profName").value.trim();
  const phone = document.getElementById("profPhone").value.trim();
  const age = document.getElementById("profAge").value.trim();
  const gender = document.getElementById("profGender").value;
  const pass = document.getElementById("profPassword").value.trim();

  const body = { name, phone, age, gender };
  if (pass) body.password = pass;

  const res = await apiRequest("/api/patients/me", {
    method: "PUT",
    body: JSON.stringify(body)
  });

  if (res.ok && res.data.success) {
    showToast("Profile updated successfully!", "success");
    currentUser.name = name;
    updateAuthUI();
  } else {
    showToast(res.data.error || "Update failed", "error");
  }
}

// -----------------------------------------------------------------------------
// Patient Registration
// -----------------------------------------------------------------------------
async function handleRegisterPatient(e) {
  e.preventDefault();
  const name = document.getElementById("regName").value.trim();
  const email = document.getElementById("regEmail").value.trim();
  const phone = document.getElementById("regPhone").value.trim();
  const age = document.getElementById("regAge").value.trim();
  const gender = document.getElementById("regGender").value;
  const password = document.getElementById("regPassword").value.trim() || "password123";

  const res = await apiRequest("/api/patients", {
    method: "POST",
    body: JSON.stringify({ name, email, phone, age, gender, password })
  });

  if (res.ok && res.data.success) {
    showToast(`Registered successfully! Your Patient ID is #${res.data.patient_id}`, "success");
    closeModal("registerPatientModal");
    // Pre-fill login
    document.getElementById("patientLoginIdent").value = email;
    document.getElementById("patientLoginPassword").value = password;
  } else {
    showToast(res.data.error || "Registration failed", "error");
  }
}

// -----------------------------------------------------------------------------
// Find Doctors Directory
// -----------------------------------------------------------------------------
function renderDoctorDirectory() {
  const container = document.getElementById("doctorsDirectoryList");
  const query = (document.getElementById("doctorDirectorySearch").value || "").toLowerCase();

  const filtered = globalDoctors.filter(d => 
    d.name.toLowerCase().includes(query) || d.specialization.toLowerCase().includes(query)
  );

  if (filtered.length === 0) {
    container.innerHTML = `<div class="empty-state">No doctors found matching '${escapeHtml(query)}'.</div>`;
    return;
  }

  container.innerHTML = filtered.map(d => `
    <div class="doctor-card-item">
      <div>
        <div class="doc-card-head">
          <div class="doc-avatar-lg">${d.name.charAt(4) || "D"}</div>
          <div>
            <strong>${escapeHtml(d.name)}</strong>
            <div class="doc-qual-badge">${escapeHtml(d.specialization)} &bull; ${d.experience} Yrs Exp</div>
            <div style="font-size:0.75rem; color:var(--text-secondary); margin-top:2px;">
              ${escapeHtml(d.qualifications || "MD, MBBS")}
            </div>
          </div>
        </div>
        <p class="doc-bio-text">${escapeHtml(d.bio || "Dedicated healthcare clinician focused on clinical excellence and patient-centered care.")}</p>
        <p style="font-size:0.8rem; color:var(--text-secondary);">
          <i class="fa-solid fa-phone"></i> ${escapeHtml(d.contact)}
        </p>
      </div>
      <div class="mt-3">
        <button class="btn btn-primary btn-block" onclick="startBookingWithDoctor(${d.id})">
          <i class="fa-solid fa-calendar-plus"></i> Book Consultation
        </button>
      </div>
    </div>
  `).join("");
}

function handleDoctorDirectorySearch() {
  renderDoctorDirectory();
}

function startBookingWithDoctor(docId) {
  showPatientTab("book");
  selectDoctorForBooking(docId);
}

// -----------------------------------------------------------------------------
// DOCTOR PORTAL LOGIC
// -----------------------------------------------------------------------------
async function loadDoctorDashboard() {
  if (!currentUser) return;
  const hr = new Date().getHours();
  const greeting = hr < 12 ? "Good morning" : hr < 18 ? "Good afternoon" : "Good evening";
  const docName = currentUser.name.startsWith("Dr.") ? currentUser.name : `Dr. ${currentUser.name}`;
  
  const res = await apiRequest(`/api/appointments?doctor_id=${currentUser.id}`);
  if (res.ok && Array.isArray(res.data)) {
    const appts = res.data;
    const today = todayStr();
    const todayAll = appts.filter(a => a.appointment_date === today);
    const waitingToday = todayAll.filter(a => a.status === "Scheduled" || a.status === "Rescheduled");
    const completedToday = todayAll.filter(a => a.status === "Completed");
    const remainingToday = waitingToday.length;

    const allCompleted = appts.filter(a => a.status === "Completed");

    // Physician Identity Header (Editorial, NOT generic Good morning)
    const pad2 = n => String(n).padStart(2, "0");
    document.getElementById("doctorGreeting").textContent = docName;
    const subTitleEl = document.getElementById("doctorSpecialtySubtitle");
    if (subTitleEl) {
      subTitleEl.textContent = `${todayAll.length} ${pluralize(todayAll.length, "consultation", "consultations")} today · ${completedToday.length} completed · ${remainingToday} remaining`;
    }

    const avatarEl = document.getElementById("doctorHeroAvatar");
    if (avatarEl) {
      const cleanName = currentUser.name.replace(/^Dr\.\s*/i, "").trim();
      const initials = cleanName.split(/\s+/).slice(0, 2).map(w => w.charAt(0).toUpperCase()).join("") || "DR";
      avatarEl.textContent = initials;
    }
    const specEl = document.getElementById("doctorHeroSpecialty");
    if (specEl) {
      specEl.textContent = `${currentUser.specialization || "Clinical Practice"} · Clinical Workspace`;
    }
    const dateEl = document.getElementById("doctorHeroDate");
    if (dateEl) {
      dateEl.textContent = formatFullDate(today);
    }
    const availEl = document.getElementById("doctorHeroAvailability");
    if (availEl) {
      const isAvail = currentUser.is_active !== 0;
      availEl.className = `doctor-availability-pill ${isAvail ? "" : "is-offline"}`;
      availEl.innerHTML = `<span class="status-dot-sm"></span> ${isAvail ? "AVAILABLE" : "UNAVAILABLE"}`;
    }

    // Workload Summary (1 Primary + 3 Supporting Metrics)
    const tEl = document.getElementById("dMetricToday");
    const tLbl = document.getElementById("dMetricTodayLabel");
    if (tEl) tEl.textContent = pad2(todayAll.length);
    if (tLbl) tLbl.textContent = pluralize(todayAll.length, "consultation", "consultations");

    const wEl = document.getElementById("dMetricWaiting");
    const wLbl = document.getElementById("dMetricWaitingLabel");
    if (wEl) wEl.textContent = pad2(waitingToday.length);
    if (wLbl) wLbl.textContent = "Waiting";

    const cEl = document.getElementById("dMetricCompleted");
    const cLbl = document.getElementById("dMetricCompletedLabel");
    if (cEl) cEl.textContent = pad2(completedToday.length);
    if (cLbl) cLbl.textContent = "Completed";

    const rEl = document.getElementById("dMetricRemaining");
    const rLbl = document.getElementById("dMetricRemainingLabel");
    if (rEl) rEl.textContent = pad2(remainingToday);
    if (rLbl) rLbl.textContent = "Remaining";

    const badgeEl = document.getElementById("dQueueCountBadge");
    if (badgeEl) badgeEl.textContent = `${waitingToday.length} Waiting`;

    // Render Next Patient Hero Card
    renderDoctorNextPatient(waitingToday[0]);

    // Render Today's Queue List & Schedule Timeline on Dashboard
    renderDoctorDashboardQueue(todayAll);
    renderDoctorDashboardTimeline(todayAll);

    // Render Bottom Split Section
    renderDoctorRecentCompleted(allCompleted);
    renderDoctorScheduleOverview();
  }
}

function renderDoctorNextPatient(nextAppt) {
  const body = document.getElementById("nextPatientBody");
  const badge = document.getElementById("nextPatientBadge");
  if (!body) return;

  if (!nextAppt) {
    if (badge) badge.style.display = "none";
    body.innerHTML = `
      <div class="next-consultation-empty">
        <div class="empty-icon-wrap" style="background:var(--accent-soft); color:var(--primary);">
          <i class="fa-solid fa-clipboard-check"></i>
        </div>
        <div class="empty-text-wrap">
          <h4>No patients currently waiting in queue</h4>
          <p>All scheduled consultations for today are currently completed or your queue is clear.</p>
        </div>
        <button type="button" class="btn btn-secondary-sm" onclick="showDoctorTab('appointments')">
          View All Consultations
        </button>
      </div>
    `;
    return;
  }

  if (badge) {
    badge.style.display = "inline-flex";
    badge.innerHTML = `<span class="status-dot-sm"></span> Waiting`;
  }

  body.innerHTML = `
    <div class="next-patient-populated">
      <div class="nc-main-info">
        <div class="np-avatar">${(nextAppt.patient_name || "P").charAt(0).toUpperCase()}</div>
        <div class="nc-details">
          <div class="dqi-patient-row">
            <span class="dqi-patient-name">${escapeHtml(nextAppt.patient_name)}</span>
            <span class="dqi-demographics">${nextAppt.patient_age ? nextAppt.patient_age + " yrs" : ""} ${nextAppt.patient_gender ? "&bull; " + nextAppt.patient_gender : ""}</span>
            <span class="status-badge waiting"><span class="status-dot-sm"></span> Waiting</span>
          </div>
          <div class="nc-schedule-meta">
            <span><i class="fa-regular fa-clock"></i> <strong>${escapeHtml(nextAppt.time_slot)}</strong> Today</span>
            ${nextAppt.patient_phone ? `<span><i class="fa-solid fa-phone"></i> ${escapeHtml(nextAppt.patient_phone)}</span>` : ""}
          </div>
          <div class="dqi-symptoms">
            <i class="fa-solid fa-notes-medical"></i> <span><strong>Reason:</strong> ${escapeHtml(nextAppt.notes || "General consultation")}</span>
          </div>
        </div>
      </div>
      <div class="nc-actions">
        <button type="button" class="btn btn-primary" onclick="openConsultationModal(${nextAppt.id})">
          <i class="fa-solid fa-stethoscope"></i> Start Consultation
        </button>
      </div>
    </div>
  `;
}

function renderDoctorDashboardQueue(todayAppts) {
  const container = document.getElementById("doctorDashboardQueueList");
  if (!container) return;

  if (!todayAppts || todayAppts.length === 0) {
    container.innerHTML = `
      <div class="empty-state-clinical">
        <div class="esc-icon"><i class="fa-solid fa-calendar-check"></i></div>
        <h4>No appointments today</h4>
        <p>Your clinical queue is clear. Enjoy the extra breathing room.</p>
      </div>
    `;
    return;
  }

  container.innerHTML = todayAppts.map((a, idx) => {
    const isWaiting = (a.status === "Scheduled" || a.status === "Rescheduled");
    const initials = (a.patient_name || "P").trim().split(/\s+/).slice(0, 2).map(w => w.charAt(0).toUpperCase()).join("") || "P";
    return `
      <div class="doctor-queue-item ${isWaiting && idx === 0 ? 'next-up' : ''}">
        <div class="dqi-main">
          <div class="dqi-time-block">
            <div class="dqi-slot">${escapeHtml(a.time_slot)}</div>
            <div class="dqi-date">Today</div>
          </div>
          <div class="dqi-initials-avatar shade-${idx % 4}">${escapeHtml(initials)}</div>
          <div class="dqi-info">
            <div class="dqi-patient-row">
              <span class="dqi-patient-name">${escapeHtml(a.patient_name)}</span>
              <span class="dqi-demographics">${a.patient_age ? a.patient_age + " yrs" : ""} ${a.patient_gender ? "&bull; " + a.patient_gender : ""}</span>
              <span class="status-badge ${a.status.toLowerCase()}">${a.status}</span>
            </div>
            <div class="dqi-symptoms">
              <span>${escapeHtml(a.notes || "General consultation")}</span>
            </div>
          </div>
        </div>
        <div class="dqi-actions">
          ${isWaiting ? `
            <button type="button" class="btn btn-primary btn-sm" onclick="openConsultationModal(${a.id})">
              Open &rarr;
            </button>
          ` : ''}
          ${a.status === 'Completed' ? `
            <button type="button" class="btn-secondary-sm" onclick="openClinicalSummaryModal(${a.id})">
              Record &rarr;
            </button>
          ` : ''}
        </div>
      </div>
    `;
  }).join("");
}

function renderDoctorDashboardTimeline(todayAppts) {
  const container = document.getElementById("doctorDashboardTimeline");
  if (!container) return;

  if (!todayAppts || todayAppts.length === 0) {
    container.innerHTML = `
      <div class="empty-state-clinical compact">
        <div class="esc-icon"><i class="fa-regular fa-clock"></i></div>
        <h4>Open schedule today</h4>
        <p>No time slots are booked on your clinical calendar today.</p>
      </div>
    `;
    return;
  }

  let highlightedNext = false;
  container.innerHTML = `
    <div class="clinical-timeline">
      ${todayAppts.map(a => {
        const isWaiting = (a.status === "Scheduled" || a.status === "Rescheduled");
        const isNext = isWaiting && !highlightedNext;
        if (isNext) highlightedNext = true;
        const isDone = a.status === "Completed";
        const isCancelled = a.status === "Cancelled";
        return `
          <div class="ct-item ${isNext ? 'is-active' : ''} ${isDone ? 'is-completed' : ''} ${isCancelled ? 'is-cancelled' : ''}" onclick="${isWaiting ? `openConsultationModal(${a.id})` : (isDone ? `openClinicalSummaryModal(${a.id})` : '')}">
            <div class="ct-time">${escapeHtml(a.time_slot)}</div>
            <div class="ct-track" aria-hidden="true">
              <span class="ct-dot"></span>
            </div>
            <div class="ct-content">
              <div class="ct-title-row">
                <strong>${escapeHtml(a.patient_name)}</strong>
                <span class="status-badge ${a.status.toLowerCase()}">${a.status}</span>
              </div>
              <p class="ct-reason">${escapeHtml(a.notes || "General Consultation")}</p>
            </div>
          </div>
        `;
      }).join("")}
    </div>
  `;
}

function renderDoctorRecentCompleted(completedList) {
  const container = document.getElementById("doctorDashboardRecentCompleted");
  if (!container) return;

  if (!completedList || completedList.length === 0) {
    container.innerHTML = `
      <div class="recent-care-empty">
        <i class="fa-solid fa-clipboard-check"></i>
        <p>No completed consultations on record yet.</p>
      </div>
    `;
    return;
  }

  container.innerHTML = `
    <div class="recent-care-list">
      ${completedList.slice(0, 3).map(a => `
        <div class="recent-care-item">
          <div class="rci-main">
            <div class="rci-icon">
              <i class="fa-solid fa-notes-medical"></i>
            </div>
            <div class="rci-text">
              <strong>${escapeHtml(a.patient_name)}</strong>
              <span>Diagnosis: ${escapeHtml(a.diagnosis || "Consultation finalized")} &bull; ${escapeHtml(a.appointment_date)}</span>
            </div>
          </div>
          <button type="button" class="btn-secondary-sm" onclick="openClinicalSummaryModal(${a.id})">
            Summary
          </button>
        </div>
      `).join("")}
    </div>
  `;
}

function renderDoctorScheduleOverview() {
  const container = document.getElementById("doctorDashboardScheduleOverview");
  if (!container || !currentUser) return;

  container.innerHTML = `
    <div class="schedule-overview-grid">
      <div class="so-item">
        <label>Operating Hours</label>
        <strong>${escapeHtml(currentUser.working_hours_start || '09:00 AM')} &ndash; ${escapeHtml(currentUser.working_hours_end || '05:00 PM')}</strong>
      </div>
      <div class="so-item">
        <label>Consultation Duration</label>
        <strong>${currentUser.slot_duration_mins || 30} Minutes</strong>
      </div>
      <div class="so-item">
        <label>Clinical Status</label>
        <strong class="text-success"><span class="status-dot-sm"></span> ${currentUser.is_active ? 'Accepting Patients' : 'Unavailable'}</strong>
      </div>
      <div class="so-item">
        <label>Specialization</label>
        <strong>${escapeHtml(currentUser.specialization || "General Medicine")}</strong>
      </div>
    </div>
  `;
}

async function loadDoctorQueue() {
  if (!currentUser) return;
  const res = await apiRequest(`/api/appointments?doctor_id=${currentUser.id}`);
  const container = document.getElementById("doctorQueueList");
  if (res.ok && Array.isArray(res.data)) {
    const today = todayStr();
    const queue = res.data.filter(a => a.appointment_date === today);
    if (queue.length === 0) {
      container.innerHTML = `<div class="empty-state">No scheduled consultations for today. Your queue is clear.</div>`;
      return;
    }
    container.innerHTML = queue.map(a => {
      const isWaiting = (a.status === "Scheduled" || a.status === "Rescheduled");
      return `
        <div class="doctor-queue-item">
          <div class="dqi-main">
            <div class="dqi-time-block">
              <div class="dqi-slot">${escapeHtml(a.time_slot)}</div>
              <div class="dqi-date">Today</div>
            </div>
            <div class="dqi-info">
              <div class="dqi-patient-row">
                <span class="dqi-patient-name">${escapeHtml(a.patient_name)}</span>
                <span class="dqi-demographics">${a.patient_age ? a.patient_age + " yrs" : ""} ${a.patient_gender ? "&bull; " + a.patient_gender : ""}</span>
                <span class="status-badge ${a.status.toLowerCase()}">${a.status}</span>
              </div>
              <p style="font-size:0.8rem; color:var(--text-secondary); margin-top:2px;">
                <i class="fa-solid fa-phone"></i> ${escapeHtml(a.patient_phone || "Not specified")} &bull; ${escapeHtml(a.patient_email || "")}
              </p>
              <div class="dqi-symptoms">
                <i class="fa-solid fa-notes-medical"></i> <span><strong>Reason:</strong> ${escapeHtml(a.notes || "None specified")}</span>
              </div>
            </div>
          </div>
          <div class="dqi-actions">
            ${isWaiting ? `
              <button type="button" class="btn btn-primary" onclick="openConsultationModal(${a.id})">
                <i class="fa-solid fa-stethoscope"></i> Start Consultation
              </button>
            ` : ''}
            ${a.status === 'Completed' ? `
              <button type="button" class="btn-secondary-sm" onclick="openClinicalSummaryModal(${a.id})">
                <i class="fa-solid fa-file-medical"></i> View Summary
              </button>
            ` : ''}
          </div>
        </div>
      `;
    }).join("");
  }
}

let currentDoctorApptsFilter = "all";
let globalDoctorAppts = [];

function filterDoctorAppts(filter, btn) {
  currentDoctorApptsFilter = filter;
  if (btn && btn.parentElement) {
    btn.parentElement.querySelectorAll(".pill-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
  }
  renderDoctorAllAppointmentsList();
}

async function loadDoctorAllAppointments() {
  if (!currentUser) return;
  const res = await apiRequest(`/api/appointments?doctor_id=${currentUser.id}`);
  if (res.ok && Array.isArray(res.data)) {
    globalDoctorAppts = res.data;
    renderDoctorAllAppointmentsList();
  }
}

function renderDoctorAllAppointmentsList() {
  const container = document.getElementById("doctorAllAppointmentsList");
  if (!container) return;
  const today = todayStr();
  let list = globalDoctorAppts || [];

  if (currentDoctorApptsFilter === "upcoming") {
    list = list.filter(a => a.appointment_date >= today && (a.status === "Scheduled" || a.status === "Rescheduled"));
  } else if (currentDoctorApptsFilter === "previous") {
    list = list.filter(a => a.appointment_date < today || a.status === "Completed" || a.status === "Cancelled");
  }

  if (list.length === 0) {
    container.innerHTML = `<div class="empty-state">No consultations found matching "${currentDoctorApptsFilter}".</div>`;
    return;
  }

  container.innerHTML = list.map(a => `
    <div class="doctor-queue-item">
      <div class="dqi-main">
        <div class="dqi-time-block">
          <div class="dqi-slot">${escapeHtml(a.time_slot)}</div>
          <div class="dqi-date">${formatMonth(a.appointment_date)} ${formatDay(a.appointment_date)}</div>
        </div>
        <div class="dqi-info">
          <div class="dqi-patient-row">
            <span class="dqi-patient-name">${escapeHtml(a.patient_name)}</span>
            <span class="dqi-demographics">${a.patient_age ? a.patient_age + " yrs" : ""} ${a.patient_gender ? "&bull; " + a.patient_gender : ""}</span>
            <span class="status-badge ${a.status.toLowerCase()}">${a.status}</span>
          </div>
          <div class="dqi-symptoms">
            <i class="fa-regular fa-comment-dots"></i> <span><strong>Reason:</strong> ${escapeHtml(a.notes || "General Consultation")}</span>
          </div>
          ${a.diagnosis ? `<p style="font-size:0.82rem; color:var(--success); margin-top:2px;"><strong>Diagnosis:</strong> ${escapeHtml(a.diagnosis)}</p>` : ''}
        </div>
      </div>
      <div class="dqi-actions">
        ${(a.status === 'Scheduled' || a.status === 'Rescheduled') ? `
          <button type="button" class="btn btn-primary btn-sm" onclick="openConsultationModal(${a.id})">
            <i class="fa-solid fa-stethoscope"></i> Start Consultation
          </button>
          <button type="button" class="btn-secondary-sm text-danger" onclick="openCancelModal(${a.id})">
            <i class="fa-solid fa-ban"></i> Cancel
          </button>
        ` : ''}
        ${a.status === 'Completed' ? `
          <button type="button" class="btn-secondary-sm" onclick="openClinicalSummaryModal(${a.id})">
            <i class="fa-solid fa-file-medical"></i> View Summary
          </button>
        ` : ''}
      </div>
    </div>
  `).join("");
}

async function loadDoctorCompleted() {
  if (!currentUser) return;
  const res = await apiRequest(`/api/appointments?doctor_id=${currentUser.id}&status=Completed`);
  const container = document.getElementById("doctorCompletedList");
  if (res.ok && Array.isArray(res.data)) {
    if (res.data.length === 0) {
      container.innerHTML = `<div class="empty-state">No completed consultations on record.</div>`;
      return;
    }
    container.innerHTML = res.data.map(a => `
      <div class="doctor-queue-item">
        <div class="dqi-main">
          <div class="dqi-time-block">
            <div class="dqi-slot">${escapeHtml(a.time_slot)}</div>
            <div class="dqi-date">${formatMonth(a.appointment_date)} ${formatDay(a.appointment_date)}</div>
          </div>
          <div class="dqi-info">
            <div class="dqi-patient-row">
              <span class="dqi-patient-name">${escapeHtml(a.patient_name)}</span>
              <span class="status-badge completed">Completed</span>
            </div>
            <p style="font-size:0.85rem; color:var(--success); margin-top:3px;">
              <i class="fa-solid fa-notes-medical"></i> <strong>Diagnosis:</strong> ${escapeHtml(a.diagnosis || "Finalized")}
            </p>
            ${a.prescription ? `<p style="font-family:monospace; font-size:0.8rem; color:var(--text-secondary); margin-top:2px;"><i class="fa-solid fa-prescription"></i> Rx: ${escapeHtml(a.prescription)}</p>` : ''}
          </div>
        </div>
        <div class="dqi-actions">
          <button type="button" class="btn-secondary-sm" onclick="openClinicalSummaryModal(${a.id})">
            <i class="fa-solid fa-file-medical"></i> View Summary
          </button>
        </div>
      </div>
    `).join("");
  }
}

// -----------------------------------------------------------------------------
// Doctor Consultation Modal Logic
// -----------------------------------------------------------------------------
async function openConsultationModal(apptId) {
  document.getElementById("consultApptId").value = apptId;
  const diagInput = document.getElementById("consultDiagnosis");
  const presInput = document.getElementById("consultPrescription");
  const recInput = document.getElementById("consultRecommendations");
  const bannerContainer = document.getElementById("consultationStatusBanner");
  const submitBtn = document.getElementById("btnSubmitConsultation");
  const printBtn = document.getElementById("btnConsultPrint");

  diagInput.value = "";
  presInput.value = "";
  recInput.value = "";
  diagInput.readOnly = false;
  presInput.readOnly = false;
  recInput.readOnly = false;
  if (bannerContainer) bannerContainer.innerHTML = "";

  if (submitBtn) {
    submitBtn.style.display = "inline-flex";
    submitBtn.disabled = false;
    submitBtn.innerHTML = `<i class="fa-solid fa-check"></i> Complete Consultation`;
  }
  if (printBtn) {
    printBtn.style.display = "none";
  }

  const res = await apiRequest(`/api/appointments?doctor_id=${currentUser.id}`);
  if (res.ok && Array.isArray(res.data)) {
    const a = res.data.find(item => item.id === apptId);
    if (a) {
      document.getElementById("consultPatientSummary").innerHTML = `
        <div class="consultation-summary-grid">
          <div class="cs-block">
            <label>PATIENT DETAILS</label>
            <strong>${escapeHtml(a.patient_name)}</strong>
            <p>${a.patient_age ? a.patient_age + " yrs" : ""} ${a.patient_gender ? "&bull; " + a.patient_gender : ""} ${a.patient_phone ? "&bull; " + escapeHtml(a.patient_phone) : ""}</p>
          </div>
          <div class="cs-block">
            <label>APPOINTMENT SCHEDULE</label>
            <strong>${formatFullDate(a.appointment_date)}</strong>
            <p><i class="fa-regular fa-clock"></i> ${escapeHtml(a.time_slot)} &bull; Status: <span class="status-badge ${a.status.toLowerCase()}">${a.status}</span></p>
          </div>
          <div class="cs-block" style="grid-column: span 2;">
            <label>CHIEF COMPLAINT / REPORTED SYMPTOMS</label>
            <p style="font-size:0.92rem; color:var(--text-primary); font-weight:500;">
              ${escapeHtml(a.notes || "Routine clinical checkup and consultation")}
            </p>
          </div>
        </div>
      `;

      if (a.status === "Completed") {
        diagInput.value = a.diagnosis || "Clinical consultation finalized.";
        presInput.value = a.prescription || "Standard medical care instructions.";
        recInput.value = a.recommendations || "Continue prescribed regimen.";

        diagInput.readOnly = true;
        presInput.readOnly = true;
        recInput.readOnly = true;

        if (bannerContainer) {
          bannerContainer.innerHTML = `
            <div class="consultation-completed-banner">
              <div class="cc-icon"><i class="fa-solid fa-lock"></i></div>
              <div>
                <strong>CLINICAL CONSULTATION FINALIZED &amp; RECORDED</strong>
                <p>Completed on ${formatFullDate(a.appointment_date)}. Clinical records are permanent, immutable, and cannot be modified.</p>
              </div>
            </div>
          `;
        }

        if (submitBtn) submitBtn.style.display = "none";
        if (printBtn) {
          printBtn.style.display = "inline-flex";
          printBtn.onclick = () => openClinicalSummaryModal(apptId);
        }
      }
    }
  }
  openModal("consultationModal");
}

async function handleCompleteConsultation(e) {
  e.preventDefault();
  const apptId = document.getElementById("consultApptId").value;
  const diagnosis = document.getElementById("consultDiagnosis").value.trim();
  const prescription = document.getElementById("consultPrescription").value.trim();
  const recommendations = document.getElementById("consultRecommendations").value.trim();

  if (!diagnosis) {
    showToast("Clinical diagnosis is required to complete the appointment.", "error");
    return;
  }

  const submitBtn = document.getElementById("btnSubmitConsultation");
  if (submitBtn) {
    submitBtn.disabled = true;
    submitBtn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Finalizing Record...`;
  }

  const res = await apiRequest(`/api/appointments/${apptId}/complete`, {
    method: "POST",
    body: JSON.stringify({ diagnosis, prescription, recommendations })
  });

  if (submitBtn) {
    submitBtn.disabled = false;
    submitBtn.innerHTML = `<i class="fa-solid fa-check"></i> Complete Consultation`;
  }

  if (res.ok && res.data.success) {
    showToast("Consultation completed and clinical notes recorded!", "success");
    closeModal("consultationModal");
    loadDoctorDashboard();
    loadDoctorQueue();
    loadDoctorAllAppointments();
    loadDoctorCompleted();
    loadDoctorPatients();
    loadNotifications();
  } else {
    showToast(res.data.error || "Failed to finalize consultation", "error");
  }
}

// -----------------------------------------------------------------------------
// Doctor Patient Directory & Assigned Patients
// -----------------------------------------------------------------------------
let doctorPatientsCache = [];

async function loadDoctorPatients() {
  if (!currentUser) return;
  const res = await apiRequest(`/api/appointments?doctor_id=${currentUser.id}`);
  const tbody = document.getElementById("doctorPatientsTbody");
  if (!tbody) return;

  if (res.ok && Array.isArray(res.data)) {
    const patientMap = new Map();
    res.data.forEach(a => {
      const key = a.patient_name || `Patient #${a.patient_id}`;
      if (!patientMap.has(key)) {
        patientMap.set(key, {
          id: a.patient_id,
          name: a.patient_name,
          age: a.patient_age,
          gender: a.patient_gender,
          phone: a.patient_phone,
          appointments: [],
          completedCount: 0,
          latestDate: a.appointment_date,
          latestStatus: a.status
        });
      }
      const p = patientMap.get(key);
      p.appointments.push(a);
      if (a.status === "Completed") p.completedCount++;
      if (a.appointment_date >= p.latestDate) {
        p.latestDate = a.appointment_date;
        p.latestStatus = a.status;
      }
    });

    doctorPatientsCache = Array.from(patientMap.values());
    renderDoctorPatientsTable(doctorPatientsCache);
  } else {
    tbody.innerHTML = `<tr><td colspan="7" class="text-center py-4 text-muted">Unable to load patient records.</td></tr>`;
  }
}

function renderDoctorPatientsTable(list) {
  const tbody = document.getElementById("doctorPatientsTbody");
  if (!tbody) return;
  if (!list || list.length === 0) {
    tbody.innerHTML = `<tr><td colspan="7" class="text-center py-4 text-muted">No assigned patients found in your clinical records.</td></tr>`;
    return;
  }

  tbody.innerHTML = list.map(p => {
    const demo = [p.age ? `${p.age} yrs` : "", p.gender || ""].filter(Boolean).join(" • ") || "N/A";
    return `
      <tr>
        <td>
          <div class="user-inline-cell">
            <div class="avatar-circle-sm">${(p.name || 'P').charAt(0).toUpperCase()}</div>
            <div>
              <strong>${escapeHtml(p.name)}</strong>
              <span class="sub-id">Patient ID: #${p.id || 'N/A'}</span>
            </div>
          </div>
        </td>
        <td>${escapeHtml(demo)}</td>
        <td>${escapeHtml(p.phone || 'N/A')}</td>
        <td><span class="badge-count">${p.appointments.length} ${pluralize(p.appointments.length, 'Visit', 'Visits')}</span></td>
        <td><span class="status-badge ${p.latestStatus ? p.latestStatus.toLowerCase() : 'scheduled'}">${escapeHtml(p.latestStatus || 'Scheduled')}</span></td>
        <td>${p.latestDate ? formatFullDate(p.latestDate) : 'N/A'}</td>
        <td>
          <button type="button" class="btn btn-outline-sm" onclick="showDoctorTab('appointments')">
            <i class="fa-regular fa-calendar-check"></i> View Consultations
          </button>
        </td>
      </tr>
    `;
  }).join("");
}

function filterDoctorPatients() {
  const q = (document.getElementById("doctorPatientSearch")?.value || "").toLowerCase().trim();
  if (!q) {
    renderDoctorPatientsTable(doctorPatientsCache);
    return;
  }
  const filtered = doctorPatientsCache.filter(p => 
    (p.name && p.name.toLowerCase().includes(q)) || 
    (p.phone && p.phone.includes(q))
  );
  renderDoctorPatientsTable(filtered);
}

function loadDoctorSchedule() {
  if (!currentUser) return;
  const container = document.getElementById("doctorScheduleSummary");
  if (!container) return;

  const start = currentUser.working_hours_start || '09:00 AM';
  const end = currentUser.working_hours_end || '05:00 PM';
  const duration = currentUser.slot_duration_mins || 60;
  const isActive = currentUser.is_active !== 0;

  const days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"];
  const weekendDays = ["Saturday", "Sunday"];

  container.innerHTML = `
    <div class="schedule-summary-hero mb-3">
      <div class="flex-between">
        <div>
          <span class="text-uppercase text-xs font-bold text-muted">CONFIGURED CLINICAL SHIFT</span>
          <h3 class="schedule-hours-title">${escapeHtml(start)} &ndash; ${escapeHtml(end)}</h3>
          <p class="text-sm text-muted">${duration} Minutes Consultation Slots &bull; ${escapeHtml(currentUser.specialization || "Clinical Practice")}</p>
        </div>
        <div>
          <span class="status-badge ${isActive ? 'completed' : 'cancelled'}">
            <span class="status-dot-sm"></span> ${isActive ? 'Accepting Appointments' : 'Shift Suspended'}
          </span>
        </div>
      </div>
    </div>

    <h4 class="text-sm font-bold text-primary mb-2"><i class="fa-regular fa-calendar-check"></i> WEEKLY OPERATING SCHEDULE</h4>
    <div class="weekly-schedule-list">
      ${days.map(d => `
        <div class="weekly-day-row ${isActive ? 'active-day' : 'inactive-day'}">
          <div class="wdr-day"><i class="fa-regular fa-calendar"></i> <span>${d}</span></div>
          <div class="wdr-hours">${isActive ? `${start} &ndash; ${end}` : 'Off Duty'}</div>
          <div class="wdr-status"><span class="status-badge ${isActive ? 'completed' : 'cancelled'}"><span class="status-dot-sm"></span> ${isActive ? 'Available' : 'Unavailable'}</span></div>
        </div>
      `).join("")}
      ${weekendDays.map(d => `
        <div class="weekly-day-row weekend-day">
          <div class="wdr-day"><i class="fa-regular fa-calendar"></i> <span>${d}</span></div>
          <div class="wdr-hours">Weekend Closed</div>
          <div class="wdr-status"><span class="status-badge pending">On-Call Only</span></div>
        </div>
      `).join("")}
    </div>

    <div class="alert-info-box mt-3">
      <i class="fa-solid fa-hospital"></i>
      <span>Working hours, slot length, and room configurations are managed by Hospital Administration to balance clinical capacity across departments.</span>
    </div>
  `;
}

function loadDoctorProfileForm() {
  if (!currentUser) return;
  document.getElementById("docEditSpecialization").value = currentUser.specialization || "";
  document.getElementById("docEditExperience").value = currentUser.experience || 0;
  document.getElementById("docEditContact").value = currentUser.contact || "";
  document.getElementById("docEditQualifications").value = currentUser.qualifications || "";
  document.getElementById("docEditCertifications").value = currentUser.certifications || "";
  document.getElementById("docEditBio").value = currentUser.bio || "";
}

async function handleDoctorProfileUpdate(e) {
  e.preventDefault();
  const specialization = document.getElementById("docEditSpecialization").value.trim();
  const experience = document.getElementById("docEditExperience").value.trim();
  const contact = document.getElementById("docEditContact").value.trim();
  const qualifications = document.getElementById("docEditQualifications").value.trim();
  const certifications = document.getElementById("docEditCertifications").value.trim();
  const bio = document.getElementById("docEditBio").value.trim();

  const res = await apiRequest(`/api/doctors/${currentUser.id}/profile`, {
    method: "PUT",
    body: JSON.stringify({ specialization, experience, contact, qualifications, certifications, bio })
  });

  if (res.ok && res.data.success) {
    showToast("Doctor profile updated successfully!", "success");
    currentUser.specialization = specialization;
    currentUser.experience = experience;
    currentUser.qualifications = qualifications;
    currentUser.bio = bio;
    loadDoctors();
  } else {
    showToast(res.data.error || "Update failed", "error");
  }
}

// -----------------------------------------------------------------------------
// ADMIN PORTAL LOGIC
// -----------------------------------------------------------------------------
async function loadAdminOverview() {
  const res = await apiRequest("/api/admin/analytics");
  if (res.ok && res.data) {
    const s = res.data;
    const patCount = s.patients || 0;
    const docCount = s.active_doctors || 0;
    const schedCount = s.scheduled || 0;
    const compCount = s.completed || 0;

    const pEl = document.getElementById("admStatPatients");
    const pLbl = document.getElementById("admStatPatientsLabel");
    if (pEl) pEl.textContent = patCount;
    if (pLbl) pLbl.textContent = pluralize(patCount, "Registered patient", "Registered patients");

    const dEl = document.getElementById("admStatDoctors");
    const dLbl = document.getElementById("admStatDoctorsLabel");
    if (dEl) dEl.textContent = docCount;
    if (dLbl) dLbl.textContent = pluralize(docCount, "Active physician", "Active physicians");

    const sEl = document.getElementById("admStatScheduled");
    const sLbl = document.getElementById("admStatScheduledLabel");
    if (sEl) sEl.textContent = schedCount;
    if (sLbl) sLbl.textContent = pluralize(schedCount, "Scheduled visit", "Scheduled visits");

    const cEl = document.getElementById("admStatCompleted");
    const cLbl = document.getElementById("admStatCompletedLabel");
    if (cEl) cEl.textContent = compCount;
    if (cLbl) cLbl.textContent = pluralize(compCount, "Completed consultation", "Completed consultations");

    // Render Specialization Breakdown
    const specContainer = document.getElementById("adminSpecializationBreakdown");
    if (s.specialization_distribution && s.specialization_distribution.length > 0) {
      specContainer.innerHTML = s.specialization_distribution.map(d => `
        <div style="margin-bottom:0.85rem;">
          <div class="flex-between" style="font-size:0.85rem; font-weight:600; margin-bottom:4px;">
            <span>${escapeHtml(d.specialization)}</span>
            <span>${d.count} Appointments</span>
          </div>
          <div style="background:var(--accent-soft); border-radius:999px; height:8px; overflow:hidden;">
            <div style="background:var(--primary); height:8px; width:${Math.min(100, d.count * 15)}%;"></div>
          </div>
        </div>
      `).join("");
    } else {
      specContainer.innerHTML = `<div class="empty-state">No department statistics available.</div>`;
    }

    // Render Doctor Workload
    const docContainer = document.getElementById("adminDoctorWorkloadList");
    if (s.doctor_workload && s.doctor_workload.length > 0) {
      docContainer.innerHTML = s.doctor_workload.map(d => `
        <div class="flex-between mb-2 pb-2" style="border-bottom:1px solid var(--border);">
          <div>
            <strong>${escapeHtml(d.name)}</strong>
            <span style="font-size:0.75rem; color:var(--text-secondary); display:block;">${escapeHtml(d.specialization)}</span>
          </div>
          <div style="text-align:right;">
            <span class="status-badge completed">${d.completed_count || 0} Completed</span>
            <span style="font-size:0.75rem; color:var(--text-secondary); display:block;">${d.total_consultations || 0} Total</span>
          </div>
        </div>
      `).join("");
    }
  }
}

async function loadAdminDoctors() {
  const res = await apiRequest("/api/doctors?include_inactive=1");
  const tbody = document.getElementById("adminDoctorsTbody");
  if (res.ok && Array.isArray(res.data)) {
    tbody.innerHTML = res.data.map(d => `
      <tr>
        <td>#${d.id}</td>
        <td>
          <div class="user-inline-cell">
            <div class="avatar-circle-sm">${getDoctorInitial(d.name)}</div>
            <div>
              <strong>${escapeHtml(d.name)}</strong>
              <span class="sub-id">${escapeHtml(d.contact || 'No contact phone')}</span>
            </div>
          </div>
        </td>
        <td><span class="status-badge scheduled">${escapeHtml(d.specialization)}</span></td>
        <td>${d.experience} ${pluralize(d.experience, 'Year', 'Years')}</td>
        <td>${escapeHtml(d.working_hours_start || '09:00 AM')} &ndash; ${escapeHtml(d.working_hours_end || '05:00 PM')}</td>
        <td>
          <span class="status-badge ${d.is_active ? 'completed' : 'cancelled'}">
            <span class="status-dot-sm"></span> ${d.is_active ? 'Active' : 'Inactive'}
          </span>
        </td>
        <td>
          <div style="display:flex; gap:0.4rem;">
            <button class="btn btn-outline-sm" onclick="openEditDoctorScheduleModal(${d.id}, '${escapeHtml(d.name)}')">
              <i class="fa-solid fa-clock"></i> Schedule
            </button>
            <button class="btn btn-outline-sm" onclick="toggleDoctorStatus(${d.id}, ${d.is_active ? 0 : 1})">
              ${d.is_active ? 'Deactivate' : 'Activate'}
            </button>
          </div>
        </td>
      </tr>
    `).join("");
  }
}

async function handleAddDoctor(e) {
  e.preventDefault();
  const name = document.getElementById("docAddName").value.trim();
  const specialization = document.getElementById("docAddSpec").value.trim();
  const experience = document.getElementById("docAddExp").value.trim();
  const contact = document.getElementById("docAddContact").value.trim();
  const password = document.getElementById("docAddPassword").value.trim() || "password123";
  const qualifications = document.getElementById("docAddQual").value.trim();
  const certifications = document.getElementById("docAddCert").value.trim();
  const bio = document.getElementById("docAddBio").value.trim();

  const res = await apiRequest("/api/doctors", {
    method: "POST",
    body: JSON.stringify({ name, specialization, experience, contact, password, qualifications, certifications, bio })
  });

  if (res.ok && res.data.success) {
    showToast(res.data.message || "Doctor added successfully!", "success");
    closeModal("addDoctorModal");
    loadAdminDoctors();
    loadDoctors();
  } else {
    showToast(res.data.error || "Failed to add doctor", "error");
  }
}

function openEditDoctorScheduleModal(docId, docName) {
  document.getElementById("scheduleDoctorId").value = docId;
  document.getElementById("scheduleDoctorNamePrompt").textContent = `Configuring consultation schedule for ${docName}`;
  openModal("editDoctorScheduleModal");
}

async function handleDoctorScheduleSubmit(e) {
  e.preventDefault();
  const docId = document.getElementById("scheduleDoctorId").value;
  const start = document.getElementById("schedStart").value;
  const end = document.getElementById("schedEnd").value;
  const duration = document.getElementById("schedDuration").value;

  const res = await apiRequest(`/api/doctors/${docId}/schedule`, {
    method: "PUT",
    body: JSON.stringify({ working_hours_start: start, working_hours_end: end, slot_duration_mins: parseInt(duration) })
  });

  if (res.ok && res.data.success) {
    showToast("Doctor working hours updated successfully!", "success");
    closeModal("editDoctorScheduleModal");
    loadAdminDoctors();
  } else {
    showToast(res.data.error || "Schedule update failed", "error");
  }
}

async function toggleDoctorStatus(docId, newStatus) {
  const res = await apiRequest(`/api/doctors/${docId}/status`, {
    method: "PUT",
    body: JSON.stringify({ is_active: newStatus })
  });
  if (res.ok && res.data.success) {
    showToast("Doctor availability status updated.", "info");
    loadAdminDoctors();
    loadDoctors();
  }
}

async function loadAdminPatients() {
  const res = await apiRequest("/api/patients");
  const tbody = document.getElementById("adminPatientsTbody");
  if (res.ok && Array.isArray(res.data)) {
    globalPatients = res.data;
    renderAdminPatientsTable();
  }
}

function renderAdminPatientsTable() {
  const tbody = document.getElementById("adminPatientsTbody");
  const q = (document.getElementById("adminPatientSearch")?.value || "").toLowerCase();
  const filtered = globalPatients.filter(p => 
    p.name.toLowerCase().includes(q) || p.email.toLowerCase().includes(q) || p.phone.includes(q)
  );

  tbody.innerHTML = filtered.map(p => `
    <tr>
      <td>#${p.id}</td>
      <td>
        <div class="user-inline-cell">
          <div class="avatar-circle-sm">${(p.name || 'P').charAt(0).toUpperCase()}</div>
          <div>
            <strong>${escapeHtml(p.name)}</strong>
          </div>
        </div>
      </td>
      <td>${escapeHtml(p.email)}</td>
      <td>${escapeHtml(p.phone)}</td>
      <td>${p.age ? p.age + ' yrs' : 'N/A'} &bull; ${escapeHtml(p.gender || 'N/A')}</td>
      <td>
        <span class="status-badge ${p.status === 'Active' ? 'completed' : 'cancelled'}">
          <span class="status-dot-sm"></span> ${p.status || 'Active'}
        </span>
      </td>
      <td>
        <button class="btn btn-outline-sm" onclick="togglePatientStatus(${p.id}, '${p.status === 'Active' ? 'Inactive' : 'Active'}')">
          ${p.status === 'Active' ? 'Deactivate' : 'Activate'}
        </button>
      </td>
    </tr>
  `).join("");
}

function handleAdminPatientSearch() {
  renderAdminPatientsTable();
}

async function togglePatientStatus(patientId, newStatus) {
  const res = await apiRequest(`/api/patients/${patientId}/status`, {
    method: "PUT",
    body: JSON.stringify({ status: newStatus })
  });
  if (res.ok && res.data.success) {
    showToast(`Patient status changed to ${newStatus}`, "info");
    loadAdminPatients();
  }
}

async function loadAdminAppointments() {
  const status = document.getElementById("adminApptStatusFilter")?.value || "";
  let url = "/api/appointments";
  if (status) url += `?status=${status}`;

  const res = await apiRequest(url);
  const tbody = document.getElementById("adminAppointmentsTbody");
  if (res.ok && Array.isArray(res.data)) {
    tbody.innerHTML = res.data.map(a => `
      <tr>
        <td>#${a.id}</td>
        <td><strong>${a.appointment_date}</strong><br><span style="font-size:0.75rem; color:var(--text-secondary);">${a.time_slot}</span></td>
        <td>${escapeHtml(a.patient_name)}</td>
        <td>${escapeHtml(a.doctor_name)}</td>
        <td><span class="status-badge ${a.status.toLowerCase()}">${a.status}</span></td>
        <td>${escapeHtml(a.notes || "None")}</td>
        <td>
          <button class="btn btn-outline-sm" onclick="openClinicalSummaryModal(${a.id})">
            <i class="fa-solid fa-file-medical"></i> View
          </button>
        </td>
      </tr>
    `).join("");
  }
}

async function loadAdminAnalytics() {
  const res = await apiRequest("/api/admin/analytics");
  const container = document.getElementById("adminAnalyticsContainer");
  if (!container) return;

  if (res.ok && res.data) {
    const s = res.data;
    const totalAppts = Math.max(1, s.appointments || 0);
    const completionRate = Math.round(((s.completed || 0) / totalAppts) * 100);
    const cancellationRate = Math.round(((s.cancelled || 0) / totalAppts) * 100);
    const staffUtilization = Math.round(((s.active_doctors || 0) / Math.max(1, s.doctors || 0)) * 100);

    container.innerHTML = `
      <!-- Executive Operational KPI Strip -->
      <div class="analytics-executive-grid">
        <div class="analytics-executive-card">
          <div class="a-icon-wrap emerald"><i class="fa-solid fa-hospital-user"></i></div>
          <div class="a-info">
            <h4>${s.appointments || 0}</h4>
            <span>Cumulative Consultations</span>
          </div>
        </div>
        <div class="analytics-executive-card">
          <div class="a-icon-wrap green"><i class="fa-solid fa-circle-check"></i></div>
          <div class="a-info">
            <h4>${s.completed || 0} <small style="font-size:0.85rem; font-weight:600; color:var(--success);">(${completionRate}%)</small></h4>
            <span>Completed Visits</span>
          </div>
        </div>
        <div class="analytics-executive-card">
          <div class="a-icon-wrap amber"><i class="fa-solid fa-user-doctor"></i></div>
          <div class="a-info">
            <h4>${s.active_doctors || 0} / ${s.doctors || 0}</h4>
            <span>Active Staff (${staffUtilization}%)</span>
          </div>
        </div>
        <div class="analytics-executive-card">
          <div class="a-icon-wrap purple"><i class="fa-solid fa-clock-rotate-left"></i></div>
          <div class="a-info">
            <h4>${s.rescheduled || 0} / ${s.cancelled || 0}</h4>
            <span>Resched / Cancelled</span>
          </div>
        </div>
      </div>

      <!-- Split Analytics Grid -->
      <div class="dashboard-split-grid mb-4">
        <!-- Card 1: Consultation Status Distribution -->
        <div class="panel-card">
          <div class="panel-header">
            <h3><i class="fa-solid fa-chart-pie"></i> Consultation Status Breakdown</h3>
          </div>
          <div class="panel-body">
            <div class="analytics-bar-row">
              <div class="analytics-bar-header">
                <span class="analytics-bar-label"><i class="fa-solid fa-calendar-check text-primary"></i> Scheduled Consultations</span>
                <span class="analytics-bar-count">${s.scheduled || 0} (${Math.round(((s.scheduled || 0)/totalAppts)*100)}%)</span>
              </div>
              <div class="analytics-progress-track">
                <div class="analytics-progress-fill fill-emerald" style="width: ${Math.round(((s.scheduled || 0)/totalAppts)*100)}%;"></div>
              </div>
            </div>

            <div class="analytics-bar-row">
              <div class="analytics-bar-header">
                <span class="analytics-bar-label"><i class="fa-solid fa-circle-check text-success"></i> Completed & Finalized</span>
                <span class="analytics-bar-count">${s.completed || 0} (${completionRate}%)</span>
              </div>
              <div class="analytics-progress-track">
                <div class="analytics-progress-fill fill-green" style="width: ${completionRate}%;"></div>
              </div>
            </div>

            <div class="analytics-bar-row">
              <div class="analytics-bar-header">
                <span class="analytics-bar-label"><i class="fa-solid fa-clock text-purple"></i> Rescheduled Appointments</span>
                <span class="analytics-bar-count">${s.rescheduled || 0} (${Math.round(((s.rescheduled || 0)/totalAppts)*100)}%)</span>
              </div>
              <div class="analytics-progress-track">
                <div class="analytics-progress-fill fill-purple" style="width: ${Math.round(((s.rescheduled || 0)/totalAppts)*100)}%;"></div>
              </div>
            </div>

            <div class="analytics-bar-row">
              <div class="analytics-bar-header">
                <span class="analytics-bar-label"><i class="fa-solid fa-circle-xmark text-danger"></i> Cancelled Appointments</span>
                <span class="analytics-bar-count">${s.cancelled || 0} (${cancellationRate}%)</span>
              </div>
              <div class="analytics-progress-track">
                <div class="analytics-progress-fill fill-danger" style="width: ${cancellationRate}%;"></div>
              </div>
            </div>
          </div>
        </div>

        <!-- Card 2: Department / Specialization Volume -->
        <div class="panel-card">
          <div class="panel-header">
            <h3><i class="fa-solid fa-stethoscope"></i> Department Consultation Volume</h3>
          </div>
          <div class="panel-body">
            ${(s.specialization_distribution && s.specialization_distribution.length > 0) ? 
              s.specialization_distribution.map(d => {
                const pct = Math.round((d.count / totalAppts) * 100);
                return `
                  <div class="analytics-bar-row">
                    <div class="analytics-bar-header">
                      <span class="analytics-bar-label">${escapeHtml(d.specialization)}</span>
                      <span class="analytics-bar-count">${d.count} ${pluralize(d.count, 'Visit', 'Visits')} (${pct}%)</span>
                    </div>
                    <div class="analytics-progress-track">
                      <div class="analytics-progress-fill fill-sage" style="width: ${Math.max(8, pct)}%;"></div>
                    </div>
                  </div>
                `;
              }).join("") : 
              `<div class="empty-state">No department statistics recorded yet.</div>`
            }
          </div>
        </div>
      </div>

      <!-- Card 3: Physician Workload & Performance Table -->
      <div class="panel-card">
        <div class="panel-header flex-between">
          <div>
            <h3><i class="fa-solid fa-user-doctor"></i> Medical Practitioner Workload & Completion Rate</h3>
            <p class="panel-subtitle">Individual physician consultation distribution and clinical finalization</p>
          </div>
        </div>
        <div class="table-responsive">
          <table class="data-table">
            <thead>
              <tr>
                <th>Physician</th>
                <th>Specialization</th>
                <th>Total Consultations</th>
                <th>Completed Visits</th>
                <th>Completion Rate</th>
                <th>Workload Status</th>
              </tr>
            </thead>
            <tbody>
              ${(s.doctor_workload && s.doctor_workload.length > 0) ?
                s.doctor_workload.map(d => {
                  const docTotal = Math.max(1, d.total_consultations || 0);
                  const rate = Math.round(((d.completed_count || 0) / docTotal) * 100);
                  return `
                    <tr>
                      <td>
                        <div class="user-inline-cell">
                          <div class="avatar-circle-sm">${getDoctorInitial(d.name)}</div>
                          <div>
                            <strong>${escapeHtml(d.name)}</strong>
                            <span class="sub-id">Staff ID: #${d.id}</span>
                          </div>
                        </div>
                      </td>
                      <td>${escapeHtml(d.specialization)}</td>
                      <td><strong>${d.total_consultations || 0}</strong></td>
                      <td><span class="status-badge completed">${d.completed_count || 0}</span></td>
                      <td>
                        <div style="display:flex; align-items:center; gap:0.5rem; min-width:130px;">
                          <div class="analytics-progress-track" style="flex:1; height:7px;">
                            <div class="analytics-progress-fill fill-green" style="width:${rate}%;"></div>
                          </div>
                          <span style="font-size:0.78rem; font-weight:700; color:var(--text-primary);">${rate}%</span>
                        </div>
                      </td>
                      <td>
                        <span class="badge-count">
                          ${d.total_consultations > 5 ? 'High Volume' : d.total_consultations > 0 ? 'Active' : 'Standby'}
                        </span>
                      </td>
                    </tr>
                  `;
                }).join("") :
                `<tr><td colspan="6" class="text-center py-4 text-muted">No physician workload data available.</td></tr>`
              }
            </tbody>
          </table>
        </div>
      </div>
    `;
  }
}

async function loadAdminAuditLogs() {
  const res = await apiRequest("/api/history");
  const tbody = document.getElementById("adminAuditTbody");
  if (res.ok && Array.isArray(res.data)) {
    tbody.innerHTML = res.data.map(h => {
      const prev = h.previous_status || "Initial";
      const next = h.new_status;
      return `
        <tr>
          <td><span class="sub-id">#${h.id}</span></td>
          <td><strong>#${h.appointment_id}</strong></td>
          <td>
            <span class="status-badge ${prev.toLowerCase()}" style="font-size:0.7rem; padding:2px 6px;">${prev}</span>
            <span style="color:var(--accent); font-weight:700; margin:0 4px;">&rarr;</span>
            <span class="status-badge ${next.toLowerCase()}" style="font-size:0.7rem; padding:2px 6px;">${next}</span>
          </td>
          <td>
            <strong>${escapeHtml(h.changed_by)}</strong>
            <span class="sub-id">${escapeHtml(h.role || 'System')}</span>
          </td>
          <td style="max-width:240px; font-size:0.84rem; line-height:1.4;">${escapeHtml(h.reason || 'Status transition logged by system')}</td>
          <td style="font-size:0.78rem; font-weight:600; color:var(--text-secondary); white-space:nowrap;">
            ${formatTimestamp(h.timestamp)}
          </td>
        </tr>
      `;
    }).join("");
  }
}

// -----------------------------------------------------------------------------
// UI Utilities: Modals, Toasts, Formatting
// -----------------------------------------------------------------------------
function openModal(id) {
  const el = document.getElementById(id);
  if (el) el.classList.add("show");
}

function closeModal(id) {
  const el = document.getElementById(id);
  if (el) el.classList.remove("show");
}

function showToast(message, type = "info") {
  const container = document.getElementById("toastContainer");
  const toast = document.createElement("div");
  toast.className = `toast ${type}`;
  toast.innerHTML = `
    <i class="fa-solid ${type === 'success' ? 'fa-circle-check text-success' : type === 'error' ? 'fa-circle-exclamation text-danger' : 'fa-circle-info'}"></i>
    <span>${escapeHtml(message)}</span>
  `;
  container.appendChild(toast);
  setTimeout(() => {
    toast.style.opacity = "0";
    toast.style.transform = "translateX(100%)";
    toast.style.transition = "all 0.3s ease";
    setTimeout(() => toast.remove(), 300);
  }, 4000);
}

function todayStr() {
  return new Date().toISOString().split("T")[0];
}

function formatMonth(dateStr) {
  if (!dateStr) return "";
  const d = new Date(dateStr + "T00:00:00");
  return d.toLocaleString("default", { month: "short" });
}

function formatDay(dateStr) {
  if (!dateStr) return "";
  const d = new Date(dateStr + "T00:00:00");
  return d.getDate();
}

function formatTimestamp(isoStr) {
  if (!isoStr) return "";
  try {
    const d = new Date(isoStr);
    return d.toLocaleString();
  } catch (e) {
    return isoStr;
  }
}

function capitalize(str) {
  if (!str) return "";
  return str.charAt(0).toUpperCase() + str.slice(1);
}

function escapeHtml(str) {
  if (str === null || str === undefined) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}
