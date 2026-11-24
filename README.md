# KIANVISION HEALTH — Smart Healthcare Appointment & Management System
> **Care, Connected. Healthcare, Simplified.**  
> An Enterprise-Grade, HIPAA-Ready Clinical Consultation & Hospital Management SaaS Platform.

---

## 🏥 Project Overview

**KIANVISION HEALTH** is a full-stack, secure, modern healthcare management system designed for hospitals, clinical practices, and multi-specialty healthcare networks. It provides a complete digital experience for **Patients**, **Doctors**, and **Hospital Administrators**, accessible via an intuitive **Web Application** and an interactive **Python Terminal CLI**, both operating synchronously on the same underlying SQLite database.

---

## 🏗️ System Architecture

The project preserves a clean, modular, and maintainable architecture:

- **Backend Framework**: Python 3.11+ / Flask RESTful API (`app.py`).
- **Business Logic Layer**: `HealthcareService` in `services.py` encapsulating role-based access control, atomic transaction locking, and clinical validation.
- **Database Layer**: SQLite 3 (`healthcare.db`) via `database.py` with foreign key enforcement (`PRAGMA foreign_keys = ON`), dynamic migrations (`migrate_db`), and query indexing.
- **Security Engine**:
  - Werkzeug scrypt password hashing (`generate_password_hash`, `check_password_hash`).
  - Signed server-side Flask session cookies (`HttpOnly`, `SameSite=Lax`).
  - Per-session cryptographic CSRF tokens (`X-CSRF-Token`).
  - In-memory rate limiting against brute-force login attempts (5 attempts / 5 minutes).
  - Strict server-side RBAC decorators (`@login_required`, `@role_required`).
- **Web Frontend**:
  - Modern Single-Page Application (SPA) architecture in `templates/index.html`.
  - Vanilla JavaScript (`static/js/app.js`) with asynchronous state management, skeleton loaders, and toast notifications.
  - Custom Healthcare SaaS CSS Design System (`static/css/style.css`) using the official Emerald Clinical Identity (Forest Emerald `#174A3A`, Dark Forest `#10382B`, Clinical Green `#2F6B55`, Sage `#78A68F`, Pale Sage `#E3EFE8`, Warm Ivory `#F7F6F1`, Charcoal `#17211D` — strictly ZERO BLUE).
- **Terminal CLI Interface**: Menu-driven terminal console (`main.py`) providing full administrative, physician, and patient capabilities.
- **Automated Verification**: Comprehensive test suites in `tests/test_system.py` (20 required scenarios) and `tests/test_e2e.py` (8-step end-to-end clinical lifecycle).

---

## 🌟 Core Features & Role Capabilities

### 1. 👤 Patient Portal
- **Secure Registration & Authentication**: Full profile registration with age, gender, phone, email, and password hashing.
- **Interactive Guided Booking**: Real-time specialist search, interactive calendar, and dynamically rendered consultation slots.
- **Appointment Management**: View upcoming vs. past visits, self-service cancellation with mandatory reason, and conflict-checked rescheduling.
- **Prescription & Clinical Records**: View verified diagnoses, dosage instructions, and attending clinician notes.
- **Printable Clinical Summary**: Generate official consultation records with clinic information and mandatory clinical disclaimer.
- **Profile Management**: Update contact details, age, gender, and password.

### 2. 🩺 Doctor Portal
- **Consultation Queue**: Real-time queue of scheduled patients with symptom previews.
- **Clinical Notes Recording**: Finalize consultations with required **Diagnosis**, **Prescription**, and **Recommendations**.
- **Immutable Records**: Once completed by the attending doctor, appointments are permanently locked against future alterations.
- **Schedule Overview**: Review configured operating hours and slot durations.
- **Doctor Profile Management**: Update qualifications, board certifications, and clinical biography.

### 3. 🛡️ Hospital Administrator Portal
- **Operational Overview**: Real-time hospital metrics (registered patients, active doctors, scheduled, completed, and cancelled visits).
- **Doctor Management**: Add new doctors, configure working hours (`09:00 AM - 05:00 PM`), and toggle doctor availability (`Active` / `Inactive`).
- **Patient Directory**: Search patients and manage account status.
- **Appointment Overseer**: Filter appointments by status, physician, patient, and date.
- **Operational Analytics**: Visual specialization distribution, doctor workload breakdown, and completion rate analytics.
- **Append-Only Audit Trail**: Immutable log of every appointment status transition, acting user, reason, and timestamp.
- **One-Click CSV Export**: Export hospital appointments and complete audit logs in CSV format.

---

## 🎨 Design System & Color Palette (Emerald Clinical Identity — NO BLUE)

KIANVISION HEALTH follows a sophisticated healthcare-inspired **Forest Emerald + Sage + Warm Ivory + Charcoal** visual identity:

| Role / Element | Color Variable | Hex Code | Purpose |
| :--- | :--- | :--- | :--- |
| **Forest Emerald** | `--primary` | `#174A3A` | Sidebar navigation, primary buttons, branding |
| **Dark Forest** | `--primary-dark` | `#10382B` | Button hover, sidebar footer |
| **Clinical Green** | `--primary-light`| `#2F6B55` | Specialty indicators, interactive highlights |
| **Sage** | `--accent` | `#78A68F` | Active menu accents, icon accents |
| **Pale Sage** | `--accent-soft` | `#E3EFE8` | Soft panels, badges, icon containers |
| **Warm Ivory** | `--background` | `#F7F6F1` | Primary application background |
| **Clean White** | `--surface` | `#FFFFFF` | Elevating panels, cards, modals |
| **Charcoal** | `--text-primary` | `#17211D` | High-contrast readable typography |
| **Gray-Green** | `--text-secondary`| `#66736C`| Descriptions, supporting metadata, timestamps |
| **Sage Border** | `--border` | `#DCE3DE` | Clean borders |

