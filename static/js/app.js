// Global State & Auth Context
let currentRole = "patient";
let loggedInPatient = null;
let loggedInDoctor = null;
let isAdminLoggedIn = false;

let doctorsList = [];
let patientsList = [];
let appointmentsCache = {}; // Cache to safely store appointment objects by ID

let patientAppointmentsFilter = "upcoming";
let doctorAppointmentsFilter = "upcoming";
let adminAppointmentsFilter = "all";

// Headers with Role Context for API requests
function getAuthHeaders() {
  const headers = { "Content-Type": "application/json" };
  if (currentRole === "patient" && loggedInPatient) {
    headers["X-User-Role"] = "Patient";
    headers["X-User-Id"] = String(loggedInPatient.id);
  } else if (currentRole === "doctor" && loggedInDoctor) {
    headers["X-User-Role"] = "Doctor";
    headers["X-User-Id"] = String(loggedInDoctor.id);
  } else if (currentRole === "admin" && isAdminLoggedIn) {
    headers["X-User-Role"] = "Admin";
    headers["X-User-Id"] = "0";
  }
  return headers;
}

// Initialize on DOM ready
document.addEventListener("DOMContentLoaded", async () => {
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

  // Restore session from localStorage if available
  try {
    const savedPatient = localStorage.getItem("hms_patient");
    if (savedPatient) loggedInPatient = JSON.parse(savedPatient);

    const savedDoctor = localStorage.getItem("hms_doctor");
    if (savedDoctor) loggedInDoctor = JSON.parse(savedDoctor);

    const savedAdmin = localStorage.getItem("hms_admin");
    if (savedAdmin === "true") isAdminLoggedIn = true;
  } catch (e) {}

  await refreshAllData();
});

// Refresh global data
async function refreshAllData() {
  await loadSummaryStats();
  await loadDoctors();
  await loadPatients();
  updateAuthViews();
}

// ============================================================================
// ROLE SWITCHING & AUTH VIEWS
// ============================================================================
function switchRole(role) {
  currentRole = role;
  document.querySelectorAll(".nav-pill").forEach(btn => btn.classList.remove("active"));
  document.querySelectorAll(".role-section").forEach(sec => sec.classList.remove("active-section"));

  const activeBtn = Array.from(document.querySelectorAll(".nav-pill")).find(b => b.innerText.toLowerCase().includes(role));
  if (activeBtn) activeBtn.classList.add("active");

  const targetSection = document.getElementById(`role-${role}`);
  if (targetSection) targetSection.classList.add("active-section");

  updateAuthViews();
}

function updateAuthViews() {
  // 1. Patient Portal View State
  const pLoggedOut = document.getElementById("patientLoggedOutView");
  const pLoggedIn = document.getElementById("patientLoggedInView");
  if (loggedInPatient) {
    if (pLoggedOut) pLoggedOut.style.display = "none";
    if (pLoggedIn) pLoggedIn.style.display = "block";
    updatePatientProfileCard();
    loadPatientAppointments();
  } else {
    if (pLoggedOut) pLoggedOut.style.display = "block";
    if (pLoggedIn) pLoggedIn.style.display = "none";
    renderPatientQuickPicks();
  }

  // 2. Doctor Portal View State
  const dLoggedOut = document.getElementById("doctorLoggedOutView");
  const dLoggedIn = document.getElementById("doctorLoggedInView");
  if (loggedInDoctor) {
    if (dLoggedOut) dLoggedOut.style.display = "none";
    if (dLoggedIn) dLoggedIn.style.display = "block";
    updateDoctorHero();
    loadDoctorAppointments();
  } else {
    if (dLoggedOut) dLoggedOut.style.display = "block";
    if (dLoggedIn) dLoggedIn.style.display = "none";
    populateDoctorLoginDropdown();
  }

  // 3. Admin Portal View State
  const aLoggedOut = document.getElementById("adminLoggedOutView");
  const aLoggedIn = document.getElementById("adminLoggedInView");
  if (isAdminLoggedIn) {
    if (aLoggedOut) aLoggedOut.style.display = "none";
    if (aLoggedIn) aLoggedIn.style.display = "block";
    loadAdminAppointments();
    loadAdminDoctorTable();
    loadAdminPatientTable();
    loadAdminAuditLogs();
  } else {
    if (aLoggedOut) aLoggedOut.style.display = "block";
    if (aLoggedIn) aLoggedIn.style.display = "none";
  }
}

// ============================================================================
// AUTHENTICATION HANDLERS
// ============================================================================

// Patient Login
async function handlePatientLogin(e) {
  e.preventDefault();
  const ident = document.getElementById("patientLoginInput").value.trim();
  if (!ident) return;

  try {
    const res = await fetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ role: "Patient", identifier: ident })
    });
    const data = await res.json();
    if (data.success) {
      loggedInPatient = data.user;
      localStorage.setItem("hms_patient", JSON.stringify(loggedInPatient));
      showToast(data.message, "success");
      updateAuthViews();
    } else {
      showToast(data.error, "error");
    }
  } catch (err) {
    showToast("Login connection error.", "error");
  }
}

