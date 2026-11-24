# Smart Healthcare Appointment & Management System

A robust, enterprise-grade Healthcare Appointment and Clinical Management System built with Python, SQLite, and Flask. The system supports both an **Interactive Console/CLI Menu-Driven Portal** and a **Modern Web Application GUI**, with strict **Role-Based Access Control (RBAC)** across three distinct user roles: **Admin**, **Doctor**, and **Patient**.

---

## 🌟 Feature Checklist & Implementation Mapping

All 10 required features are fully implemented, role-secured, and verified with automated tests:

| # | Feature | CLI Implementation | Web App Implementation | Service & DB Layer |
|---|---------|-------------------|------------------------|--------------------|
| **1** | **Patient Registration** | Role 3 -> Option 1 (`name`, `email`, `phone`, `age`, `gender`) | Modern modal with instant validation and account auto-login | `HealthcareService.register_patient` |
| **2** | **Doctor Management** | Admin Portal -> Option 1 (`name`, `specialization`, `experience`, `contact`) | Admin Console -> "Add New Doctor" Form | `HealthcareService.add_doctor` (Admin-restricted) |
| **3** | **Search Doctor** | Option 4 / Patient Menu Option 1 (by name or specialty) | Real-time live search filter & doctor directory | `HealthcareService.search_doctors` |
| **4** | **Book Appointment** | Patient Menu -> Option 2 (checks doctor availability & slots) | Visual date & slot-picker with live open/booked badges | `HealthcareService.book_appointment` |
| **5** | **View Appointments** | Isolated by logged-in role (Upcoming, Previous, All) | Tabbed filters (Upcoming, History, All) with status badges | `HealthcareService.get_appointments` |
| **6** | **Cancel Appointment** | Self-service cancellation with mandatory reason | One-click cancel button with modal confirmation & reason | `HealthcareService.cancel_appointment` |
| **7** | **Appointment Status** | Scheduled, Completed, Cancelled, Rescheduled with immutability locks | Color-coded status badges & transition handlers | `HealthcareService.update_appointment_status` |
| **8** | **Menu/Role-Based System** | Authenticated portals for Admin (`admin123`), Doctor, and Patient | Role switcher with real session login and data isolation | `authenticate_user` & RBAC headers/payloads |
| **9** | **Input Validation** | Email regex, 10-15 digit phone, positive age, slot conflict prevention | Client & server-side validation + duplicate checks | `validators.py` & conflict checks in SQL |
| **10**| **Appointment History** | Audit log with timestamps, past appointments table | Full audit trail table & past appointment filters | `appointment_history` table & audit query |

---

## 🔒 Role-Based Access Control (RBAC) Guarantees

1. **Patient Boundary:**
   - Can only book appointments for themselves.
   - Can only view their own appointments and consultation history.
   - Can only cancel or reschedule their own visits.
   - Cannot mark appointments as completed or add doctors.
2. **Doctor Boundary:**
   - Can only view and manage appointments assigned to them.
   - Can view patient details and submitted symptoms.
   - Can complete visits by entering clinical **Diagnosis**, **Prescription**, and **Recommendations**.
   - Cannot modify appointments belonging to other doctors.
3. **Admin Boundary:**
   - Hospital-wide master access protected by admin authentication (Default: `admin123`).
   - Can add new doctors, view all patients and doctors, oversee master appointments, and inspect the full system audit trail.

---

## 🔄 Appointment Lifecycle & Immutability Rules

- **Scheduled $\rightarrow$ Completed:** Doctor records clinical notes. Once completed, the record is **permanently locked** against cancellation, rescheduling, or modification.
- **Scheduled $\rightarrow$ Cancelled:** Patient or doctor provides cancellation reason. The appointment slot is **immediately released** for other patients to book. Cancelled visits cannot be cancelled again or rescheduled.
- **Scheduled $\rightarrow$ Rescheduled $\rightarrow$ Scheduled:** Moves visit to a new open date and slot while validating against doctor and patient conflicts.

---

## 🚀 Quick Start Guide

### Option 1: Web Application (Live at http://127.0.0.1:5000)
Run the web application server:
```powershell
python app.py
```
Open **[http://127.0.0.1:5000](http://127.0.0.1:5000)** in your browser:
- **Patient Portal:** Sign in with ID/Email (e.g. ID `1`) or click *"Register as New Patient"*.
- **Doctor Portal:** Sign in by selecting a doctor profile (e.g. *Dr. Sarah Jenkins*).
- **Admin Portal:** Unlock with password `admin123`.

### Option 2: Interactive Console / CLI
Run in terminal:
```powershell
python main.py
```

### Option 3: Automated Unit & Integration Tests
Run test suite:
```powershell
python tests/test_system.py
```

---

## 📊 Database Schema Summary

The database uses SQLite with Foreign Key constraints enabled (`PRAGMA foreign_keys = ON;`):

- **`patients`**: `id`, `name`, `email` (UNIQUE), `phone`, `age`, `gender`, `created_at`
- **`doctors`**: `id`, `name`, `specialization`, `experience`, `contact`, `created_at`
- **`appointments`**: `id`, `patient_id` (FK), `doctor_id` (FK), `appointment_date`, `time_slot`, `status`, `notes` (symptoms), `diagnosis`, `prescription`, `recommendations`, `cancellation_reason`, `created_at`, `updated_at`
- **`appointment_history`**: `id`, `appointment_id` (FK), `previous_status`, `new_status`, `changed_by`, `role`, `reason`, `timestamp`
