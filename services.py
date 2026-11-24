import sqlite3
import os
from datetime import datetime, date
from database import get_connection, DEFAULT_DB_PATH
import validators

DEFAULT_ADMIN_PASSWORD = os.environ.get("HMS_ADMIN_PASSWORD", "admin123")

class HealthcareService:
    def __init__(self, db_path: str = DEFAULT_DB_PATH):
        self.db_path = db_path

    # =========================================================================
    # AUTHENTICATION & ROLE IDENTIFICATION
    # =========================================================================
    def authenticate_user(self, role: str, identifier: str = None, password: str = None) -> dict:
        """Authenticate user based on role and identifier/password."""
        valid_role, role_val = validators.validate_role(role)
        if not valid_role:
            return {"success": False, "error": role_val}

        role_lower = role_val.lower()

        if role_lower == "admin":
            admin_pass = (password or identifier or "").strip()
            if admin_pass == DEFAULT_ADMIN_PASSWORD:
                return {
                    "success": True,
                    "role": "Admin",
                    "user": {"id": 0, "name": "System Administrator", "role": "Admin"},
                    "message": "Admin authentication successful."
                }
            return {"success": False, "error": f"Invalid Admin password (Default: {DEFAULT_ADMIN_PASSWORD})."}

        elif role_lower == "doctor":
            if not identifier or not str(identifier).strip():
                return {"success": False, "error": "Doctor ID or Name/Email is required."}
            ident = str(identifier).strip()
            doctor = None
            if ident.isdigit():
                doctor = self.get_doctor_by_id(int(ident))
            if not doctor:
                doctor = self.get_doctor_by_name_or_email(ident)
            if not doctor:
                return {"success": False, "error": f"Doctor not found matching '{ident}'."}
            return {
                "success": True,
                "role": "Doctor",
                "user": doctor,
                "message": f"Welcome, {doctor['name']}."
            }

        elif role_lower == "patient":
            if not identifier or not str(identifier).strip():
                return {"success": False, "error": "Patient ID or Email is required."}
            ident = str(identifier).strip()
            patient = None
            if ident.isdigit():
                patient = self.get_patient_by_id(int(ident))
            if not patient:
                patient = self.get_patient_by_email(ident)
            if not patient:
                return {"success": False, "error": f"No patient found matching '{ident}'."}
            return {
                "success": True,
                "role": "Patient",
                "user": patient,
                "message": f"Welcome, {patient['name']}."
            }

        return {"success": False, "error": "Unauthorized role attempting an operation."}

    # =========================================================================
    # 1. PATIENT MANAGEMENT & REGISTRATION
    # =========================================================================
    def register_patient(self, name: str, email: str, phone: str, age, gender: str) -> dict:
        """Register a patient with input validation and uniqueness check."""
        valid_name, name_val = validators.validate_name(name)
        if not valid_name:
            return {"success": False, "error": name_val}

        valid_email, email_val = validators.validate_email(email)
        if not valid_email:
            return {"success": False, "error": email_val}

        valid_phone, phone_val = validators.validate_phone(phone)
        if not valid_phone:
            return {"success": False, "error": phone_val}

        valid_age, age_val = validators.validate_age(age)
        if not valid_age:
            return {"success": False, "error": age_val}

        valid_gender, gender_val = validators.validate_gender(gender)
        if not valid_gender:
            return {"success": False, "error": gender_val}

        now = datetime.now().isoformat()
        try:
            with get_connection(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO patients (name, email, phone, age, gender, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (name_val, email_val, phone_val, age_val, gender_val, now))
                patient_id = cursor.lastrowid
                conn.commit()
                return {
                    "success": True,
                    "patient_id": patient_id,
                    "patient": {
                        "id": patient_id,
                        "name": name_val,
                        "email": email_val,
                        "phone": phone_val,
                        "age": age_val,
                        "gender": gender_val
                    },
                    "message": f"Patient '{name_val}' registered successfully with ID: {patient_id}."
                }
        except sqlite3.IntegrityError:
            return {"success": False, "error": f"A patient with email '{email_val}' already exists."}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_patient_by_id(self, patient_id: int):
        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM patients WHERE id = ?", (patient_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def get_patient_by_email(self, email: str):
        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM patients WHERE LOWER(email) = LOWER(?)", (email.strip(),))
            row = cursor.fetchone()
            return dict(row) if row else None

    def list_patients(self) -> list:
        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM patients ORDER BY id ASC")
            return [dict(row) for row in cursor.fetchall()]

    # =========================================================================
    # 2. DOCTOR MANAGEMENT
    # =========================================================================
    def add_doctor(self, name: str, specialization: str, experience, contact: str, requester_role: str = "Admin") -> dict:
        """Add a doctor with details and input validation. Strictly restricted to Admin."""
        if not requester_role or requester_role.lower() != "admin":
            return {"success": False, "error": "Unauthorized: Only administrators can add doctors."}

        valid_name, name_val = validators.validate_name(name)
        if not valid_name:
            return {"success": False, "error": name_val}

        if not specialization or not specialization.strip():
            return {"success": False, "error": "Specialization cannot be empty."}
        spec_val = specialization.strip().title()

        valid_exp, exp_val = validators.validate_experience(experience)
        if not valid_exp:
            return {"success": False, "error": exp_val}

        if not contact or not contact.strip():
            return {"success": False, "error": "Contact information cannot be empty."}
        contact_val = contact.strip()

        now = datetime.now().isoformat()
        try:
            with get_connection(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO doctors (name, specialization, experience, contact, created_at)
                    VALUES (?, ?, ?, ?, ?)
                """, (name_val, spec_val, exp_val, contact_val, now))
                doctor_id = cursor.lastrowid
                conn.commit()
                return {
                    "success": True,
                    "doctor_id": doctor_id,
                    "message": f"Doctor '{name_val}' ({spec_val}) added successfully with ID: {doctor_id}."
                }
        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_doctor_by_id(self, doctor_id: int):
        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM doctors WHERE id = ?", (doctor_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def get_doctor_by_name_or_email(self, query: str):
        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM doctors 
                WHERE LOWER(name) = LOWER(?) OR LOWER(contact) = LOWER(?)
            """, (query.strip(), query.strip()))
            row = cursor.fetchone()
            return dict(row) if row else None

    def list_doctors(self) -> list:
        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM doctors ORDER BY id ASC")
            return [dict(row) for row in cursor.fetchall()]

    # =========================================================================
    # 3. SEARCH DOCTOR & AVAILABILITY
    # =========================================================================
    def search_doctors(self, query: str) -> list:
        """Search doctors by name or specialization (case-insensitive substring match)."""
        if not query or not query.strip():
            return self.list_doctors()
        q = f"%{query.strip().lower()}%"
        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM doctors 
                WHERE LOWER(name) LIKE ? OR LOWER(specialization) LIKE ?
                ORDER BY name ASC
            """, (q, q))
            return [dict(row) for row in cursor.fetchall()]

    def get_available_slots(self, doctor_id: int, appointment_date: str) -> list:
        """Get list of available time slots for a given doctor and date."""
        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT time_slot FROM appointments
                WHERE doctor_id = ? AND appointment_date = ? AND status != 'Cancelled'
            """, (doctor_id, appointment_date))
            booked_slots = {row["time_slot"].upper() for row in cursor.fetchall()}
            
            slots = []
            for slot in validators.TIME_SLOTS:
                slots.append({
                    "slot": slot,
                    "available": slot.upper() not in booked_slots
                })
            return slots

    # =========================================================================
    # 4. BOOK APPOINTMENT (With Input Validation & Duplicate Booking Prevention)
    # =========================================================================
    def book_appointment(self, patient_id: int, doctor_id: int, appointment_date: str, time_slot: str,
                         notes: str = "", booked_by: str = "Patient", requester_id: int = None,
                         requester_role: str = "Patient") -> dict:
        """
        Book an appointment with an available doctor.
        Enforces role-based checks, past date prevention, and duplicate booking prevention.
        """
        # Role check: Patient can only book for themselves
        if requester_role:
            r_role = requester_role.lower()
            if r_role == "patient" and requester_id is not None and int(requester_id) != int(patient_id):
                return {"success": False, "error": "Unauthorized: Patients can only book appointments for themselves."}
            elif r_role == "doctor":
                return {"success": False, "error": "Unauthorized: Doctors cannot book patient appointments."}
            elif r_role not in ["patient", "admin"]:
                return {"success": False, "error": "Unauthorized role attempting an operation."}

        # Validate patient exists
        patient = self.get_patient_by_id(patient_id)
        if not patient:
            return {"success": False, "error": f"Patient ID {patient_id} does not exist."}

        # Validate doctor exists
        doctor = self.get_doctor_by_id(doctor_id)
        if not doctor:
            return {"success": False, "error": f"Doctor ID {doctor_id} does not exist."}

        # Validate date (cannot be in past)
        valid_date, date_val = validators.validate_date(appointment_date, allow_past=False)
        if not valid_date:
            return {"success": False, "error": date_val}

        # Validate time slot
        valid_slot, slot_val = validators.validate_time_slot(time_slot)
        if not valid_slot:
            return {"success": False, "error": slot_val}

        now = datetime.now().isoformat()
        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()

            # Check 1: Prevent duplicate booking for the SAME DOCTOR and TIME SLOT
            cursor.execute("""
                SELECT id FROM appointments
                WHERE doctor_id = ? AND appointment_date = ? AND time_slot = ? AND status != 'Cancelled'
            """, (doctor_id, date_val, slot_val))
            if cursor.fetchone():
                return {
                    "success": False,
                    "error": f"Conflict: {doctor['name']} is already booked on {date_val} at {slot_val}. Please select another time slot or date."
                }

            # Check 2: Prevent patient from booking two different appointments at the same date and time slot
            cursor.execute("""
                SELECT id FROM appointments
                WHERE patient_id = ? AND appointment_date = ? AND time_slot = ? AND status != 'Cancelled'
            """, (patient_id, date_val, slot_val))
            if cursor.fetchone():
                return {
                    "success": False,
                    "error": f"Conflict: Patient {patient['name']} already has an active appointment on {date_val} at {slot_val}."
                }

            # Insert appointment with status Scheduled
            cursor.execute("""
                INSERT INTO appointments (patient_id, doctor_id, appointment_date, time_slot, status, notes, created_at, updated_at)
                VALUES (?, ?, ?, ?, 'Scheduled', ?, ?, ?)
            """, (patient_id, doctor_id, date_val, slot_val, notes.strip(), now, now))
            appointment_id = cursor.lastrowid

            # Add to appointment history audit log
            cursor.execute("""
                INSERT INTO appointment_history (appointment_id, previous_status, new_status, changed_by, role, reason, timestamp)
                VALUES (?, NULL, 'Scheduled', ?, ?, 'Initial appointment booking created', ?)
            """, (appointment_id, booked_by, requester_role or "Patient", now))

            conn.commit()
            return {
                "success": True,
                "appointment_id": appointment_id,
                "message": f"Appointment booked successfully with {doctor['name']} on {date_val} at {slot_val}."
            }

    # =========================================================================
    # 5. VIEW APPOINTMENTS (Role-Separated & Filtered)
    # =========================================================================
    def get_appointments(self, patient_id: int = None, doctor_id: int = None, status: str = None,
                         timeline: str = None, requester_id: int = None, requester_role: str = None) -> list:
        """
        Display upcoming and previous appointments for patients and doctors.
        Enforces role boundary: Patients only see their own, Doctors only see their own.
        """
        # Strict role boundary enforcement
        if requester_role:
            r_role = requester_role.lower()
            if r_role == "patient":
                if requester_id is None:
                    return []
                patient_id = int(requester_id)
            elif r_role == "doctor":
                if requester_id is None:
                    return []
                doctor_id = int(requester_id)

        today = date.today().strftime("%Y-%m-%d")
        query = """
            SELECT 
                a.id, a.patient_id, a.doctor_id, a.appointment_date, a.time_slot,
                a.status, a.notes, a.diagnosis, a.prescription, a.recommendations, a.cancellation_reason,
                a.created_at, a.updated_at,
                p.name AS patient_name, p.email AS patient_email, p.phone AS patient_phone, p.age AS patient_age, p.gender AS patient_gender,
                d.name AS doctor_name, d.specialization AS doctor_specialization, d.contact AS doctor_contact
            FROM appointments a
            JOIN patients p ON a.patient_id = p.id
            JOIN doctors d ON a.doctor_id = d.id
            WHERE 1=1
        """
        params = []

        if patient_id:
            query += " AND a.patient_id = ?"
            params.append(patient_id)

        if doctor_id:
            query += " AND a.doctor_id = ?"
            params.append(doctor_id)

        if status:
            query += " AND a.status = ?"
            params.append(status)

        if timeline == "upcoming":
            query += " AND (a.appointment_date >= ? AND a.status IN ('Scheduled', 'Rescheduled'))"
            params.append(today)
            query += " ORDER BY a.appointment_date ASC, a.time_slot ASC"
        elif timeline == "previous":
            query += " AND (a.appointment_date < ? OR a.status IN ('Completed', 'Cancelled'))"
            params.append(today)
            query += " ORDER BY a.appointment_date DESC, a.time_slot DESC"
        else:
            query += " ORDER BY a.appointment_date DESC, a.time_slot DESC"

        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            return [dict(row) for row in cursor.fetchall()]

    def get_appointment_by_id(self, appointment_id: int):
        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT 
                    a.id, a.patient_id, a.doctor_id, a.appointment_date, a.time_slot,
                    a.status, a.notes, a.diagnosis, a.prescription, a.recommendations, a.cancellation_reason,
                    a.created_at, a.updated_at,
                    p.name AS patient_name, p.email AS patient_email, p.phone AS patient_phone, p.age AS patient_age, p.gender AS patient_gender,
                    d.name AS doctor_name, d.specialization AS doctor_specialization, d.contact AS doctor_contact
                FROM appointments a
                JOIN patients p ON a.patient_id = p.id
                JOIN doctors d ON a.doctor_id = d.id
                WHERE a.id = ?
            """, (appointment_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    # =========================================================================
    # 6. CANCEL APPOINTMENT
    # =========================================================================
    def cancel_appointment(self, appointment_id: int, reason: str = "User cancelled appointment",
                           cancelled_by: str = "Patient", requester_id: int = None,
                           requester_role: str = "Patient") -> dict:
        """
        Cancel an existing appointment.
        Locks completed appointments from cancellation and prevents cancelling an already cancelled visit.
        Enforces role ownership.
        """
        appt = self.get_appointment_by_id(appointment_id)
        if not appt:
            return {"success": False, "error": f"Appointment ID {appointment_id} not found."}

        # Status locks
        if appt["status"] == "Cancelled":
            return {"success": False, "error": "Appointment is already cancelled."}

        if appt["status"] == "Completed":
            return {"success": False, "error": "Cannot cancel an appointment that has already been completed."}

        # Role ownership checks
        if not requester_role:
            return {"success": False, "error": "Unauthorized role attempting an operation."}

        r_role = requester_role.lower()
        if r_role == "patient":
            if requester_id is None or int(requester_id) != int(appt["patient_id"]):
                return {"success": False, "error": "Unauthorized: Patients can only cancel their own appointments."}
        elif r_role == "doctor":
            if requester_id is None or int(requester_id) != int(appt["doctor_id"]):
                return {"success": False, "error": "Unauthorized: Doctors can only cancel appointments assigned to them."}
        elif r_role != "admin":
            return {"success": False, "error": "Unauthorized role attempting an operation."}

        clean_reason = reason.strip() if reason and reason.strip() else "Cancelled by user"
        now = datetime.now().isoformat()
        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE appointments
                SET status = 'Cancelled', cancellation_reason = ?, updated_at = ?
                WHERE id = ?
            """, (clean_reason, now, appointment_id))

            cursor.execute("""
                INSERT INTO appointment_history (appointment_id, previous_status, new_status, changed_by, role, reason, timestamp)
                VALUES (?, ?, 'Cancelled', ?, ?, ?, ?)
            """, (appointment_id, appt["status"], cancelled_by, requester_role or "Patient", clean_reason, now))

            conn.commit()
            return {"success": True, "message": f"Appointment #{appointment_id} has been successfully cancelled."}

    # =========================================================================
    # 7. RESCHEDULE APPOINTMENT
    # =========================================================================
    def reschedule_appointment(self, appointment_id: int, new_date: str, new_time_slot: str,
                               reason: str = "Rescheduled by user", changed_by: str = "User",
                               requester_id: int = None, requester_role: str = "Patient") -> dict:
        """
        Reschedule an appointment.
        Locks completed and cancelled visits from rescheduling.
        Validates doctor and patient duplicate conflicts at new date/slot.
        """
        appt = self.get_appointment_by_id(appointment_id)
        if not appt:
            return {"success": False, "error": f"Appointment ID {appointment_id} not found."}

        # Status locks
        if appt["status"] == "Completed":
            return {"success": False, "error": "Completed appointments cannot be altered or modified."}

        if appt["status"] == "Cancelled":
            return {"success": False, "error": "Cannot reschedule an appointment that has already been cancelled."}

        # Role ownership checks
        if not requester_role:
            return {"success": False, "error": "Unauthorized role attempting an operation."}

        r_role = requester_role.lower()
        if r_role == "patient":
            if requester_id is None or int(requester_id) != int(appt["patient_id"]):
                return {"success": False, "error": "Unauthorized: Patients can only reschedule their own appointments."}
        elif r_role == "doctor":
            if requester_id is None or int(requester_id) != int(appt["doctor_id"]):
                return {"success": False, "error": "Unauthorized: Doctors can only reschedule appointments assigned to them."}
        elif r_role != "admin":
            return {"success": False, "error": "Unauthorized role attempting an operation."}

        # Validate date (cannot be in past)
        valid_date, date_val = validators.validate_date(new_date, allow_past=False)
        if not valid_date:
            return {"success": False, "error": date_val}

        # Validate time slot
        valid_slot, slot_val = validators.validate_time_slot(new_time_slot)
        if not valid_slot:
            return {"success": False, "error": slot_val}

        now = datetime.now().isoformat()
        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()

            # Check conflict for doctor at new slot
            cursor.execute("""
                SELECT id FROM appointments
                WHERE doctor_id = ? AND appointment_date = ? AND time_slot = ? AND status != 'Cancelled' AND id != ?
            """, (appt["doctor_id"], date_val, slot_val, appointment_id))
            if cursor.fetchone():
                return {"success": False, "error": f"Conflict: Doctor is already booked on {date_val} at {slot_val}."}

            # Check conflict for patient at new slot
            cursor.execute("""
                SELECT id FROM appointments
                WHERE patient_id = ? AND appointment_date = ? AND time_slot = ? AND status != 'Cancelled' AND id != ?
            """, (appt["patient_id"], date_val, slot_val, appointment_id))
            if cursor.fetchone():
                return {"success": False, "error": f"Conflict: Patient already has an appointment on {date_val} at {slot_val}."}

            cursor.execute("""
                UPDATE appointments
                SET status = 'Rescheduled', appointment_date = ?, time_slot = ?, updated_at = ?
                WHERE id = ?
            """, (date_val, slot_val, now, appointment_id))

            cursor.execute("""
                INSERT INTO appointment_history (appointment_id, previous_status, new_status, changed_by, role, reason, timestamp)
                VALUES (?, ?, 'Rescheduled', ?, ?, ?, ?)
            """, (appointment_id, appt["status"], changed_by, requester_role or "User", reason or "Appointment rescheduled", now))

            conn.commit()
            return {
                "success": True,
                "message": f"Appointment #{appointment_id} rescheduled successfully to {date_val} at {slot_val}."
            }

    # =========================================================================
    # 8. COMPLETE APPOINTMENT (Clinical Notes: Diagnosis, Prescription, Advice)
    # =========================================================================
    def complete_appointment(self, appointment_id: int, diagnosis: str, prescription: str = "",
                             recommendations: str = "", changed_by: str = "Doctor",
                             requester_id: int = None, requester_role: str = "Doctor") -> dict:
        """
        Mark appointment as Completed and record clinical notes.
        Only assigned Doctor or Admin can complete an appointment.
        Locks appointment from future cancellation or rescheduling.
        """
        appt = self.get_appointment_by_id(appointment_id)
        if not appt:
            return {"success": False, "error": f"Appointment ID {appointment_id} not found."}

        # Status locks
        if appt["status"] == "Completed":
            return {"success": False, "error": "Appointment is already marked as completed."}

        if appt["status"] == "Cancelled":
            return {"success": False, "error": "Cannot complete an appointment that has been cancelled."}

        # Role authorization
        if not requester_role:
            return {"success": False, "error": "Unauthorized role attempting an operation."}

        r_role = requester_role.lower()
        if r_role == "patient":
            return {"success": False, "error": "Unauthorized: Patients cannot mark appointments as completed."}
        elif r_role == "doctor":
            if requester_id is None or int(requester_id) != int(appt["doctor_id"]):
                return {"success": False, "error": "Unauthorized: Doctors can only complete appointments assigned to them."}
        elif r_role != "admin":
            return {"success": False, "error": "Unauthorized role attempting an operation."}

        # Validate clinical diagnosis
        if not diagnosis or not diagnosis.strip():
            return {"success": False, "error": "Diagnosis is required to complete an appointment."}

        diag_val = diagnosis.strip()
        rx_val = prescription.strip() if prescription else ""
        rec_val = recommendations.strip() if recommendations else ""
        now = datetime.now().isoformat()

        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE appointments
                SET status = 'Completed', diagnosis = ?, prescription = ?, recommendations = ?, updated_at = ?
                WHERE id = ?
            """, (diag_val, rx_val, rec_val, now, appointment_id))

            summary_reason = f"Diagnosis: {diag_val}"
            if rx_val:
                summary_reason += f" | Rx: {rx_val}"

            cursor.execute("""
                INSERT INTO appointment_history (appointment_id, previous_status, new_status, changed_by, role, reason, timestamp)
                VALUES (?, ?, 'Completed', ?, ?, ?, ?)
            """, (appointment_id, appt["status"], changed_by, requester_role or "Doctor", summary_reason, now))

            conn.commit()
            return {
                "success": True,
                "message": f"Appointment #{appointment_id} marked as Completed with clinical consultation notes recorded."
            }

    # =========================================================================
    # 9. GENERAL STATUS UPDATE (Adapter for flexible transitions)
    # =========================================================================
    def update_appointment_status(self, appointment_id: int, new_status: str, changed_by: str,
                                 reason: str = "", new_date: str = None, new_time_slot: str = None,
                                 diagnosis: str = "", prescription: str = "", recommendations: str = "",
                                 requester_id: int = None, requester_role: str = None) -> dict:
        """Unified status update dispatcher enforcing validations and locks."""
        if new_status not in validators.VALID_STATUSES:
            return {"success": False, "error": f"Invalid status. Must be one of: {', '.join(validators.VALID_STATUSES)}"}

        if new_status == "Cancelled":
            return self.cancel_appointment(
                appointment_id=appointment_id,
                reason=reason,
                cancelled_by=changed_by,
                requester_id=requester_id,
                requester_role=requester_role
            )
        elif new_status == "Rescheduled":
            return self.reschedule_appointment(
                appointment_id=appointment_id,
                new_date=new_date,
                new_time_slot=new_time_slot,
                reason=reason,
                changed_by=changed_by,
                requester_id=requester_id,
                requester_role=requester_role
            )
        elif new_status == "Completed":
            return self.complete_appointment(
                appointment_id=appointment_id,
                diagnosis=diagnosis or reason or "Consultation Completed",
                prescription=prescription,
                recommendations=recommendations,
                changed_by=changed_by,
                requester_id=requester_id,
                requester_role=requester_role or "Doctor"
            )
        elif new_status == "Scheduled":
            appt = self.get_appointment_by_id(appointment_id)
            if not appt:
                return {"success": False, "error": f"Appointment ID {appointment_id} not found."}
            if appt["status"] == "Completed":
                return {"success": False, "error": "Completed appointments cannot be altered or modified."}
            now = datetime.now().isoformat()
            with get_connection(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("UPDATE appointments SET status = 'Scheduled', updated_at = ? WHERE id = ?", (now, appointment_id))
                cursor.execute("""
                    INSERT INTO appointment_history (appointment_id, previous_status, new_status, changed_by, role, reason, timestamp)
                    VALUES (?, ?, 'Scheduled', ?, ?, ?, ?)
                """, (appointment_id, appt["status"], changed_by, requester_role or "System", reason or "Status reset to Scheduled", now))
                conn.commit()
                return {"success": True, "message": f"Appointment #{appointment_id} status updated to Scheduled."}

        return {"success": False, "error": f"Unhandled status transition to {new_status}."}

    # =========================================================================
    # 10. APPOINTMENT HISTORY & AUDIT LOGS
    # =========================================================================
    def get_appointment_history_logs(self, appointment_id: int = None, patient_id: int = None,
                                     doctor_id: int = None, requester_id: int = None,
                                     requester_role: str = None) -> list:
        """
        Retrieve timeline history of status changes with role isolation.
        Patients only see their own history, Doctors only see their own.
        """
        if requester_role:
            r_role = requester_role.lower()
            if r_role == "patient":
                if requester_id is None:
                    return []
                patient_id = int(requester_id)
            elif r_role == "doctor":
                if requester_id is None:
                    return []
                doctor_id = int(requester_id)

        query = """
            SELECT h.id, h.appointment_id, h.previous_status, h.new_status, h.changed_by, h.role, h.reason, h.timestamp,
                   p.name AS patient_name, d.name AS doctor_name, a.appointment_date, a.time_slot,
                   a.notes AS visit_reason, a.diagnosis, a.prescription, a.recommendations, a.cancellation_reason
            FROM appointment_history h
            JOIN appointments a ON h.appointment_id = a.id
            JOIN patients p ON a.patient_id = p.id
            JOIN doctors d ON a.doctor_id = d.id
            WHERE 1=1
        """
        params = []
        if appointment_id:
            query += " AND h.appointment_id = ?"
            params.append(appointment_id)
        if patient_id:
            query += " AND a.patient_id = ?"
            params.append(patient_id)
        if doctor_id:
            query += " AND a.doctor_id = ?"
            params.append(doctor_id)

        query += " ORDER BY h.timestamp DESC, h.id DESC"

        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            return [dict(row) for row in cursor.fetchall()]

    def get_past_appointment_records(self, patient_id: int = None, doctor_id: int = None,
                                     requester_id: int = None, requester_role: str = None) -> list:
        """
        Retrieve Completed and Cancelled appointments preserving clinical notes and reasons.
        """
        if requester_role:
            r_role = requester_role.lower()
            if r_role == "patient":
                if requester_id is None:
                    return []
                patient_id = int(requester_id)
            elif r_role == "doctor":
                if requester_id is None:
                    return []
                doctor_id = int(requester_id)

        query = """
            SELECT 
                a.id, a.patient_id, a.doctor_id, a.appointment_date, a.time_slot,
                a.status, a.notes AS visit_reason, a.diagnosis, a.prescription, a.recommendations, a.cancellation_reason,
                a.created_at, a.updated_at,
                p.name AS patient_name, p.email AS patient_email, p.phone AS patient_phone,
                d.name AS doctor_name, d.specialization AS doctor_specialization, d.contact AS doctor_contact
            FROM appointments a
            JOIN patients p ON a.patient_id = p.id
            JOIN doctors d ON a.doctor_id = d.id
            WHERE a.status IN ('Completed', 'Cancelled')
        """
        params = []
        if patient_id:
            query += " AND a.patient_id = ?"
            params.append(patient_id)
        if doctor_id:
            query += " AND a.doctor_id = ?"
            params.append(doctor_id)
        query += " ORDER BY a.appointment_date DESC, a.time_slot DESC"

        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            return [dict(row) for row in cursor.fetchall()]

    def get_system_summary(self) -> dict:
        """Summary statistics for hospital overview."""
        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) AS total_patients FROM patients")
            patients = cursor.fetchone()["total_patients"]
            cursor.execute("SELECT COUNT(*) AS total_doctors FROM doctors")
            doctors = cursor.fetchone()["total_doctors"]
            cursor.execute("SELECT COUNT(*) AS total_appointments FROM appointments")
            appointments = cursor.fetchone()["total_appointments"]
            cursor.execute("SELECT COUNT(*) AS scheduled FROM appointments WHERE status = 'Scheduled'")
            scheduled = cursor.fetchone()["scheduled"]
            cursor.execute("SELECT COUNT(*) AS completed FROM appointments WHERE status = 'Completed'")
            completed = cursor.fetchone()["completed"]
            cursor.execute("SELECT COUNT(*) AS cancelled FROM appointments WHERE status = 'Cancelled'")
            cancelled = cursor.fetchone()["cancelled"]
            cursor.execute("SELECT COUNT(*) AS rescheduled FROM appointments WHERE status = 'Rescheduled'")
            rescheduled = cursor.fetchone()["rescheduled"]
            return {
                "patients": patients,
                "doctors": doctors,
                "appointments": appointments,
                "scheduled": scheduled,
                "completed": completed,
                "cancelled": cancelled,
                "rescheduled": rescheduled
            }