function patientLogout() {
  loggedInPatient = null;
  localStorage.removeItem("hms_patient");
  showToast("Patient signed out.", "info");
  updateAuthViews();
}

function renderPatientQuickPicks() {
  const container = document.getElementById("patientQuickPickButtons");
  if (!container) return;
  if (!patientsList || patientsList.length === 0) {
    container.innerHTML = `<span class="empty-hint">No patients registered yet.</span>`;
    return;
  }
  container.innerHTML = patientsList.slice(0, 5).map(p => `
    <button type="button" class="quick-chip" onclick="quickSelectPatient(${p.id})">
      <i class="fa-solid fa-user"></i> ${escapeHtml(p.name)} (#${p.id})
    </button>
  `).join("");
}

function quickSelectPatient(id) {
  const p = patientsList.find(x => x.id === id);
  if (p) {
    loggedInPatient = p;
    localStorage.setItem("hms_patient", JSON.stringify(loggedInPatient));
    showToast(`Signed in as ${p.name}.`, "success");
    updateAuthViews();
  }
}

// Doctor Login
function populateDoctorLoginDropdown() {
  const dropdown = document.getElementById("doctorLoginDropdown");
  if (!dropdown) return;
  dropdown.innerHTML = doctorsList.map(d => `
    <option value="${d.id}">${d.name} (${d.specialization}) - ID #${d.id}</option>
  `).join("");
}

async function handleDoctorLogin(e) {
  e.preventDefault();
  const docId = document.getElementById("doctorLoginDropdown").value;
  if (!docId) return;

  try {
    const res = await fetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ role: "Doctor", identifier: docId })
    });
    const data = await res.json();
    if (data.success) {
      loggedInDoctor = data.user;
      localStorage.setItem("hms_doctor", JSON.stringify(loggedInDoctor));
      showToast(data.message, "success");
      updateAuthViews();
    } else {
      showToast(data.error, "error");
    }
  } catch (err) {
    showToast("Doctor login error.", "error");
  }
}

function doctorLogout() {
  loggedInDoctor = null;
  localStorage.removeItem("hms_doctor");
  showToast("Doctor signed out.", "info");
  updateAuthViews();
}

// Admin Login
async function handleAdminLogin(e) {
  e.preventDefault();
  const password = document.getElementById("adminPasswordInput").value.trim();

  try {
    const res = await fetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ role: "Admin", password: password })
    });
    const data = await res.json();
    if (data.success) {
      isAdminLoggedIn = true;
      localStorage.setItem("hms_admin", "true");
      document.getElementById("adminPasswordInput").value = "";
      showToast(data.message, "success");
      updateAuthViews();
    } else {
      showToast(data.error, "error");
    }
  } catch (err) {
    showToast("Admin authentication error.", "error");
  }
}

function adminLogout() {
  isAdminLoggedIn = false;
  localStorage.removeItem("hms_admin");
  showToast("Admin console locked.", "info");
  updateAuthViews();
}

// ============================================================================
// SYSTEM STATS
// ============================================================================
async function loadSummaryStats() {
  try {
    const res = await fetch("/api/summary");
    const data = await res.json();
    document.getElementById("statDoctors").innerText = data.doctors || 0;
    document.getElementById("statPatients").innerText = data.patients || 0;
    document.getElementById("statScheduled").innerText = (data.scheduled + data.rescheduled) || 0;
    document.getElementById("statCompleted").innerText = data.completed || 0;
  } catch (err) {
    console.error("Error loading stats:", err);
  }
}

// ============================================================================
// DOCTOR DIRECTORY & SEARCH
// ============================================================================
async function loadDoctors(searchQuery = "") {
  try {
    const url = searchQuery ? `/api/doctors?q=${encodeURIComponent(searchQuery)}` : "/api/doctors";
    const res = await fetch(url);
    const data = await res.json();
    doctorsList = data;

    renderDoctorDirectory(doctorsList);
    populateDoctorDropdowns(doctorsList);
  } catch (err) {
    console.error("Error loading doctors:", err);
  }
}

function handleDoctorSearch(query) {
  loadDoctors(query);
}

function populateDoctorDropdowns(doctors) {
  const bookSelect = document.getElementById("bookDoctorSelect");
  if (bookSelect) {
    const prevVal = bookSelect.value;
    bookSelect.innerHTML = '<option value="">-- Choose Doctor --</option>';
    doctors.forEach(d => {
      bookSelect.innerHTML += `<option value="${d.id}">${d.name} (${d.specialization})</option>`;
    });
    if (prevVal && doctors.some(d => d.id == prevVal)) {
      bookSelect.value = prevVal;
    } else if (doctors.length > 0) {
      bookSelect.value = doctors[0].id;
    }
  }
  loadDoctorSlotsForBooking();
}

function getSpecialtyBadgeClass(spec) {
  const s = (spec || "").toLowerCase();
  if (s.includes("cardio")) return "badge-scheduled";
  if (s.includes("neuro")) return "badge-completed";
  if (s.includes("pediat")) return "badge-rescheduled";
  if (s.includes("derm")) return "badge-cancelled";
  return "badge-scheduled";
}