---

## 🔒 Security & Data Integrity Safeguards

1. **Strict Server-Side Authorization**: Client-controlled role headers (`X-User-Role`, `X-User-Id`) are never trusted for cookie sessions; user identity is strictly retrieved from verified server-side session cookies.
2. **Atomic Double-Booking Prevention**: Database operations execute inside atomic SQLite `BEGIN IMMEDIATE` transactions to prevent race conditions during concurrent booking requests.
3. **Slot Release**: When an appointment is cancelled, its slot is immediately released and made available for other patients.
4. **Completed Visit Immutability**: Completed appointments cannot be cancelled, rescheduled, or overwritten.
5. **Rate Limiting**: Authentication routes are protected by IP and identifier rate limiting (max 5 failed attempts per 5-minute window).
6. **CSRF Protection**: All state-changing requests (POST, PUT, DELETE) require a cryptographically verified `X-CSRF-Token` header.
7. **Environment Secrets**: Secrets, admin passwords, and database paths are loaded from environment variables with safe development defaults.

---

## 🚀 Quick Start Guide

### Prerequisites
- Python 3.10+ installed
- SQLite3 (included with Python)

### 1. Installation
Clone the repository and install dependencies:
```bash
git clone https://github.com/shrutirai29/KIANVISION_health.git
cd KIANVISION_health
pip install -r requirements.txt
```

### 2. Environment Configuration
Copy `.env.example` to `.env` (optional for local development; defaults are provided):
```bash
cp .env.example .env
```

### 3. Launch the Web Application
```bash
python app.py
```
Open **[http://127.0.0.1:5000](http://127.0.0.1:5000)** in your browser.

### 4. Launch the Interactive CLI
In a separate terminal:
```bash
python main.py
```

---

## 🔑 Demo Credentials for Local Evaluation

> [!WARNING]
> **DEMO EVALUATION CREDENTIALS ONLY**: The default credentials listed below (`admin / admin123`) are pre-seeded for demonstration and automated testing only. In production environments, never deploy with default credentials. Set high-entropy credentials via `ADMIN_PASSWORD` and `SECRET_KEY` environment variables.

| Role | Identifier / Email | Password | Environment Variable | Notes |
| :--- | :--- | :--- | :--- | :--- |
| **Admin** | `admin` | `admin123` *(Demo)* | `ADMIN_PASSWORD` | Hospital administration, doctor onboarding, audit logs, CSV exports |
| **Doctor** | `1` or `Dr. Sarah Jenkins` | `password123` | N/A | Cardiology specialist with active consultations |
| **Doctor** | `2` or `Dr. Rajesh Sharma` | `password123` | N/A | Senior Neurologist |
| **Doctor** | `3` or `Dr. Emily Chen` | `password123` | N/A | Pediatrics specialist |
| **Patient**| `1` or `alice.smith@example.com`| `password123` | N/A | Demo patient profile with existing visits |
| **Patient**| `2` or `bob.miller@example.com` | `password123` | N/A | Demo patient profile |

*(One-click demo buttons are available on all login screens for testing).*

---

## 🧪 Automated Testing Suite

The repository includes a comprehensive 20-scenario unit/integration test suite, an 8-step end-to-end integration test, and a dedicated security audit suite:

### 1. Run All 20 Functional & System Tests:
```bash
python tests/test_system.py
```
**Test Coverage Matrix:**
1. `test_01_patient_registration`: Valid patient registration & credential storage.
2. `test_02_duplicate_email_prevention`: Rejection of duplicate email addresses.
3. `test_03_authentication`: Successful authentication for Patient, Doctor, Admin.
4. `test_04_invalid_authentication`: Rejection of invalid passwords and non-existent IDs.
5. `test_05_patient_data_isolation`: Patients cannot access records of other patients.
6. `test_06_doctor_data_isolation`: Doctors only access their assigned consultations.
7. `test_07_admin_authorization`: Full system administrative privilege verification.
8. `test_08_appointment_booking`: Slot allocation and status transition to `Scheduled`.
9. `test_09_doctor_double_booking`: Prevention of doctor double-booking.
10. `test_10_patient_double_booking`: Prevention of patient concurrent appointments.
11. `test_11_concurrent_booking_attempts`: Threaded concurrent booking atomic race protection.
12. `test_12_cancellation`: Patient cancellation with mandatory reason.
13. `test_13_slot_release`: Immediate slot release upon cancellation.
14. `test_14_rescheduling`: Rescheduling to new date/slot with full conflict checks.
15. `test_15_completed_appointment_immutability`: Prevention of cancellation/rescheduling of completed visits.
16. `test_16_clinical_notes_persistence`: Persistence of diagnosis and prescription.
17. `test_17_audit_log_creation`: Verification of append-only audit trail logs.
18. `test_18_invalid_api_inputs`: Validation rejection of past dates and invalid slots.
19. `test_19_authentication_bypass_attempts`: Denial of spoofed role headers on protected routes.
20. `test_20_session_expiration_and_rate_limiting`: Rate-limiting triggers on brute-force attempts.

### 2. Run End-to-End (E2E) Flow Test (8 Steps):
```bash
python tests/test_e2e.py
```

### 3. Run Security Hardening Audit Suite:
```bash
python tests/test_security_audit.py
```

---

## 🚢 Production Deployment

For production deployments, use a production WSGI server such as Gunicorn:
```bash
pip install gunicorn
gunicorn -w 4 -b 0.0.0.0:5000 app:app
```
Ensure that `FLASK_ENV=production` and `SECRET_KEY` are configured in your production environment variables.
