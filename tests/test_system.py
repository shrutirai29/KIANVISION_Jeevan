import unittest
import os
import sys
import threading
from datetime import date, timedelta

# Ensure parent directory is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from database import init_db
from services import HealthcareService
import app as flask_app_module

TEST_DB_PATH = os.path.join(os.path.dirname(__file__), "test_healthcare_v2.db")

class TestHealthcareAppointmentSystem(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.path.exists(TEST_DB_PATH):
            try:
                os.remove(TEST_DB_PATH)
            except Exception:
                pass
        init_db(TEST_DB_PATH, seed=False)
        cls.service = HealthcareService(TEST_DB_PATH)

        # Setup Flask test client
        flask_app_module.app.config["TESTING"] = True
        flask_app_module.service = cls.service
        cls.client = flask_app_module.app.test_client()

    @classmethod
    def tearDownClass(cls):
        if os.path.exists(TEST_DB_PATH):
            try:
                os.remove(TEST_DB_PATH)
            except Exception:
                pass

    # -------------------------------------------------------------------------
    # 1. Patient Registration
    # -------------------------------------------------------------------------
    def test_01_patient_registration(self):
        res = self.service.register_patient("John Doe", "john.doe@example.com", "9876543210", 35, "Male", "password123")
        self.assertTrue(res["success"])
        self.assertIn("patient_id", res)
        self.assertEqual(res["patient"]["name"], "John Doe")
        self.assertEqual(res["patient"]["status"], "Active")

    # -------------------------------------------------------------------------
    # 2. Duplicate Email Prevention
    # -------------------------------------------------------------------------
    def test_02_duplicate_email_prevention(self):
        res = self.service.register_patient("Duplicate User", "john.doe@example.com", "9876543211", 28, "Male")
        self.assertFalse(res["success"])
        self.assertIn("already exists", res["error"])

    # -------------------------------------------------------------------------
    # 3. Authentication (Patient, Doctor, Admin)
    # -------------------------------------------------------------------------
    def test_03_authentication(self):
        # Admin authentication
        auth_admin = self.service.authenticate_user("Admin", "admin", "admin123")
        self.assertTrue(auth_admin["success"])
        self.assertEqual(auth_admin["role"], "Admin")

        # Doctor authentication
        d_res = self.service.add_doctor("Dr. Gregory House", "Nephrology", 20, "+1-555-8888", requester_role="Admin", password="password123")
        self.assertTrue(d_res["success"])
        doc_id = d_res["doctor_id"]

        auth_doc = self.service.authenticate_user("Doctor", str(doc_id), "password123")
        self.assertTrue(auth_doc["success"])
        self.assertEqual(auth_doc["role"], "Doctor")

        # Patient authentication
        auth_pat = self.service.authenticate_user("Patient", "john.doe@example.com", "password123")
        self.assertTrue(auth_pat["success"])
        self.assertEqual(auth_pat["role"], "Patient")

    # -------------------------------------------------------------------------
    # 4. Invalid Authentication
    # -------------------------------------------------------------------------
    def test_04_invalid_authentication(self):
        # Invalid admin password
        auth_bad_admin = self.service.authenticate_user("Admin", "admin", "wrong_password")
        self.assertFalse(auth_bad_admin["success"])

        # Non-existent doctor
        auth_bad_doc = self.service.authenticate_user("Doctor", "99999", "password123")
        self.assertFalse(auth_bad_doc["success"])

        # Non-existent patient
        auth_bad_pat = self.service.authenticate_user("Patient", "ghost@example.com", "password123")
        self.assertFalse(auth_bad_pat["success"])

    # -------------------------------------------------------------------------
    # 5. Patient Data Isolation
    # -------------------------------------------------------------------------
    def test_05_patient_data_isolation(self):
        # Register second patient
        p2_res = self.service.register_patient("Jane Smith", "jane.smith@example.com", "9876543222", 30, "Female")
        p2_id = p2_res["patient_id"]

        p1 = self.service.get_patient_by_email("john.doe@example.com")
        p1_id = p1["id"]

        # Doctor for appointment
        doc = self.service.list_doctors()[0]
        future_date = (date.today() + timedelta(days=10)).strftime("%Y-%m-%d")

        # Book for patient 1
        self.service.book_appointment(p1_id, doc["id"], future_date, "09:00 AM", requester_id=p1_id, requester_role="Patient")

        # Patient 2 requests appointments under patient 2 identity
        p2_appts = self.service.get_appointments(requester_id=p2_id, requester_role="Patient")
        for a in p2_appts:
            self.assertEqual(a["patient_id"], p2_id)
            self.assertNotEqual(a["patient_id"], p1_id)

    # -------------------------------------------------------------------------
    # 6. Doctor Data Isolation
    # -------------------------------------------------------------------------
    def test_06_doctor_data_isolation(self):
        # Add a second doctor
        d2_res = self.service.add_doctor("Dr. Lisa Cuddy", "Endocrinology", 15, "+1-555-9999", requester_role="Admin")
        d2_id = d2_res["doctor_id"]

        d1 = self.service.list_doctors()[0]
        d1_id = d1["id"]

        # Doctor 2 requests consultations under doctor 2 identity
        d2_appts = self.service.get_appointments(requester_id=d2_id, requester_role="Doctor")
        for a in d2_appts:
            self.assertEqual(a["doctor_id"], d2_id)
            self.assertNotEqual(a["doctor_id"], d1_id)

    # -------------------------------------------------------------------------
    # 7. Admin Authorization
    # -------------------------------------------------------------------------
    def test_07_admin_authorization(self):
        # Admin can view all appointments hospital-wide
        all_appts = self.service.get_appointments(requester_role="Admin")
        self.assertIsInstance(all_appts, list)

        # Admin can configure doctor schedule
        doc = self.service.list_doctors()[0]
        sched_res = self.service.update_doctor_schedule(doc["id"], "08:00 AM", "04:00 PM", 60, requester_role="Admin")
        self.assertTrue(sched_res["success"])

        # Non-admin cannot configure doctor schedule
        unauth_sched = self.service.update_doctor_schedule(doc["id"], "08:00 AM", "04:00 PM", 60, requester_role="Patient")
        self.assertFalse(unauth_sched["success"])

    # -------------------------------------------------------------------------
    # 8. Appointment Booking
    # -------------------------------------------------------------------------
    def test_08_appointment_booking(self):
        p = self.service.get_patient_by_email("john.doe@example.com")
        doc = self.service.list_doctors()[0]
        appt_date = (date.today() + timedelta(days=12)).strftime("%Y-%m-%d")

        res = self.service.book_appointment(
            patient_id=p["id"],
            doctor_id=doc["id"],
            appointment_date=appt_date,
            time_slot="10:00 AM",
            notes="Routine checkup",
            requester_id=p["id"],
            requester_role="Patient"
        )
        self.assertTrue(res["success"])
        self.assertIn("appointment_id", res)

        appt = self.service.get_appointment_by_id(res["appointment_id"])
        self.assertEqual(appt["status"], "Scheduled")
        self.assertEqual(appt["time_slot"], "10:00 AM")

    # -------------------------------------------------------------------------
    # 9. Doctor Double-Booking Prevention
    # -------------------------------------------------------------------------
    def test_09_doctor_double_booking(self):
        doc = self.service.list_doctors()[0]
        p2 = self.service.get_patient_by_email("jane.smith@example.com")
        appt_date = (date.today() + timedelta(days=12)).strftime("%Y-%m-%d")

        # Try to book the SAME doctor, date, and time slot (10:00 AM) by another patient
        res = self.service.book_appointment(
            patient_id=p2["id"],
            doctor_id=doc["id"],
            appointment_date=appt_date,
            time_slot="10:00 AM",
            requester_id=p2["id"],
            requester_role="Patient"
        )
        self.assertFalse(res["success"])
        self.assertIn("already booked", res["error"])

    # -------------------------------------------------------------------------
    # 10. Patient Double-Booking Prevention
    # -------------------------------------------------------------------------
    def test_10_patient_double_booking(self):
        p = self.service.get_patient_by_email("john.doe@example.com")
        d2 = self.service.list_doctors()[1]
        appt_date = (date.today() + timedelta(days=12)).strftime("%Y-%m-%d")

        # Patient 1 already has an appointment at 10:00 AM on this date; try booking with doctor 2
        res = self.service.book_appointment(
            patient_id=p["id"],
            doctor_id=d2["id"],
            appointment_date=appt_date,
            time_slot="10:00 AM",
            requester_id=p["id"],
            requester_role="Patient"
        )
        self.assertFalse(res["success"])
        self.assertIn("already has an active appointment", res["error"])

    # -------------------------------------------------------------------------
    # 11. Concurrent Booking Attempts (Atomic Race-Condition Protection)
    # -------------------------------------------------------------------------
    def test_11_concurrent_booking_attempts(self):
        p1 = self.service.get_patient_by_email("john.doe@example.com")
        p2 = self.service.get_patient_by_email("jane.smith@example.com")
        doc = self.service.list_doctors()[0]
        race_date = (date.today() + timedelta(days=20)).strftime("%Y-%m-%d")
        slot = "01:00 PM"

        results = []

        def attempt_booking(pat_id):
            r = self.service.book_appointment(
                pat_id, doc["id"], race_date, slot, requester_id=pat_id, requester_role="Patient"
            )
            results.append(r)

        t1 = threading.Thread(target=attempt_booking, args=(p1["id"],))
        t2 = threading.Thread(target=attempt_booking, args=(p2["id"],))

        t1.start()
        t2.start()
        t1.join()
        t2.join()

        successes = [r for r in results if r["success"]]
        failures = [r for r in results if not r["success"]]

        # Exactly 1 booking must succeed, and 1 must fail due to atomic conflict check
        self.assertEqual(len(successes), 1)
        self.assertEqual(len(failures), 1)

    # -------------------------------------------------------------------------
    # 12. Cancellation Workflow
    # -------------------------------------------------------------------------
    def test_12_cancellation(self):
        p = self.service.get_patient_by_email("john.doe@example.com")
        doc = self.service.list_doctors()[0]
        cancel_date = (date.today() + timedelta(days=15)).strftime("%Y-%m-%d")

        book_res = self.service.book_appointment(
            p["id"], doc["id"], cancel_date, "03:00 PM", requester_id=p["id"], requester_role="Patient"
        )
        appt_id = book_res["appointment_id"]

        cancel_res = self.service.cancel_appointment(
            appt_id, reason="Patient had business trip", cancelled_by="John Doe",
            requester_id=p["id"], requester_role="Patient"
        )
        self.assertTrue(cancel_res["success"])

        appt = self.service.get_appointment_by_id(appt_id)
        self.assertEqual(appt["status"], "Cancelled")
        self.assertEqual(appt["cancellation_reason"], "Patient had business trip")

    # -------------------------------------------------------------------------
    # 13. Slot Release on Cancellation
    # -------------------------------------------------------------------------
    def test_13_slot_release(self):
        # The slot cancelled in test_12 ("03:00 PM" on cancel_date) must now be available
        doc = self.service.list_doctors()[0]
        cancel_date = (date.today() + timedelta(days=15)).strftime("%Y-%m-%d")
        slots = self.service.get_available_slots(doc["id"], cancel_date)

        target_slot = next((s for s in slots if s["slot"] == "03:00 PM"), None)
        self.assertIsNotNone(target_slot)
        self.assertTrue(target_slot["available"])

        # Re-booking the same slot must succeed
        p2 = self.service.get_patient_by_email("jane.smith@example.com")
        rebook_res = self.service.book_appointment(
            p2["id"], doc["id"], cancel_date, "03:00 PM", requester_id=p2["id"], requester_role="Patient"
        )
        self.assertTrue(rebook_res["success"])

    # -------------------------------------------------------------------------
    # 14. Rescheduling Workflow
    # -------------------------------------------------------------------------
    def test_14_rescheduling(self):
        p = self.service.get_patient_by_email("john.doe@example.com")
        doc = self.service.list_doctors()[0]
        d1 = (date.today() + timedelta(days=18)).strftime("%Y-%m-%d")
        d2 = (date.today() + timedelta(days=19)).strftime("%Y-%m-%d")

        book_res = self.service.book_appointment(p["id"], doc["id"], d1, "11:00 AM", requester_id=p["id"], requester_role="Patient")
        appt_id = book_res["appointment_id"]

        resched_res = self.service.reschedule_appointment(
            appt_id, new_date=d2, new_time_slot="02:00 PM", reason="Schedule change",
            requester_id=p["id"], requester_role="Patient"
        )
        self.assertTrue(resched_res["success"])

        appt = self.service.get_appointment_by_id(appt_id)
        self.assertEqual(appt["status"], "Rescheduled")
        self.assertEqual(appt["appointment_date"], d2)
        self.assertEqual(appt["time_slot"], "02:00 PM")

    # -------------------------------------------------------------------------
    # 15. Completed Appointment Immutability
    # -------------------------------------------------------------------------
    def test_15_completed_appointment_immutability(self):
        p = self.service.get_patient_by_email("john.doe@example.com")
        doc = self.service.list_doctors()[0]
        visit_date = (date.today() + timedelta(days=22)).strftime("%Y-%m-%d")

        book_res = self.service.book_appointment(p["id"], doc["id"], visit_date, "04:00 PM", requester_id=p["id"], requester_role="Patient")
        appt_id = book_res["appointment_id"]

        # Doctor completes consultation
        comp_res = self.service.complete_appointment(
            appt_id, diagnosis="Seasonal Allergies", prescription="Cetirizine 10mg",
            requester_id=doc["id"], requester_role="Doctor"
        )
        self.assertTrue(comp_res["success"])

        # Try to cancel completed appointment -> Must be rejected
        cancel_try = self.service.cancel_appointment(appt_id, requester_id=p["id"], requester_role="Patient")
        self.assertFalse(cancel_try["success"])
        self.assertIn("already been completed", cancel_try["error"])

        # Try to reschedule completed appointment -> Must be rejected
        resched_try = self.service.reschedule_appointment(
            appt_id, (date.today() + timedelta(days=25)).strftime("%Y-%m-%d"), "05:00 PM",
            requester_id=p["id"], requester_role="Patient"
        )
        self.assertFalse(resched_try["success"])
        self.assertIn("cannot be altered", resched_try["error"])

    # -------------------------------------------------------------------------
    # 16. Clinical Notes Persistence
    # -------------------------------------------------------------------------
    def test_16_clinical_notes_persistence(self):
        p = self.service.get_patient_by_email("john.doe@example.com")
        prescriptions = self.service.get_patient_prescriptions(p["id"], requester_id=p["id"], requester_role="Patient")
        self.assertGreater(len(prescriptions), 0)

        latest = prescriptions[0]
        self.assertIn("Cetirizine 10mg", latest["prescription"])
        self.assertEqual(latest["diagnosis"], "Seasonal Allergies")

    # -------------------------------------------------------------------------
    # 17. Audit Log Creation
    # -------------------------------------------------------------------------
    def test_17_audit_log_creation(self):
        logs = self.service.get_appointment_history_logs(requester_role="Admin")
        self.assertGreater(len(logs), 0)

        # Check fields of audit logs
        log_sample = logs[0]
        self.assertIn("appointment_id", log_sample)
        self.assertIn("new_status", log_sample)
        self.assertIn("changed_by", log_sample)
        self.assertIn("timestamp", log_sample)

    # -------------------------------------------------------------------------
    # 18. Invalid API Inputs & Validation
    # -------------------------------------------------------------------------
    def test_18_invalid_api_inputs(self):
        p = self.service.get_patient_by_email("john.doe@example.com")
        doc = self.service.list_doctors()[0]

        # Past date
        past_date = (date.today() - timedelta(days=5)).strftime("%Y-%m-%d")
        res_past = self.service.book_appointment(p["id"], doc["id"], past_date, "10:00 AM", requester_id=p["id"], requester_role="Patient")
        self.assertFalse(res_past["success"])
        self.assertIn("past", res_past["error"])

        # Invalid time slot
        res_slot = self.service.book_appointment(
            p["id"], doc["id"], (date.today() + timedelta(days=5)).strftime("%Y-%m-%d"), "12:34 PM",
            requester_id=p["id"], requester_role="Patient"
        )
        self.assertFalse(res_slot["success"])
        self.assertIn("Invalid time slot", res_slot["error"])

    # -------------------------------------------------------------------------
    # 19. Authentication Bypass Attempts
    # -------------------------------------------------------------------------
    def test_19_authentication_bypass_attempts(self):
        # Protected route: GET /api/admin/analytics without login or admin credentials
        res = self.client.get("/api/admin/analytics")
        self.assertEqual(res.status_code, 401)

        # Spoofed header attempting Admin privilege without session
        res_spoof = self.client.get("/api/admin/analytics", headers={"X-User-Role": "Patient", "X-User-Id": "1"})
        self.assertEqual(res_spoof.status_code, 403)

    # -------------------------------------------------------------------------
    # 20. Session Expiration & Rate Limiting
    # -------------------------------------------------------------------------
    def test_20_session_expiration_and_rate_limiting(self):
        # Brute force attempt on login endpoint
        for _ in range(6):
            res = self.client.post("/api/auth/login", json={"role": "Admin", "identifier": "admin", "password": "wrong"})
        
        # After 5 failed attempts, rate limiter must return 429 Too Many Requests
        self.assertEqual(res.status_code, 429)
        self.assertIn("Too many failed login attempts", res.json["error"])

if __name__ == "__main__":
    unittest.main()