let currentProfileDoctorId = null;

function renderDoctorDirectory(doctors) {
  const container = document.getElementById("doctorDirectoryGrid");
  if (!container) return;
  if (!doctors || doctors.length === 0) {
    container.innerHTML = '<div class="empty-hint"><i class="fa-solid fa-user-doctor-slash"></i> No doctors found matching your search.</div>';
    return;
  }

  container.innerHTML = doctors.map(d => {
    const specialtyClass = getSpecialtyBadgeClass(d.specialization);
    return `
      <div class="doctor-item-card">
        <div>
          <div class="doc-card-head">
            <div class="doc-avatar">
              <i class="fa-solid fa-user-doctor"></i>
            </div>
            <div class="doc-info">
              <h4>${escapeHtml(d.name)}</h4>
              <span class="badge ${specialtyClass}">${escapeHtml(d.specialization)}</span>
            </div>
          </div>
          <div class="doc-card-body">
            <p><i class="fa-solid fa-award text-primary"></i> <strong>Experience:</strong> ${d.experience} Years</p>
            <p><i class="fa-solid fa-phone text-primary"></i> <strong>Contact:</strong> ${escapeHtml(d.contact)}</p>
            <p><i class="fa-solid fa-clock text-primary"></i> <strong>Hours:</strong> Mon - Fri, 09:00 - 17:00</p>
          </div>
        </div>
        <div class="doc-card-actions mt-3">
          <button type="button" class="btn btn-outline-sm" onclick="openDoctorProfileModal(${d.id})">
            <i class="fa-solid fa-id-card"></i> Profile
          </button>
          <button type="button" class="btn btn-primary btn-sm flex-1" onclick="selectDoctorToBook(${d.id})">
            <i class="fa-solid fa-calendar-check"></i> Book Visit
          </button>
        </div>
      </div>
    `;
  }).join("");
}

function openDoctorProfileModal(docId) {
  const doctor = doctorsList.find(d => d.id === docId);
  if (!doctor) return;
  currentProfileDoctorId = docId;

  document.getElementById("docProfileName").innerText = doctor.name;
  document.getElementById("docProfileSpecialty").innerText = doctor.specialization;
  document.getElementById("docProfileSpecialty").className = `badge ${getSpecialtyBadgeClass(doctor.specialization)}`;
  document.getElementById("docProfileExp").innerText = `${doctor.experience} Years of Clinical Experience`;
  document.getElementById("docProfileContact").innerText = doctor.contact;

  openModal("doctorProfileModal");
}

function bookFromDoctorProfile() {
  if (!currentProfileDoctorId) return;
  closeModal("doctorProfileModal");
  selectDoctorToBook(currentProfileDoctorId);
}

function selectDoctorToBook(doctorId) {
  const bookSelect = document.getElementById("bookDoctorSelect");
  if (bookSelect) {
    bookSelect.value = doctorId;
    loadDoctorSlotsForBooking();
    bookSelect.scrollIntoView({ behavior: "smooth" });
  }
}

// ============================================================================
// PATIENTS LOADING
// ============================================================================
async function loadPatients() {
  try {
    const res = await fetch("/api/patients");
    patientsList = await res.json();
    renderPatientQuickPicks();
  } catch (err) {
    console.error("Error loading patients:", err);
  }
}

function updatePatientProfileCard() {
  const container = document.getElementById("patientProfileInfo");
  if (!container || !loggedInPatient) return;

  container.innerHTML = `
    <span class="chip"><strong>Patient Name:</strong> ${escapeHtml(loggedInPatient.name)}</span>
    <span class="chip"><strong>ID:</strong> #${loggedInPatient.id}</span>
    <span class="chip"><strong>Age:</strong> ${loggedInPatient.age}</span>
    <span class="chip"><strong>Gender:</strong> ${escapeHtml(loggedInPatient.gender)}</span>
    <span class="chip"><strong>Phone:</strong> ${escapeHtml(loggedInPatient.phone)}</span>
    <span class="chip"><strong>Email:</strong> ${escapeHtml(loggedInPatient.email)}</span>
  `;
}

// ============================================================================
// APPOINTMENT BOOKING & SLOTS
// ============================================================================
async function loadDoctorSlotsForBooking() {
  const docId = document.getElementById("bookDoctorSelect")?.value;
  const dateStr = document.getElementById("bookDate")?.value;
  const container = document.getElementById("slotPickerContainer");
  const hiddenInput = document.getElementById("selectedTimeSlot");

  if (!container || !hiddenInput) return;
  hiddenInput.value = "";

  if (!docId || !dateStr) {
    container.innerHTML = '<div class="empty-hint">Please choose a doctor and date.</div>';
    return;
  }

  try {
    const res = await fetch(`/api/doctors/${docId}/slots?date=${dateStr}`);
    const data = await res.json();
    const slots = data.slots || [];

    if (slots.length === 0) {
      container.innerHTML = '<div class="empty-hint">No slots configured.</div>';
      return;
    }

    container.innerHTML = slots.map(s => {
      if (s.available) {
        return `<span class="slot-pill available" onclick="selectSlot('${s.slot}', this)">${s.slot}</span>`;
      } else {
        return `<span class="slot-pill booked" title="Already booked">${s.slot} (Booked)</span>`;
      }
    }).join("");
  } catch (err) {
    container.innerHTML = `<div class="empty-hint text-danger">Failed to load slots.</div>`;
  }
}

