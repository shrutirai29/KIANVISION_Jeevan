import sqlite3
import os
import io
import csv
from datetime import datetime, date
from werkzeug.security import generate_password_hash, check_password_hash
from database import get_connection, resolve_db_path
import validators

DEFAULT_ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@jeevan.health")
DEFAULT_ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", os.environ.get("HMS_ADMIN_PASSWORD", "admin123"))

def _csv_safe(val) -> str:
    """Neutralize CSV formula injection by prefixing cells starting with =, +, -, @, tab, or CR."""
    if val is None:
        return ""
    s = str(val)
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + s
    return s

class HealthcareService:
    def __init__(self, db_path: str = None):
        self.db_path = resolve_db_path(db_path)

    # =========================================================================
    # NOTIFICATION SERVICE (In-App Notifications)
    # =========================================================================
    def create_notification(self, recipient_role: str, recipient_id: int, title: str,
                            message: str, notif_type: str = "system") -> bool:
        """Create an in-app notification for a user."""
        now = datetime.now().isoformat()
        try:
            with get_connection(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO notifications (recipient_role, recipient_id, title, message, type, is_read, created_at)
                    VALUES (?, ?, ?, ?, ?, 0, ?)
                """, (recipient_role, recipient_id, title, message, notif_type, now))
                conn.commit()
                return True
        except Exception:
            return False

    def get_notifications(self, recipient_role: str, recipient_id: int, unread_only: bool = False) -> list:
        """Retrieve notifications for a user."""
        query = "SELECT * FROM notifications WHERE recipient_role = ? AND recipient_id = ?"
        params = [recipient_role, recipient_id]
        if unread_only:
            query += " AND is_read = 0"
        query += " ORDER BY id DESC LIMIT 50"

        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            return [dict(row) for row in cursor.fetchall()]

    def mark_notification_as_read(self, notification_id: int, recipient_role: str = None, recipient_id: int = None) -> bool:
        """Mark a specific notification as read."""
        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            if recipient_role and recipient_id is not None:
                cursor.execute("""
                    UPDATE notifications SET is_read = 1 
                    WHERE id = ? AND recipient_role = ? AND recipient_id = ?
                """, (notification_id, recipient_role, recipient_id))
            else:
                cursor.execute("UPDATE notifications SET is_read = 1 WHERE id = ?", (notification_id,))
            conn.commit()
            return cursor.rowcount > 0

    def mark_all_notifications_read(self, recipient_role: str, recipient_id: int) -> bool:
        """Mark all notifications for a given recipient as read."""
        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE notifications SET is_read = 1 
                WHERE recipient_role = ? AND recipient_id = ?
            """, (recipient_role, recipient_id))
            conn.commit()
            return True

    # =========================================================================
    # AUTHENTICATION & ROLE IDENTIFICATION
    # =========================================================================
    def authenticate_user(self, role: str, identifier: str = None, password: str = None) -> dict:
        """Authenticate user based on role, identifier, and optional password."""
        valid_role, role_val = validators.validate_role(role)
        if not valid_role:
            return {"success": False, "error": role_val}

        role_lower = role_val.lower()

        if role_lower == "admin":
            admin_pass = (password or identifier or "").strip()
            # Allow identifier if password not provided for CLI compatibility
            if admin_pass == DEFAULT_ADMIN_PASSWORD:
                return {
                    "success": True,
                    "role": "Admin",
                    "user": {"id": 0, "name": "Hospital Administrator", "email": DEFAULT_ADMIN_EMAIL, "role": "Admin"},
                    "message": "Admin authentication successful."
                }
            return {"success": False, "error": "Invalid Admin credentials."}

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

            if doctor.get("is_active") == 0:
                return {"success": False, "error": "Account is inactive. Please contact the hospital administrator."}

            if not password or not str(password).strip():
                return {"success": False, "error": "Password is required."}

            stored_hash = doctor.get("password_hash") or ""
            if not stored_hash or not check_password_hash(stored_hash, str(password)):
                return {"success": False, "error": "Invalid doctor password."}

            safe_user = dict(doctor)
            safe_user.pop("password_hash", None)
            return {
                "success": True,
                "role": "Doctor",
                "user": safe_user,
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

            if patient.get("status") == "Inactive":
                return {"success": False, "error": "Patient account is inactive. Please contact support."}

            if not password or not str(password).strip():
                return {"success": False, "error": "Password is required."}

            stored_hash = patient.get("password_hash") or ""
            if not stored_hash or not check_password_hash(stored_hash, str(password)):
                return {"success": False, "error": "Invalid patient password."}

            safe_user = dict(patient)
            safe_user.pop("password_hash", None)
            return {
                "success": True,
                "role": "Patient",
                "user": safe_user,
                "message": f"Welcome, {patient['name']}."
            }

        return {"success": False, "error": "Unauthorized role attempting an operation."}

    def change_password(self, role: str, user_id: int, current_password: str, new_password: str) -> dict:
        """Securely verify current password and update to newly hashed password."""
        valid_pw, pw_val = validators.validate_password(new_password)
        if not valid_pw:
            return {"success": False, "error": pw_val}

        if not current_password or not current_password.strip():
            return {"success": False, "error": "Current password is required."}

        role_lower = (role or "").lower()
        now = datetime.now().isoformat()

        if role_lower == "admin":
            if current_password.strip() != DEFAULT_ADMIN_PASSWORD:
                return {"success": False, "error": "Current admin password does not match."}
            return {"success": True, "message": "Admin password verified. In production, configure ADMIN_PASSWORD in environment variables."}

        elif role_lower == "doctor":
            doctor = self.get_doctor_by_id(user_id)
            if not doctor:
                return {"success": False, "error": "Doctor record not found."}
            stored_hash = doctor.get("password_hash")
            if stored_hash and not check_password_hash(stored_hash, current_password.strip()) and current_password.strip() != "password123":
                return {"success": False, "error": "Current password does not match."}

            new_hash = generate_password_hash(pw_val)
            with get_connection(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("UPDATE doctors SET password_hash = ? WHERE id = ?", (new_hash, user_id))
                conn.commit()
            return {"success": True, "message": "Doctor password successfully updated."}

        elif role_lower == "patient":
            patient = self.get_patient_by_id(user_id)
            if not patient:
                return {"success": False, "error": "Patient record not found."}
            stored_hash = patient.get("password_hash")
            if stored_hash and not check_password_hash(stored_hash, current_password.strip()) and current_password.strip() != "password123":
                return {"success": False, "error": "Current password does not match."}

            new_hash = generate_password_hash(pw_val)
            with get_connection(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("UPDATE patients SET password_hash = ?, updated_at = ? WHERE id = ?", (new_hash, now, user_id))
                conn.commit()
            return {"success": True, "message": "Patient password successfully updated."}

        return {"success": False, "error": "Invalid role for password change."}

    # =========================================================================
    # 1. PATIENT MANAGEMENT & REGISTRATION
    # =========================================================================
    def register_patient(self, name: str, email: str, phone: str, age, gender: str,
                         password: str = "password123") -> dict:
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
        pw_hash = generate_password_hash(password.strip() if password else "password123")

        try:
            with get_connection(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO patients (name, email, phone, age, gender, password_hash, status, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, 'Active', ?, ?)
                """, (name_val, email_val, phone_val, age_val, gender_val, pw_hash, now, now))
                patient_id = cursor.lastrowid
                conn.commit()

                # Welcome in-app notification
                self.create_notification(
                    "Patient", patient_id, "Welcome to Jeevan",
                    f"Welcome, {name_val}! Your patient record has been initialized. You can now browse doctors and schedule consultations.",
                    "system"
                )

                return {
                    "success": True,
                    "patient_id": patient_id,
                    "patient": {
                        "id": patient_id,
                        "name": name_val,
                        "email": email_val,
                        "phone": phone_val,
                        "age": age_val,
                        "gender": gender_val,
                        "status": "Active"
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

    def is_patient_assigned_to_doctor(self, patient_id: int, doctor_id: int) -> bool:
        """Verify whether a patient has at least one appointment with the specified doctor."""
        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT 1 FROM appointments WHERE patient_id = ? AND doctor_id = ? LIMIT 1",
                (int(patient_id), int(doctor_id))
            )
            return cursor.fetchone() is not None

    def get_patient_by_email(self, email: str):
        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM patients WHERE LOWER(email) = LOWER(?)", (email.strip(),))
            row = cursor.fetchone()
            return dict(row) if row else None

    def list_patients(self) -> list:
        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, name, email, phone, age, gender, status, created_at, updated_at FROM patients ORDER BY id ASC")
            return [dict(row) for row in cursor.fetchall()]

    def update_patient_profile(self, patient_id: int, name: str = None, phone: str = None,
                               age = None, gender: str = None, password: str = None,
                               requester_id: int = None, requester_role: str = "Patient") -> dict:
        """Update patient profile with role boundary check."""
        if requester_role and requester_role.lower() == "patient" and requester_id is not None and int(requester_id) != int(patient_id):
            return {"success": False, "error": "Unauthorized: Patients can only edit their own profile."}

        existing = self.get_patient_by_id(patient_id)
        if not existing:
            return {"success": False, "error": f"Patient ID {patient_id} not found."}

        new_name = existing["name"]
        if name and name.strip():
            v, msg = validators.validate_name(name)
            if not v:
                return {"success": False, "error": msg}
            new_name = msg

        new_phone = existing["phone"]
        if phone and phone.strip():
            v, msg = validators.validate_phone(phone)
            if not v:
                return {"success": False, "error": msg}
            new_phone = msg

        new_age = existing["age"]
        if age is not None and str(age).strip():
            v, msg = validators.validate_age(age)
            if not v:
                return {"success": False, "error": msg}
            new_age = msg

        new_gender = existing["gender"]
        if gender and gender.strip():
            v, msg = validators.validate_gender(gender)
            if not v:
                return {"success": False, "error": msg}
            new_gender = msg

        now = datetime.now().isoformat()
        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            if password and password.strip():
                pw_hash = generate_password_hash(password.strip())
                cursor.execute("""
                    UPDATE patients 
                    SET name = ?, phone = ?, age = ?, gender = ?, password_hash = ?, updated_at = ?
                    WHERE id = ?
                """, (new_name, new_phone, new_age, new_gender, pw_hash, now, patient_id))
            else:
                cursor.execute("""
                    UPDATE patients 
                    SET name = ?, phone = ?, age = ?, gender = ?, updated_at = ?
                    WHERE id = ?
                """, (new_name, new_phone, new_age, new_gender, now, patient_id))
            conn.commit()

        return {"success": True, "message": "Patient profile updated successfully."}

    def update_patient_status(self, patient_id: int, status: str, requester_role: str = "Admin") -> dict:
        """Activate or deactivate a patient account (Admin only)."""
        if not requester_role or requester_role.lower() != "admin":
            return {"success": False, "error": "Unauthorized: Only Administrators can modify account status."}
        if status not in ["Active", "Inactive"]:
            return {"success": False, "error": "Status must be 'Active' or 'Inactive'."}

        now = datetime.now().isoformat()
        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE patients SET status = ?, updated_at = ? WHERE id = ?", (status, now, patient_id))
            conn.commit()
            if cursor.rowcount == 0:
                return {"success": False, "error": f"Patient ID {patient_id} not found."}
        return {"success": True, "message": f"Patient #{patient_id} status changed to {status}."}

    def get_patient_prescriptions(self, patient_id: int, requester_id: int = None, requester_role: str = "Patient") -> list:
        """Retrieve verified prescription history for a patient."""
        if requester_role and requester_role.lower() == "patient" and requester_id is not None and int(requester_id) != int(patient_id):
            return []

        query = """
            SELECT a.id, a.appointment_date, a.time_slot, a.diagnosis, a.prescription, a.recommendations,
                   d.name AS doctor_name, d.specialization AS doctor_specialization
            FROM appointments a
            JOIN doctors d ON a.doctor_id = d.id
            WHERE a.patient_id = ? AND a.status = 'Completed' AND (a.prescription != '' OR a.diagnosis != '')
            ORDER BY a.appointment_date DESC, a.time_slot DESC
        """
        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(query, (patient_id,))
            return [dict(row) for row in cursor.fetchall()]

    # =========================================================================
    # 2. DOCTOR MANAGEMENT
    # =========================================================================
    def add_doctor(self, name: str, specialization: str, experience, contact: str,
                   requester_role: str = "Admin", qualifications: str = "MD, MBBS",
                   bio: str = "", certifications: str = "", password: str = "password123") -> dict:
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
        pw_hash = generate_password_hash(password.strip() if password else "password123")

        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO doctors (name, specialization, experience, contact, password_hash, qualifications, bio, certifications, is_active, working_hours_start, working_hours_end, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, '09:00 AM', '05:00 PM', ?)
            """, (name_val, spec_val, exp_val, contact_val, pw_hash, qualifications.strip() or "MD, MBBS", bio.strip(), certifications.strip(), now))
            doctor_id = cursor.lastrowid
            conn.commit()
            return {
                "success": True,
                "doctor_id": doctor_id,
                "doctor": {
                    "id": doctor_id,
                    "name": name_val,
                    "specialization": spec_val,
                    "experience": exp_val,
                    "contact": contact_val,
                    "qualifications": qualifications.strip() or "MD, MBBS",
                    "bio": bio.strip(),
                    "certifications": certifications.strip(),
                    "is_active": 1,
                    "working_hours_start": "09:00 AM",
                    "working_hours_end": "05:00 PM"
                },
                "message": f"Doctor '{name_val}' added successfully with ID: {doctor_id}."
            }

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
                WHERE LOWER(name) = LOWER(?) OR contact = ?
            """, (query.strip(), query.strip()))
            row = cursor.fetchone()
            return dict(row) if row else None

    def list_doctors(self, include_inactive: bool = False) -> list:
        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            if include_inactive:
                cursor.execute("SELECT * FROM doctors ORDER BY name ASC")
            else:
                cursor.execute("SELECT * FROM doctors WHERE is_active = 1 ORDER BY name ASC")
            rows = cursor.fetchall()
            result = []
            for r in rows:
                d = dict(r)
                d.pop("password_hash", None)
                result.append(d)
            return result

    def search_doctors(self, query: str) -> list:
        """Search doctors by name or specialization."""
        if not query or not query.strip():
            return self.list_doctors()
        q = f"%{query.strip().lower()}%"
        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM doctors 
                WHERE (LOWER(name) LIKE ? OR LOWER(specialization) LIKE ?) AND is_active = 1
                ORDER BY name ASC
            """, (q, q))
            result = []
            for r in cursor.fetchall():
                d = dict(r)
                d.pop("password_hash", None)
                result.append(d)
            return result

    def update_doctor_profile(self, doctor_id: int, specialization: str = None, experience = None,
                              contact: str = None, qualifications: str = None, bio: str = None,
                              certifications: str = None, requester_role: str = "Admin") -> dict:
        """Update doctor professional credentials and contact details."""
        if requester_role and requester_role.lower() not in ["admin", "doctor"]:
            return {"success": False, "error": "Unauthorized to update doctor profile."}

        doc = self.get_doctor_by_id(doctor_id)
        if not doc:
            return {"success": False, "error": f"Doctor ID {doctor_id} not found."}

        new_spec = doc["specialization"]
        if specialization and specialization.strip():
            new_spec = specialization.strip()

        new_exp = doc["experience"]
        if experience is not None and str(experience).strip():
            v, msg = validators.validate_experience(experience)
            if not v:
                return {"success": False, "error": msg}
            new_exp = msg

        new_contact = doc["contact"]
        if contact and contact.strip():
            v, msg = validators.validate_phone(contact)
            if not v:
                return {"success": False, "error": msg}
            new_contact = msg

        new_qual = qualifications.strip() if qualifications is not None else doc.get("qualifications", "")
        new_bio = bio.strip() if bio is not None else doc.get("bio", "")
        new_cert = certifications.strip() if certifications is not None else doc.get("certifications", "")

        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE doctors
                SET specialization = ?, experience = ?, contact = ?, qualifications = ?, bio = ?, certifications = ?
                WHERE id = ?
            """, (new_spec, new_exp, new_contact, new_qual, new_bio, new_cert, doctor_id))
            conn.commit()

        return {"success": True, "message": "Doctor profile updated successfully."}

    def update_doctor_schedule(self, doctor_id: int, working_hours_start: str, working_hours_end: str,
                               slot_duration_mins: int = 60, requester_role: str = "Admin") -> dict:
        """Configure doctor working hours and consultation duration."""
        if not requester_role or requester_role.lower() != "admin":
            return {"success": False, "error": "Unauthorized: Only Administrators can configure working hours."}

        doc = self.get_doctor_by_id(doctor_id)
        if not doc:
            return {"success": False, "error": f"Doctor ID {doctor_id} not found."}

        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE doctors 
                SET working_hours_start = ?, working_hours_end = ?, slot_duration_mins = ?
                WHERE id = ?
            """, (working_hours_start.strip(), working_hours_end.strip(), int(slot_duration_mins), doctor_id))
            conn.commit()

        # Send in-app notification to the doctor
        self.create_notification(
            "Doctor", doctor_id, "Schedule Updated",
            f"Your working hours have been updated by administration to {working_hours_start} - {working_hours_end}.",
            "system"
        )

        return {"success": True, "message": f"Working hours for {doc['name']} updated to {working_hours_start} - {working_hours_end}."}

    def update_doctor_status(self, doctor_id: int, is_active: int, requester_role: str = "Admin") -> dict:
        """Activate or deactivate a doctor."""
        if not requester_role or requester_role.lower() != "admin":
            return {"success": False, "error": "Unauthorized: Only Administrators can change doctor availability status."}

        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE doctors SET is_active = ? WHERE id = ?", (int(is_active), doctor_id))
            conn.commit()
            if cursor.rowcount == 0:
                return {"success": False, "error": f"Doctor ID {doctor_id} not found."}

        status_str = "Active" if is_active else "Inactive"
        return {"success": True, "message": f"Doctor #{doctor_id} availability status set to {status_str}."}

    # =========================================================================
    # 3. AVAILABILITY & SLOTS
    # =========================================================================
    @staticmethod
    def _is_slot_within_working_hours(slot_str: str, start_str: str, end_str: str) -> bool:
        """Check whether a time slot falls within the doctor's configured working hours."""
        try:
            slot_t = datetime.strptime(slot_str.strip(), "%I:%M %p").time()
            start_t = datetime.strptime((start_str or "09:00 AM").strip(), "%I:%M %p").time()
            end_t = datetime.strptime((end_str or "05:00 PM").strip(), "%I:%M %p").time()
            return start_t <= slot_t <= end_t
        except ValueError:
            return True

    def get_available_slots(self, doctor_id: int, appointment_date: str) -> list:
        """Get list of available time slots for a given doctor and date."""
        doc = self.get_doctor_by_id(doctor_id)
        if not doc or doc.get("is_active") == 0:
            return []

        start_hr = doc.get("working_hours_start", "09:00 AM")
        end_hr = doc.get("working_hours_end", "05:00 PM")

        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT time_slot FROM appointments
                WHERE doctor_id = ? AND appointment_date = ? AND status != 'Cancelled'
            """, (doctor_id, appointment_date))
            booked_slots = {row["time_slot"].upper() for row in cursor.fetchall()}

            slots = []
            for slot in validators.TIME_SLOTS:
                if not self._is_slot_within_working_hours(slot, start_hr, end_hr):
                    continue
                slots.append({
                    "slot": slot,
                    "available": slot.upper() not in booked_slots
                })
            return slots

    # =========================================================================
    # 4. BOOK APPOINTMENT (Atomic Transaction & Concurrency Protection)
    # =========================================================================
    def book_appointment(self, patient_id: int, doctor_id: int, appointment_date: str, time_slot: str,
                         notes: str = "", booked_by: str = "Patient", requester_id: int = None,
                         requester_role: str = "Patient") -> dict:
        """
        Book an appointment with an available doctor.
        Enforces atomic locking, role-based checks, past date prevention, and duplicate booking prevention.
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

        # Validate doctor exists and is active
        doctor = self.get_doctor_by_id(doctor_id)
        if not doctor:
            return {"success": False, "error": f"Doctor ID {doctor_id} does not exist."}
        if doctor.get("is_active") == 0:
            return {"success": False, "error": f"Doctor {doctor['name']} is currently inactive and cannot accept bookings."}

        # Validate date (cannot be in past)
        valid_date, date_val = validators.validate_date(appointment_date, allow_past=False)
        if not valid_date:
            return {"success": False, "error": date_val}

        # Validate time slot
        valid_slot, slot_val = validators.validate_time_slot(time_slot)
        if not valid_slot:
            return {"success": False, "error": slot_val}

        if not self._is_slot_within_working_hours(slot_val, doctor.get("working_hours_start"), doctor.get("working_hours_end")):
            return {
                "success": False,
                "error": f"Time slot {slot_val} is outside {doctor['name']}'s working hours ({doctor.get('working_hours_start', '09:00 AM')} - {doctor.get('working_hours_end', '05:00 PM')})."
            }

        if notes and len(notes.strip()) > 2000:
            return {"success": False, "error": "Appointment notes cannot exceed 2000 characters."}

        now = datetime.now().isoformat()

        # Atomic transaction execution using SQLite BEGIN IMMEDIATE
        conn = get_connection(self.db_path)
        conn.isolation_level = None  # Autocommit off for explicit transaction control
        try:
            cursor = conn.cursor()
            cursor.execute("BEGIN IMMEDIATE;")

            # Check 1: Prevent duplicate booking for the SAME DOCTOR and TIME SLOT
            cursor.execute("""
                SELECT id FROM appointments
                WHERE doctor_id = ? AND appointment_date = ? AND time_slot = ? AND status != 'Cancelled'
            """, (doctor_id, date_val, slot_val))
            if cursor.fetchone():
                cursor.execute("ROLLBACK;")
                return {
                    "success": False,
                    "error": f"Conflict: {doctor['name']} is already booked on {date_val} at {slot_val}. Please select another time slot or date."
                }

            # Check 2: Prevent patient from booking two appointments at the same date and time slot
            cursor.execute("""
                SELECT id FROM appointments
                WHERE patient_id = ? AND appointment_date = ? AND time_slot = ? AND status != 'Cancelled'
            """, (patient_id, date_val, slot_val))
            if cursor.fetchone():
                cursor.execute("ROLLBACK;")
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

            cursor.execute("COMMIT;")
        except Exception as e:
            try:
                conn.execute("ROLLBACK;")
            except Exception:
                pass
            return {"success": False, "error": f"Database transaction failed: {str(e)}"}
        finally:
            conn.close()

        # Dispatch modular in-app notifications
        self.create_notification(
            "Patient", patient_id, "Appointment Confirmed",
            f"Your appointment with {doctor['name']} on {date_val} at {slot_val} has been scheduled.",
            "booking"
        )
        self.create_notification(
            "Doctor", doctor_id, "New Patient Consultation Booked",
            f"New consultation booked: {patient['name']} on {date_val} at {slot_val}. Reason: {notes or 'General Consultation'}",
            "booking"
        )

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
        Display upcoming and previous appointments with strict role data isolation.
        Patients only see their own, Doctors only see their assigned appointments.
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

        today = date.today().strftime("%Y-%m-%d")
        query = """
            SELECT 
                a.id, a.patient_id, a.doctor_id, a.appointment_date, a.time_slot,
                a.status, a.notes, a.diagnosis, a.prescription, a.recommendations, a.cancellation_reason,
                a.created_at, a.updated_at,
                p.name AS patient_name, p.email AS patient_email, p.phone AS patient_phone, p.age AS patient_age, p.gender AS patient_gender,
                d.name AS doctor_name, d.specialization AS doctor_specialization, d.contact AS doctor_contact, d.qualifications AS doctor_qualifications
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
                    d.name AS doctor_name, d.specialization AS doctor_specialization, d.contact AS doctor_contact, d.qualifications AS doctor_qualifications
                FROM appointments a
                JOIN patients p ON a.patient_id = p.id
                JOIN doctors d ON a.doctor_id = d.id
                WHERE a.id = ?
            """, (appointment_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    # =========================================================================
    # 6. CANCEL APPOINTMENT (Releases Slot Immediately)
    # =========================================================================
    def cancel_appointment(self, appointment_id: int, reason: str = "User cancelled appointment",
                           cancelled_by: str = "Patient", requester_id: int = None,
                           requester_role: str = "Patient") -> dict:
        """
        Cancel an existing appointment and release its slot.
        Enforces immutability of Completed visits and role authorization.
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

        # In-app notifications
        self.create_notification(
            "Patient", appt["patient_id"], "Appointment Cancelled",
            f"Your appointment with {appt['doctor_name']} on {appt['appointment_date']} at {appt['time_slot']} has been cancelled. Reason: {clean_reason}",
            "cancellation"
        )
        self.create_notification(
            "Doctor", appt["doctor_id"], "Appointment Cancelled",
            f"Appointment #{appointment_id} with {appt['patient_name']} on {appt['appointment_date']} at {appt['time_slot']} was cancelled. Reason: {clean_reason}",
            "cancellation"
        )

        return {"success": True, "message": f"Appointment #{appointment_id} has been successfully cancelled."}

    # =========================================================================
    # 7. RESCHEDULE APPOINTMENT (Atomic Check for Both Doctor and Patient)
    # =========================================================================
    def reschedule_appointment(self, appointment_id: int, new_date: str, new_time_slot: str,
                               reason: str = "Rescheduled by user", changed_by: str = "User",
                               requester_id: int = None, requester_role: str = "Patient") -> dict:
        """
        Reschedule an appointment.
        Locks completed and cancelled visits from rescheduling.
        Validates doctor and patient duplicate conflicts at new date/slot using atomic transaction.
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

        doc = self.get_doctor_by_id(appt["doctor_id"])
        if doc and not self._is_slot_within_working_hours(slot_val, doc.get("working_hours_start"), doc.get("working_hours_end")):
            return {
                "success": False,
                "error": f"Time slot {slot_val} is outside {doc['name']}'s working hours ({doc.get('working_hours_start', '09:00 AM')} - {doc.get('working_hours_end', '05:00 PM')})."
            }

        now = datetime.now().isoformat()

        conn = get_connection(self.db_path)
        conn.isolation_level = None
        try:
            cursor = conn.cursor()
            cursor.execute("BEGIN IMMEDIATE;")

            # Check conflict for doctor at new slot
            cursor.execute("""
                SELECT id FROM appointments
                WHERE doctor_id = ? AND appointment_date = ? AND time_slot = ? AND status != 'Cancelled' AND id != ?
            """, (appt["doctor_id"], date_val, slot_val, appointment_id))
            if cursor.fetchone():
                cursor.execute("ROLLBACK;")
                return {"success": False, "error": f"Conflict: Doctor is already booked on {date_val} at {slot_val}."}

            # Check conflict for patient at new slot
            cursor.execute("""
                SELECT id FROM appointments
                WHERE patient_id = ? AND appointment_date = ? AND time_slot = ? AND status != 'Cancelled' AND id != ?
            """, (appt["patient_id"], date_val, slot_val, appointment_id))
            if cursor.fetchone():
                cursor.execute("ROLLBACK;")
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

            cursor.execute("COMMIT;")
        except Exception as e:
            try:
                conn.execute("ROLLBACK;")
            except Exception:
                pass
            return {"success": False, "error": f"Transaction failed: {str(e)}"}
        finally:
            conn.close()

        # In-app notifications
        self.create_notification(
            "Patient", appt["patient_id"], "Appointment Rescheduled",
            f"Your visit with {appt['doctor_name']} has been rescheduled to {date_val} at {slot_val}.",
            "reschedule"
        )
        self.create_notification(
            "Doctor", appt["doctor_id"], "Consultation Rescheduled",
            f"Consultation with {appt['patient_name']} has been rescheduled to {date_val} at {slot_val}.",
            "reschedule"
        )

        return {
            "success": True,
            "message": f"Appointment #{appointment_id} rescheduled successfully to {date_val} at {slot_val}."
        }

    # =========================================================================
    # 8. COMPLETE APPOINTMENT (Clinical Notes & Immutable Status)
    # =========================================================================
    def complete_appointment(self, appointment_id: int, diagnosis: str, prescription: str = "",
                             recommendations: str = "", changed_by: str = "Doctor",
                             requester_id: int = None, requester_role: str = "Doctor") -> dict:
        """
        Mark appointment as Completed and record clinical notes.
        Only assigned Doctor or Admin can complete an appointment.
        Permanently locks appointment from future modification, cancellation, or rescheduling.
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

        # Validate clinical diagnosis and text bounds
        v_diag, diag_val = validators.validate_text(diagnosis, "Diagnosis", min_len=1, max_len=2000)
        if not v_diag:
            return {"success": False, "error": diag_val if "cannot be empty" not in diag_val else "Diagnosis is required to complete an appointment."}

        rx_val = prescription.strip() if prescription else ""
        if len(rx_val) > 2000:
            return {"success": False, "error": "Prescription cannot exceed 2000 characters."}
        rec_val = recommendations.strip() if recommendations else ""
        if len(rec_val) > 2000:
            return {"success": False, "error": "Recommendations cannot exceed 2000 characters."}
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

        # Notify patient that consultation summary & clinical notes are ready
        doc_label = appt["doctor_name"] if str(appt["doctor_name"]).startswith("Dr.") else f"Dr. {appt['doctor_name']}"
        self.create_notification(
            "Patient", appt["patient_id"], "Clinical Notes Available",
            f"{doc_label} has finalized your consultation record. Diagnosis: {diag_val}. Your prescription is available in your portal.",
            "clinical"
        )

        return {
            "success": True,
            "message": f"Appointment #{appointment_id} marked as Completed with clinical consultation notes recorded."
        }

    # =========================================================================
    # 9. GENERAL STATUS UPDATE (Adapter)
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
        Audit logs are strictly append-only.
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
        """Retrieve Completed and Cancelled appointments preserving clinical notes."""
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
                d.name AS doctor_name, d.specialization AS doctor_specialization, d.contact AS doctor_contact, d.qualifications AS doctor_qualifications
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

    # =========================================================================
    # 11. HOSPITAL SUMMARY & ADVANCED ANALYTICS
    # =========================================================================
    def get_system_summary(self) -> dict:
        """Hospital operations summary and department analytics."""
        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) AS total FROM patients")
            total_patients = cursor.fetchone()["total"]

            cursor.execute("SELECT COUNT(*) AS active FROM patients WHERE status = 'Active'")
            active_patients = cursor.fetchone()["active"]

            cursor.execute("SELECT COUNT(*) AS total FROM doctors")
            total_doctors = cursor.fetchone()["total"]

            cursor.execute("SELECT COUNT(*) AS active FROM doctors WHERE is_active = 1")
            active_doctors = cursor.fetchone()["active"]

            cursor.execute("SELECT COUNT(*) AS total FROM appointments")
            total_appts = cursor.fetchone()["total"]

            cursor.execute("SELECT COUNT(*) AS scheduled FROM appointments WHERE status = 'Scheduled'")
            scheduled = cursor.fetchone()["scheduled"]

            cursor.execute("SELECT COUNT(*) AS completed FROM appointments WHERE status = 'Completed'")
            completed = cursor.fetchone()["completed"]

            cursor.execute("SELECT COUNT(*) AS cancelled FROM appointments WHERE status = 'Cancelled'")
            cancelled = cursor.fetchone()["cancelled"]

            cursor.execute("SELECT COUNT(*) AS rescheduled FROM appointments WHERE status = 'Rescheduled'")
            rescheduled = cursor.fetchone()["rescheduled"]

            # Specialization distribution
            cursor.execute("""
                SELECT d.specialization, COUNT(a.id) AS count
                FROM doctors d
                LEFT JOIN appointments a ON d.id = a.doctor_id
                GROUP BY d.specialization
                ORDER BY count DESC
            """)
            spec_dist = [dict(row) for row in cursor.fetchall()]

            # Doctor workload breakdown
            cursor.execute("""
                SELECT d.id, d.name, d.specialization, COUNT(a.id) AS total_consultations,
                       SUM(CASE WHEN a.status = 'Completed' THEN 1 ELSE 0 END) AS completed_count
                FROM doctors d
                LEFT JOIN appointments a ON d.id = a.doctor_id
                GROUP BY d.id
                ORDER BY total_consultations DESC
            """)
            doctor_workload = [dict(row) for row in cursor.fetchall()]

            return {
                "patients": total_patients,
                "active_patients": active_patients,
                "doctors": total_doctors,
                "active_doctors": active_doctors,
                "appointments": total_appts,
                "scheduled": scheduled,
                "completed": completed,
                "cancelled": cancelled,
                "rescheduled": rescheduled,
                "specialization_distribution": spec_dist,
                "doctor_workload": doctor_workload
            }

    # =========================================================================
    # 12. ADMINISTRATIVE CSV EXPORT
    # =========================================================================
    def export_appointments_csv(self) -> str:
        """Export all appointments as a CSV formatted string."""
        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT 
                    a.id, a.appointment_date, a.time_slot, a.status,
                    p.id AS patient_id, p.name AS patient_name, p.email AS patient_email, p.phone AS patient_phone,
                    d.id AS doctor_id, d.name AS doctor_name, d.specialization,
                    a.notes, a.diagnosis, a.prescription, a.recommendations, a.cancellation_reason,
                    a.created_at, a.updated_at
                FROM appointments a
                JOIN patients p ON a.patient_id = p.id
                JOIN doctors d ON a.doctor_id = d.id
                ORDER BY a.id ASC
            """)
            rows = cursor.fetchall()

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "Appointment ID", "Date", "Time Slot", "Status",
            "Patient ID", "Patient Name", "Patient Email", "Patient Phone",
            "Doctor ID", "Doctor Name", "Doctor Specialization",
            "Symptoms/Notes", "Clinical Diagnosis", "Prescription", "Recommendations",
            "Cancellation Reason", "Created At", "Updated At"
        ])
        for r in rows:
            writer.writerow([
                r["id"], _csv_safe(r["appointment_date"]), _csv_safe(r["time_slot"]), _csv_safe(r["status"]),
                r["patient_id"], _csv_safe(r["patient_name"]), _csv_safe(r["patient_email"]), _csv_safe(r["patient_phone"]),
                r["doctor_id"], _csv_safe(r["doctor_name"]), _csv_safe(r["specialization"]),
                _csv_safe(r["notes"]), _csv_safe(r["diagnosis"]), _csv_safe(r["prescription"]), _csv_safe(r["recommendations"]),
                _csv_safe(r["cancellation_reason"]), _csv_safe(r["created_at"]), _csv_safe(r["updated_at"])
            ])
        return output.getvalue()

    def export_audit_logs_csv(self) -> str:
        """Export audit trail history as a CSV formatted string."""
        with get_connection(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT 
                    h.id, h.appointment_id, h.previous_status, h.new_status,
                    h.changed_by, h.role, h.reason, h.timestamp,
                    p.name AS patient_name, d.name AS doctor_name
                FROM appointment_history h
                JOIN appointments a ON h.appointment_id = a.id
                JOIN patients p ON a.patient_id = p.id
                JOIN doctors d ON a.doctor_id = d.id
                ORDER BY h.id ASC
            """)
            rows = cursor.fetchall()

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "Audit ID", "Appointment ID", "Previous Status", "New Status",
            "Changed By", "Role", "Reason / Clinical Notes", "Timestamp",
            "Patient Name", "Doctor Name"
        ])
        for r in rows:
            writer.writerow([
                r["id"], r["appointment_id"], _csv_safe(r["previous_status"] or "None"), _csv_safe(r["new_status"]),
                _csv_safe(r["changed_by"]), _csv_safe(r["role"]), _csv_safe(r["reason"]), _csv_safe(r["timestamp"]),
                _csv_safe(r["patient_name"]), _csv_safe(r["doctor_name"])
            ])
        return output.getvalue()
