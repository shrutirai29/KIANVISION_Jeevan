# Jeevan

**Care, Connected. Healthcare, Simplified.**

**Jeevan** is a full-stack healthcare appointment scheduling, clinical consultation, and hospital operations platform built with Flask, SQLite, and vanilla JavaScript. It connects **Patients**, **Doctors**, and **Hospital Administrators** through role-isolated portals backed by atomic slot-conflict protection, immutable clinical records, and an append-only audit trail.

---

## Screenshots

### Authentication Portal
![Jeevan Login Page](docs/screenshots/login.png)

### Patient Dashboard
![Jeevan Patient Dashboard](docs/screenshots/patient-dashboard.png)

### Doctor Clinical Command Center
![Jeevan Doctor Dashboard](docs/screenshots/doctor-dashboard.png)

### Admin Operations Overview
![Jeevan Admin Dashboard](docs/screenshots/admin-dashboard.png)

---

## Key Features

### Patient Portal
- **Account Registration & Login**: Register with validated demographics and sign in via email or Patient ID, or test immediately with Quick Demo Access.
- **Specialist Discovery**: Browse active physicians by specialization, experience, qualifications, and consultation availability.
- **Atomic Appointment Booking**: Real-time time-slot picker (`Scheduled`, `Rescheduled`, `Completed`, `Cancelled`) with database-level conflict prevention so two patients cannot book the same doctor slot simultaneously.
- **Reschedule & Cancel Workflows**: Self-service appointment rescheduling and cancellation with automatic notifications and audit logging.
- **Medical History & Prescriptions**: View completed consultations, recorded diagnoses, prescriptions, and physician recommendations.

### Doctor Portal (Clinical Command Center)
- **Editorial Clinical Workspace**: Asymmetric `TODAY'S CARE` workload summary, featured `NEXT APPOINTMENT` card, chronological `TODAY'S TIMELINE`, and initials-based `CLINICAL QUEUE`.
- **Two-Column Digital Clinical Chart**: Review patient context (demographics, schedule, chief complaint) alongside clinical documentation (Diagnosis, Prescription & Dosage Details, Recommendations & Patient Advice).
- **Immutable Clinical Records**: Completing a consultation permanently locks clinical notes against post-completion edits and provides printable clinical summaries.
- **Patient Directory & Schedule**: Search assigned patients, view visit history, and review configured weekly working hours and slot duration.

### Admin Portal
- **Operations Overview**: Live hospital metrics across registered patients, active physicians, scheduled visits, and completed consultations, plus specialization breakdowns and workload tables.
- **Operational Analytics**: Consultation status distribution and department volume breakdown.
- **Doctor Management**: Onboard new physicians, edit profiles/schedules, and toggle active consultation availability.
- **Append-Only Audit Trail & CSV Exports**: Inspect tamper-evident operational logs and export appointments or audit trails to CSV.

---

## Security & Architecture

- **Role-Based Access Control (RBAC)**: Server-side session enforcement (`patient`, `doctor`, `admin`) protecting every API endpoint and clinical record.
- **CSRF Protection**: Token-verified state-changing requests (`POST`, `PUT`, `PATCH`, `DELETE`) via `/api/auth/csrf`.
- **Password Hashing & Input Validation**: Werkzeug PBKDF2 password hashing and centralized validation in `validators.py`.
- **Rate Limiting & Security Headers**: Login/API rate-limiting and hardened HTTP response headers in `app.py`.
- **Concurrency Safety**: Transactional slot checks in `services.py` and `database.py` preventing double-booking race conditions.

---

## Tech Stack

- **Backend**: Python 3.11+, Flask (`>=2.2.0`), Werkzeug (`>=2.2.0`)
- **Database**: SQLite (`healthcare.db`) with parameterized queries and schema initialization
- **Frontend**: Semantic HTML5 (`templates/index.html`), custom CSS (`static/css/style.css`), vanilla ES6 JavaScript (`static/js/app.js`)
- **CLI**: Interactive terminal interface via `main.py`

---

## Project Structure

```text
Jeevan/
├── app.py                     # Flask application, API routes, RBAC, CSRF & security headers
├── services.py                # Business logic, appointment state machine, clinical records & audit
├── database.py                # SQLite connection management, schema & seed data
├── validators.py              # Input validation & sanitization rules
├── main.py                    # Interactive CLI entry point
├── templates/
│   └── index.html             # Single-page multi-portal UI (Auth, Patient, Doctor, Admin)
├── static/
│   ├── css/style.css          # Unified Plum / Lavender / Peach design system
│   ├── js/app.js              # Frontend state management, API client & portal renderers
│   └── img/                   # Healthcare login artwork & illustration assets
├── docs/
│   └── screenshots/           # UI screenshots embedded in README
├── tests/
│   ├── test_system.py         # Core system & business logic tests (20 tests)
│   ├── test_e2e.py            # End-to-end 8-step clinical workflow test
│   └── test_security_audit.py # Security, RBAC & CSRF audit tests (6 tests)
├── .env.example               # Environment variable template
└── requirements.txt           # Python dependencies
```

---

## Getting Started

### 1. Clone & Install Dependencies

```bash
git clone https://github.com/shrutirai29/KIANVISION_health.git
cd KIANVISION_health
pip install -r requirements.txt
```

### 2. Configure Environment (Optional)

Copy `.env.example` to `.env` and customize `SECRET_KEY`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`, or `PORT` as needed.

### 3. Run the Web Application

```bash
python app.py
```

Open **http://127.0.0.1:5000** in your browser.

### 4. Run the CLI (Optional)

```bash
python main.py
```

---

## Running Tests

Run the full automated test suite:

```bash
python tests/test_system.py
python tests/test_e2e.py
python tests/test_security_audit.py
```

All 3 test suites verify:
- **System Tests (`test_system.py`)**: 20 tests covering registration, auth, booking conflicts, rescheduling, cancellation, clinical completion, and immutability.
- **End-to-End Workflow (`test_e2e.py`)**: 8-step patient registration → booking → doctor queue → consultation completion → patient clinical history retrieval.
- **Security Audit (`test_security_audit.py`)**: 6 tests covering RBAC isolation, CSRF enforcement, unauthorized access blocking, and audit logging.