function selectSlot(slot, element) {
  document.querySelectorAll("#slotPickerContainer .slot-pill").forEach(p => p.classList.remove("selected"));
  element.classList.add("selected");
  document.getElementById("selectedTimeSlot").value = slot;
}

async function handleBookAppointment(e) {
  e.preventDefault();
  if (!loggedInPatient) {
    showToast("Please sign in as a patient first.", "error");
    return;
  }

  const patientId = loggedInPatient.id;
  const doctorId = document.getElementById("bookDoctorSelect").value;
  const dateVal = document.getElementById("bookDate").value;
  const slotVal = document.getElementById("selectedTimeSlot").value;
  const notes = document.getElementById("bookNotes").value;

  if (!slotVal) {
    showToast("Please select an available time slot.", "error");
    return;
  }

  try {
    const res = await fetch("/api/appointments", {
      method: "POST",
      headers: getAuthHeaders(),
      body: JSON.stringify({
        patient_id: patientId,
        doctor_id: doctorId,
        appointment_date: dateVal,
        time_slot: slotVal,
        notes: notes,
        booked_by: `Patient (${loggedInPatient.name})`
      })
    });
    const result = await res.json();

    if (result.success) {
      showToast(result.message, "success");
      document.getElementById("bookNotes").value = "";
      await loadSummaryStats();
      await loadDoctorSlotsForBooking();
      await loadPatientAppointments();
    } else {
      showToast(result.error, "error");
    }
  } catch (err) {
    showToast("Server error booking appointment.", "error");
  }
}

// ============================================================================
// PATIENT APPOINTMENTS LIST
// ============================================================================
function filterPatientAppointments(filter, btn) {
  patientAppointmentsFilter = filter;
  btn.parentElement.querySelectorAll(".filter-btn").forEach(b => b.classList.remove("active"));
  btn.classList.add("active");
  loadPatientAppointments();
}

async function loadPatientAppointments() {
  if (!loggedInPatient) return;
  const tbody = document.getElementById("patientAppointmentsTableBody");
  if (!tbody) return;

  try {
    let url = `/api/appointments?patient_id=${loggedInPatient.id}`;
    if (patientAppointmentsFilter === "upcoming") {
      url += "&timeline=upcoming";
    } else if (patientAppointmentsFilter === "previous") {
      url += "&timeline=previous";
    }

    const res = await fetch(url, { headers: getAuthHeaders() });
    const data = await res.json();

    if (!data || data.length === 0) {
      tbody.innerHTML = `<tr><td colspan="8" class="text-center empty-hint">No ${patientAppointmentsFilter} appointments found.</td></tr>`;
      return;
    }

    // Cache appointments safely
    data.forEach(a => { appointmentsCache[a.id] = a; });

    tbody.innerHTML = data.map(a => `
      <tr>
        <td>#${a.id}</td>
        <td><strong>${escapeHtml(a.doctor_name)}</strong></td>
        <td>${escapeHtml(a.doctor_specialization)}</td>
        <td>${a.appointment_date}</td>
        <td><span class="chip">${a.time_slot}</span></td>
        <td><span class="status-badge status-${a.status.toLowerCase()}">${a.status}</span></td>
        <td>
          <div>${escapeHtml(a.notes || "-")}</div>
          ${a.status === 'Completed' ? `
            <button class="action-btn btn-view-notes" onclick="viewClinicalNotesById(${a.id})">
              <i class="fa-solid fa-file-prescription"></i> View Clinical Notes
            </button>
          ` : ''}
          ${a.status === 'Cancelled' && a.cancellation_reason ? `<small class="text-danger">Reason: ${escapeHtml(a.cancellation_reason)}</small>` : ''}
        </td>
        <td>
          ${(a.status === "Scheduled" || a.status === "Rescheduled") ? `
            <button class="action-btn btn-resched" onclick="openRescheduleModalById(${a.id}, 'Patient')">
              <i class="fa-solid fa-clock"></i> Reschedule
            </button>
            <button class="action-btn btn-cancel" onclick="openCancelModalById(${a.id}, 'Patient')">
              <i class="fa-solid fa-ban"></i> Cancel
            </button>
          ` : `<span class="empty-hint">Locked</span>`}
        </td>
      </tr>
    `).join("");
  } catch (err) {
    console.error("Error loading patient appointments:", err);
  }
}

// ============================================================================
// DOCTOR PORTAL
// ============================================================================
function updateDoctorHero() {
  const container = document.getElementById("doctorProfileHeader");
  if (!container || !loggedInDoctor) return;

  container.innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:center;">
      <div>
        <h3 style="font-size:1.15rem; color:#0f172a; margin-bottom:0.25rem;">${escapeHtml(loggedInDoctor.name)}</h3>
        <p style="color:#0284c7; font-weight:600; font-size:0.88rem;">Specialist in ${escapeHtml(loggedInDoctor.specialization)}</p>
      </div>
      <div style="display:flex; gap:0.75rem;">
        <span class="chip"><strong>Doctor ID:</strong> #${loggedInDoctor.id}</span>
        <span class="chip"><strong>Experience:</strong> ${loggedInDoctor.experience} Years</span>
        <span class="chip"><strong>Contact:</strong> ${escapeHtml(loggedInDoctor.contact)}</span>
      </div>
    </div>
  `;
}

function filterDoctorAppointments(filter, btn) {
  doctorAppointmentsFilter = filter;
  btn.parentElement.querySelectorAll(".filter-btn").forEach(b => b.classList.remove("active"));
  btn.classList.add("active");
  loadDoctorAppointments();
}

async function loadDoctorAppointments() {
  if (!loggedInDoctor) return;
  const tbody = document.getElementById("doctorAppointmentsTableBody");
  if (!tbody) return;

  try {
    let url = `/api/appointments?doctor_id=${loggedInDoctor.id}`;
    if (doctorAppointmentsFilter === "upcoming") {
      url += "&timeline=upcoming";
    } else if (doctorAppointmentsFilter === "previous") {
      url += "&timeline=previous";
    }

    const res = await fetch(url, { headers: getAuthHeaders() });
    const data = await res.json();

    if (!data || data.length === 0) {
      tbody.innerHTML = `<tr><td colspan="8" class="text-center empty-hint">No ${doctorAppointmentsFilter} appointments in queue.</td></tr>`;
      return;
    }

    // Cache appointments safely
    data.forEach(a => { appointmentsCache[a.id] = a; });

    tbody.innerHTML = data.map(a => `
      <tr>
        <td>#${a.id}</td>
        <td><strong>${escapeHtml(a.patient_name)}</strong></td>
        <td>${a.patient_age} yrs / ${escapeHtml(a.patient_gender)}</td>
        <td>${escapeHtml(a.patient_phone)}</td>
        <td><strong>${a.appointment_date}</strong> at <span class="chip">${a.time_slot}</span></td>
        <td><span class="status-badge status-${a.status.toLowerCase()}">${a.status}</span></td>
        <td>
          <div>${escapeHtml(a.notes || "-")}</div>
          ${a.status === 'Completed' ? `
            <button class="action-btn btn-view-notes" onclick="viewClinicalNotesById(${a.id})">
              <i class="fa-solid fa-file-medical"></i> Clinical Rx
            </button>
          ` : ''}
          ${a.status === 'Cancelled' && a.cancellation_reason ? `<small class="text-danger">Reason: ${escapeHtml(a.cancellation_reason)}</small>` : ''}
        </td>
        <td>
          ${(a.status === "Scheduled" || a.status === "Rescheduled") ? `
            <button class="action-btn btn-complete" onclick="openCompleteModalById(${a.id})">
              <i class="fa-solid fa-check"></i> Complete
            </button>
            <button class="action-btn btn-resched" onclick="openRescheduleModalById(${a.id}, 'Doctor')">
              <i class="fa-solid fa-clock"></i> Reschedule
            </button>
            <button class="action-btn btn-cancel" onclick="openCancelModalById(${a.id}, 'Doctor')">
              <i class="fa-solid fa-ban"></i> Cancel
            </button>
          ` : `<span class="empty-hint">Completed / Locked</span>`}
        </td>
      </tr>
    `).join("");
  } catch (err) {
    console.error("Error loading doctor appointments:", err);
  }
}

// ============================================================================
// ADMIN PORTAL
// ============================================================================
async function handleAdminAddDoctor(e) {
  e.preventDefault();
  const name = document.getElementById("admDocName").value;
  const spec = document.getElementById("admDocSpec").value;
  const exp = document.getElementById("admDocExp").value;
  const contact = document.getElementById("admDocContact").value;

  try {
    const res = await fetch("/api/doctors", {
      method: "POST",
      headers: getAuthHeaders(),
      body: JSON.stringify({ name, specialization: spec, experience: exp, contact })
    });
    const result = await res.json();
    if (result.success) {
      showToast(result.message, "success");
      document.getElementById("adminAddDoctorForm").reset();
      await refreshAllData();
    } else {
      showToast(result.error, "error");
    }
  } catch (err) {
    showToast("Failed to add doctor.", "error");
  }
}

function filterAdminAppointments(filter, btn) {
  adminAppointmentsFilter = filter;
  btn.parentElement.querySelectorAll(".filter-btn").forEach(b => b.classList.remove("active"));
  btn.classList.add("active");
  loadAdminAppointments();
}

async function loadAdminAppointments() {
  const tbody = document.getElementById("adminAppointmentsTableBody");
  if (!tbody) return;

  try {
    let url = "/api/appointments";
    if (adminAppointmentsFilter !== "all") {
      url += `?status=${adminAppointmentsFilter}`;
    }

    const res = await fetch(url, { headers: getAuthHeaders() });
    const data = await res.json();

    if (!data || data.length === 0) {
      tbody.innerHTML = `<tr><td colspan="8" class="text-center empty-hint">No appointments found.</td></tr>`;
      return;
    }

    // Cache appointments safely
    data.forEach(a => { appointmentsCache[a.id] = a; });

    tbody.innerHTML = data.map(a => `
      <tr>
        <td>#${a.id}</td>
        <td><strong>${escapeHtml(a.patient_name)}</strong></td>
        <td>${escapeHtml(a.doctor_name)} (${escapeHtml(a.doctor_specialization)})</td>
        <td>${a.appointment_date}</td>
        <td><span class="chip">${a.time_slot}</span></td>
        <td><span class="status-badge status-${a.status.toLowerCase()}">${a.status}</span></td>
        <td>
          <div>${escapeHtml(a.notes || "-")}</div>
          ${a.status === 'Completed' ? `
            <button class="action-btn btn-view-notes" onclick="viewClinicalNotesById(${a.id})">
              <i class="fa-solid fa-file-medical"></i> View Rx
            </button>
          ` : ''}
          ${a.status === 'Cancelled' && a.cancellation_reason ? `<small class="text-danger">Reason: ${escapeHtml(a.cancellation_reason)}</small>` : ''}
        </td>
        <td>
          ${(a.status === "Scheduled" || a.status === "Rescheduled") ? `
            <button class="action-btn btn-complete" onclick="openCompleteModalById(${a.id})">
              <i class="fa-solid fa-check"></i> Complete
            </button>
            <button class="action-btn btn-resched" onclick="openRescheduleModalById(${a.id}, 'Admin')">
              <i class="fa-solid fa-clock"></i> Reschedule
            </button>
            <button class="action-btn btn-cancel" onclick="openCancelModalById(${a.id}, 'Admin')">
              <i class="fa-solid fa-ban"></i> Cancel
            </button>
          ` : `<span class="empty-hint">Completed / Locked</span>`}
        </td>
      </tr>
    `).join("");
  } catch (err) {
    console.error("Error loading admin appointments:", err);
  }
}

function loadAdminDoctorTable() {
  const tbody = document.getElementById("adminDoctorsTableBody");
  if (!tbody) return;
  tbody.innerHTML = doctorsList.map(d => `
    <tr>
      <td>#${d.id}</td>
      <td><strong>${escapeHtml(d.name)}</strong></td>
      <td>${escapeHtml(d.specialization)}</td>
      <td>${d.experience} yrs</td>
      <td>${escapeHtml(d.contact)}</td>
    </tr>
  `).join("");
}

function loadAdminPatientTable() {
  const tbody = document.getElementById("adminPatientsTableBody");
  if (!tbody) return;
  tbody.innerHTML = patientsList.map(p => `
    <tr>
      <td>#${p.id}</td>
      <td><strong>${escapeHtml(p.name)}</strong></td>
      <td>${escapeHtml(p.email)}</td>
      <td>${escapeHtml(p.phone)}</td>
      <td>${p.age}</td>
      <td>${escapeHtml(p.gender)}</td>
    </tr>
  `).join("");
}

async function loadAdminAuditLogs() {
  const tbody = document.getElementById("adminAuditTableBody");
  if (!tbody) return;
  try {
    const res = await fetch("/api/history", { headers: getAuthHeaders() });
    const data = await res.json();
    if (!data || data.length === 0) {
      tbody.innerHTML = `<tr><td colspan="9" class="text-center empty-hint">No audit events recorded yet.</td></tr>`;
      return;
    }
    tbody.innerHTML = data.map(l => `
      <tr>
        <td>#${l.id}</td>
        <td>#${l.appointment_id}</td>
        <td>${escapeHtml(l.patient_name)}</td>
        <td>${escapeHtml(l.doctor_name)}</td>
        <td>${l.previous_status ? `<span class="status-badge status-${l.previous_status.toLowerCase()}">${l.previous_status}</span>` : '<span class="empty-hint">None</span>'}</td>
        <td><span class="status-badge status-${l.new_status.toLowerCase()}">${l.new_status}</span></td>
        <td><strong>${escapeHtml(l.changed_by)}</strong></td>
        <td>${escapeHtml(l.reason || "-")}</td>
        <td><small>${l.timestamp ? l.timestamp.replace("T", " ").substring(0, 19) : ""}</small></td>
      </tr>
    `).join("");
  } catch (err) {
    console.error("Error loading audit logs:", err);
  }
}

// ============================================================================
// PATIENT REGISTRATION MODAL
// ============================================================================
async function handleRegisterPatient(e) {
  e.preventDefault();
  const name = document.getElementById("regName").value;
  const email = document.getElementById("regEmail").value;
  const phone = document.getElementById("regPhone").value;
  const age = document.getElementById("regAge").value;
  const gender = document.getElementById("regGender").value;

  try {
    const res = await fetch("/api/patients", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, email, phone, age, gender })
    });
    const result = await res.json();

    if (result.success) {
      showToast(result.message, "success");
      closeModal("registerPatientModal");
      document.getElementById("patientRegisterForm").reset();
      await loadPatients();
      loggedInPatient = result.patient;
      localStorage.setItem("hms_patient", JSON.stringify(loggedInPatient));
      updateAuthViews();
      loadSummaryStats();
    } else {
      showToast(result.error, "error");
    }
  } catch (err) {
    showToast("Error registering patient.", "error");
  }
}

// ============================================================================
// RESCHEDULE MODAL
// ============================================================================
function openRescheduleModalById(apptId, role) {
  const appt = appointmentsCache[apptId];
  if (!appt) return;
  document.getElementById("rescheduleApptId").value = appt.id;
  document.getElementById("rescheduleDocId").value = appt.doctor_id;
  document.getElementById("rescheduleChangedBy").value = role;
  document.getElementById("rescheduleDetailsText").innerHTML = `
    <strong>Appointment #${appt.id}:</strong> ${escapeHtml(appt.patient_name)} with ${escapeHtml(appt.doctor_name)}<br>
    <strong>Current Booking:</strong> ${appt.appointment_date} at ${appt.time_slot}
  `;
  document.getElementById("rescheduleDate").value = appt.appointment_date;
  loadDoctorSlotsForReschedule();
  openModal("rescheduleModal");
}

async function loadDoctorSlotsForReschedule() {
  const docId = document.getElementById("rescheduleDocId").value;
  const dateStr = document.getElementById("rescheduleDate").value;
  const container = document.getElementById("rescheduleSlotPicker");
  const hiddenInput = document.getElementById("rescheduleSelectedSlot");

  hiddenInput.value = "";
  if (!docId || !dateStr) return;

  try {
    const res = await fetch(`/api/doctors/${docId}/slots?date=${dateStr}`);
    const data = await res.json();
    const slots = data.slots || [];

    container.innerHTML = slots.map(s => {
      if (s.available) {
        return `<span class="slot-pill available" onclick="selectRescheduleSlot('${s.slot}', this)">${s.slot}</span>`;
      } else {
        return `<span class="slot-pill booked" title="Booked">${s.slot} (Booked)</span>`;
      }
    }).join("");
  } catch (err) {
    container.innerHTML = `<div class="empty-hint text-danger">Error loading slots</div>`;
  }
}

function selectRescheduleSlot(slot, element) {
  document.querySelectorAll("#rescheduleSlotPicker .slot-pill").forEach(p => p.classList.remove("selected"));
  element.classList.add("selected");
  document.getElementById("rescheduleSelectedSlot").value = slot;
}

async function handleConfirmReschedule(e) {
  e.preventDefault();
  const apptId = document.getElementById("rescheduleApptId").value;
  const role = document.getElementById("rescheduleChangedBy").value;
  const newDate = document.getElementById("rescheduleDate").value;
  const newSlot = document.getElementById("rescheduleSelectedSlot").value;
  const reason = document.getElementById("rescheduleReason").value;

  if (!newSlot) {
    showToast("Please select an available time slot.", "error");
    return;
  }

  try {
    const res = await fetch(`/api/appointments/${apptId}/reschedule`, {
      method: "POST",
      headers: getAuthHeaders(),
      body: JSON.stringify({
        new_date: newDate,
        new_time_slot: newSlot,
        reason: reason,
        changed_by: `${role} (${role === 'Patient' ? loggedInPatient?.name : loggedInDoctor?.name || 'User'})`
      })
    });
    const result = await res.json();

    if (result.success) {
      showToast(result.message, "success");
      closeModal("rescheduleModal");
      document.getElementById("rescheduleForm").reset();
      updateAuthViews();
      loadSummaryStats();
    } else {
      showToast(result.error, "error");
    }
  } catch (err) {
    showToast("Failed to reschedule appointment.", "error");
  }
}

// ============================================================================
// COMPLETE MODAL (Diagnosis, Prescription, Recommendations)
// ============================================================================
function openCompleteModalById(apptId) {
  const appt = appointmentsCache[apptId];
  if (!appt) return;
  document.getElementById("completeApptId").value = appt.id;
  document.getElementById("completeDetailsText").innerHTML = `
    Completing clinical consultation for: <strong>${escapeHtml(appt.patient_name)}</strong> (Appt #${appt.id})
  `;
  document.getElementById("completeDiagnosis").value = "";
  document.getElementById("completePrescription").value = "";
  document.getElementById("completeRecommendations").value = "";
  openModal("completeModal");
}

async function handleConfirmComplete(e) {
  e.preventDefault();
  const apptId = document.getElementById("completeApptId").value;
  const diag = document.getElementById("completeDiagnosis").value.trim();
  const rx = document.getElementById("completePrescription").value.trim();
  const rec = document.getElementById("completeRecommendations").value.trim();

  if (!diag) {
    showToast("Diagnosis is required.", "error");
    return;
  }

  try {
    const res = await fetch(`/api/appointments/${apptId}/complete`, {
      method: "POST",
      headers: getAuthHeaders(),
      body: JSON.stringify({
        diagnosis: diag,
        prescription: rx,
        recommendations: rec,
        changed_by: loggedInDoctor ? `Dr. ${loggedInDoctor.name}` : "Doctor"
      })
    });
    const result = await res.json();

    if (result.success) {
      showToast(result.message, "success");
      closeModal("completeModal");
      updateAuthViews();
      loadSummaryStats();
    } else {
      showToast(result.error, "error");
    }
  } catch (err) {
    showToast("Failed to complete appointment.", "error");
  }
}

// ============================================================================
// CANCEL MODAL
// ============================================================================
function openCancelModalById(apptId, role) {
  const appt = appointmentsCache[apptId];
  if (!appt) return;
  document.getElementById("cancelApptId").value = appt.id;
  document.getElementById("cancelByRole").value = role;
  document.getElementById("cancelDetailsText").innerHTML = `
    Are you sure you want to cancel appointment <strong>#${appt.id}</strong> (${escapeHtml(appt.patient_name)} with ${escapeHtml(appt.doctor_name)})?
  `;
  document.getElementById("cancelReason").value = "";
  openModal("cancelModal");
}

async function handleConfirmCancel(e) {
  e.preventDefault();
  const apptId = document.getElementById("cancelApptId").value;
  const role = document.getElementById("cancelByRole").value;
  const reason = document.getElementById("cancelReason").value;

  try {
    const res = await fetch(`/api/appointments/${apptId}/cancel`, {
      method: "POST",
      headers: getAuthHeaders(),
      body: JSON.stringify({
        reason: reason,
        cancelled_by: `${role} (${role === 'Patient' ? loggedInPatient?.name : loggedInDoctor?.name || 'User'})`
      })
    });
    const result = await res.json();

    if (result.success) {
      showToast(result.message, "success");
      closeModal("cancelModal");
      updateAuthViews();
      loadSummaryStats();
    } else {
      showToast(result.error, "error");
    }
  } catch (err) {
    showToast("Failed to cancel appointment.", "error");
  }
}

// ============================================================================
// VIEW CLINICAL NOTES MODAL
// ============================================================================
function viewClinicalNotesById(apptId) {
  const appt = appointmentsCache[apptId];
  if (!appt) return;

  const container = document.getElementById("clinicalDetailsBody");
  if (!container) return;

  container.innerHTML = `
    <div class="modal-highlight">
      <strong>Appointment #${appt.id}</strong><br>
      Patient: <strong>${escapeHtml(appt.patient_name)}</strong> | Doctor: <strong>${escapeHtml(appt.doctor_name)}</strong><br>
      Date: <strong>${appt.appointment_date}</strong> at <strong>${appt.time_slot}</strong>
    </div>
    ${appt.notes ? `
      <div class="clinical-detail-item" style="border-left-color: #0284c7;">
        <strong style="color: #0284c7;"><i class="fa-solid fa-notes-medical"></i> Reason for Visit / Symptoms:</strong>
        <p>${escapeHtml(appt.notes)}</p>
      </div>
    ` : ''}
    ${appt.diagnosis ? `
      <div class="clinical-detail-item">
        <strong><i class="fa-solid fa-stethoscope"></i> Clinical Diagnosis:</strong>
        <p>${escapeHtml(appt.diagnosis)}</p>
      </div>
    ` : ''}
    ${appt.prescription ? `
      <div class="clinical-detail-item">
        <strong><i class="fa-solid fa-prescription"></i> Prescription & Medication:</strong>
        <p>${escapeHtml(appt.prescription)}</p>
      </div>
    ` : ''}
    ${appt.recommendations ? `
      <div class="clinical-detail-item">
        <strong><i class="fa-solid fa-lightbulb"></i> Clinical Advice & Recommendations:</strong>
        <p>${escapeHtml(appt.recommendations)}</p>
      </div>
    ` : ''}
    ${appt.cancellation_reason ? `
      <div class="clinical-detail-item" style="border-left-color: #dc2626;">
        <strong style="color: #dc2626;"><i class="fa-solid fa-ban"></i> Cancellation Reason:</strong>
        <p>${escapeHtml(appt.cancellation_reason)}</p>
      </div>
    ` : ''}
    ${!appt.diagnosis && !appt.prescription && !appt.recommendations && !appt.cancellation_reason ? `
      <p class="empty-hint">No additional clinical notes recorded for this visit.</p>
    ` : ''}
  `;

  openModal("clinicalDetailsModal");
}

// ============================================================================
// MODAL & TOAST HELPERS
// ============================================================================
function openModal(id) {
  const m = document.getElementById(id);
  if (m) m.classList.add("show");
}

function closeModal(id) {
  const m = document.getElementById(id);
  if (m) m.classList.remove("show");
}

window.onclick = function(event) {
  if (event.target.classList.contains("modal")) {
    event.target.classList.remove("show");
  }
};

function showToast(msg, type = "info") {
  const toast = document.getElementById("toast");
  if (!toast) return;
  toast.className = `toast ${type} show`;
  const icon = type === "success" ? "fa-circle-check" : type === "error" ? "fa-circle-xmark" : "fa-circle-info";
  toast.innerHTML = `<i class="fa-solid ${icon}"></i> <span>${escapeHtml(msg)}</span>`;

  setTimeout(() => {
    toast.classList.remove("show");
  }, 4000);
}

function escapeHtml(str) {
  if (!str) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}
