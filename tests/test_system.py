import unittest
import os
import sys

# Ensure parent directory is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from datetime import date, timedelta
from database import init_db
from services import HealthcareService
import validators

TEST_DB_PATH = os.path.join(os.path.dirname(__file__), "test_healthcare_v2.db")

class TestHealthcareAppointmentSystem(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.path.exists(TEST_DB_PATH):
            os.remove(TEST_DB_PATH)
        init_db(TEST_DB_PATH, seed=False)
        cls.service = HealthcareService(TEST_DB_PATH)

    @classmethod
    def tearDownClass(cls):
        if os.path.exists(TEST_DB_PATH):
            try:
                os.remove(TEST_DB_PATH)
            except Exception:
                pass

    # -------------------------------------------------------------------------
    # 1. Patient Registration & Validations
    # -------------------------------------------------------------------------
    def test_01_patient_registration_and_validation(self):
        # Invalid email
        res = self.service.register_patient("John Doe", "bad-email", "9876543210", 30, "Male")
        self.assertFalse(res["success"])
        self.assertIn("Invalid email", res["error"])

        # Invalid phone
        res = self.service.register_patient("John Doe", "john@example.com", "123", 30, "Male")
        self.assertFalse(res["success"])
        self.assertIn("Phone number", res["error"])

        # Invalid age
        res = self.service.register_patient("John Doe", "john@example.com", "9876543210", -5, "Male")
        self.assertFalse(res["success"])

        # Valid registration
        res = self.service.register_patient("John Doe", "john.doe@example.com", "9876543210", 35, "Male")
        self.assertTrue(res["success"])
        p_id = res["patient_id"]

        # Duplicate email prevention
        res_dup = self.service.register_patient("John Duplicate", "john.doe@example.com", "9876543211", 25, "Male")
        self.assertFalse(res_dup["success"])
        self.assertIn("already exists", res_dup["error"])

    # -------------------------------------------------------------------------
    # 2. Doctor Management & Role Enforcement
    # -------------------------------------------------------------------------
    def test_02_doctor_management(self):
        # Non-admin trying to add doctor
        res_unauth = self.service.add_doctor("Dr. Fake", "General", 5, "1234567890", requester_role="Patient")
        self.assertFalse(res_unauth["success"])
        self.assertIn("Unauthorized", res_unauth["error"])

        # Invalid experience
        res_bad_exp = self.service.add_doctor("Dr. Gregory House", "Nephrology", -1, "1234567890", requester_role="Admin")
        self.assertFalse(res_bad_exp["success"])

        # Valid doctor addition
        res = self.service.add_doctor("Dr. Gregory House", "Nephrology", 20, "+1-555-8888", requester_role="Admin")
        self.assertTrue(res["success"])
        d_id = res["doctor_id"]
        doctor = self.service.get_doctor_by_id(d_id)
        self.assertEqual(doctor["name"], "Dr. Gregory House")
        self.assertEqual(doctor["specialization"], "Nephrology")

    # -------------------------------------------------------------------------
    # 3. Doctor Search (Name & Specialization)
    # -------------------------------------------------------------------------
    def test_03_search_doctor(self):
        self.service.add_doctor("Dr. Allison Cameron", "Immunology", 10, "+1-555-7777", requester_role="Admin")
        self.service.add_doctor("Dr. James Wilson", "Oncology", 18, "+1-555-6666", requester_role="Admin")

        # Search by name
        results = self.service.search_doctors("Cameron")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["name"], "Dr. Allison Cameron")

        # Search by specialization
        results = self.service.search_doctors("oncology")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["name"], "Dr. James Wilson")

    # -------------------------------------------------------------------------
    # 4. Patient Appointment Workflow & Anti-Conflict Rules
    # -------------------------------------------------------------------------
    def test_04_patient_appointment_workflow(self):
        p_res = self.service.register_patient("Jane Roe", "jane.roe@example.com", "9876543212", 28, "Female")
        d_res = self.service.add_doctor("Dr. Robert Chase", "Intensive Care", 12, "+1-555-5555", requester_role="Admin")
        patient_id = p_res["patient_id"]
        doctor_id = d_res["doctor_id"]

        future_date = (date.today() + timedelta(days=2)).strftime("%Y-%m-%d")
        slot = "10:00 AM"

        # Past date rejected
        past_date = (date.today() - timedelta(days=1)).strftime("%Y-%m-%d")
        res_past = self.service.book_appointment(patient_id, doctor_id, past_date, slot, "Past visit", requester_id=patient_id, requester_role="Patient")
        self.assertFalse(res_past["success"])
        self.assertIn("past", res_past["error"].lower())

        # Unauthorized patient booking for another patient
        res_other = self.service.book_appointment(patient_id + 99, doctor_id, future_date, slot, "Fraud", requester_id=patient_id, requester_role="Patient")
        self.assertFalse(res_other["success"])
        self.assertIn("Unauthorized", res_other["error"])

        # Successful booking
        res1 = self.service.book_appointment(patient_id, doctor_id, future_date, slot, "Shortness of breath", requester_id=patient_id, requester_role="Patient")
        self.assertTrue(res1["success"])
        appt_id = res1["appointment_id"]

        # Doctor double booking prevention: another patient at same date & slot
        p2_res = self.service.register_patient("Mark Brown", "mark.b@example.com", "9876543213", 40, "Male")
        res_conflict_doc = self.service.book_appointment(p2_res["patient_id"], doctor_id, future_date, slot, "Different patient", requester_id=p2_res["patient_id"], requester_role="Patient")
        self.assertFalse(res_conflict_doc["success"])
        self.assertIn("already booked", res_conflict_doc["error"])

        # Patient double booking prevention: same patient with another doctor at same date & slot
        d2_res = self.service.add_doctor("Dr. Eric Foreman", "Neurology", 11, "+1-555-4444", requester_role="Admin")
        res_conflict_patient = self.service.book_appointment(patient_id, d2_res["doctor_id"], future_date, slot, "Clashing visit", requester_id=patient_id, requester_role="Patient")
        self.assertFalse(res_conflict_patient["success"])
        self.assertIn("already has an active appointment", res_conflict_patient["error"])

    # -------------------------------------------------------------------------
    # 5. Doctor Workflow & Clinical Notes Completion
    # -------------------------------------------------------------------------
    def test_05_doctor_workflow_and_completion(self):
        p_res = self.service.register_patient("Peter Parker", "peter@example.com", "9876543219", 21, "Male")
        d_res = self.service.add_doctor("Dr. Strange", "Sorcery Medicine", 25, "+1-555-1111", requester_role="Admin")
        patient_id = p_res["patient_id"]
        doctor_id = d_res["doctor_id"]

        future_date = (date.today() + timedelta(days=3)).strftime("%Y-%m-%d")
        book_res = self.service.book_appointment(patient_id, doctor_id, future_date, "11:00 AM", "Spider bite symptoms", requester_id=patient_id, requester_role="Patient")
        appt_id = book_res["appointment_id"]

        # Patient attempting to complete appointment -> rejected
        res_pt_complete = self.service.complete_appointment(appt_id, "Self-diagnosis", "Aspirin", "Rest", requester_id=patient_id, requester_role="Patient")
        self.assertFalse(res_pt_complete["success"])
        self.assertIn("Unauthorized", res_pt_complete["error"])

        # Unassigned doctor attempting to complete -> rejected
        res_other_doc = self.service.complete_appointment(appt_id, "Diagnosis", "Rx", "Rest", requester_id=doctor_id + 99, requester_role="Doctor")
        self.assertFalse(res_other_doc["success"])
        self.assertIn("Unauthorized", res_other_doc["error"])

        # Missing diagnosis -> rejected
        res_missing_diag = self.service.complete_appointment(appt_id, "", "Rx", "Rest", requester_id=doctor_id, requester_role="Doctor")
        self.assertFalse(res_missing_diag["success"])
        self.assertIn("Diagnosis is required", res_missing_diag["error"])

        # Assigned doctor successfully completes visit with diagnosis, prescription, recommendations
        res_complete = self.service.complete_appointment(
            appointment_id=appt_id,
            diagnosis="Arachnid bite with minor localized swelling",
            prescription="Cetirizine 10mg once daily, Hydrocortisone topical cream",
            recommendations="Keep area clean, avoid scratching, review in 3 days if fever occurs",
            changed_by="Dr. Strange",
            requester_id=doctor_id,
            requester_role="Doctor"
        )
        self.assertTrue(res_complete["success"])

        # Verify completed appointment record
        appt = self.service.get_appointment_by_id(appt_id)
        self.assertEqual(appt["status"], "Completed")
        self.assertEqual(appt["diagnosis"], "Arachnid bite with minor localized swelling")
        self.assertEqual(appt["prescription"], "Cetirizine 10mg once daily, Hydrocortisone topical cream")
        self.assertEqual(appt["recommendations"], "Keep area clean, avoid scratching, review in 3 days if fever occurs")

        # Verify completed appointment is locked from cancellation and rescheduling
        res_cancel_lock = self.service.cancel_appointment(appt_id, "Try cancel", requester_id=patient_id, requester_role="Patient")
        self.assertFalse(res_cancel_lock["success"])
        self.assertIn("already been completed", res_cancel_lock["error"])

        res_resched_lock = self.service.reschedule_appointment(appt_id, future_date, "01:00 PM", "Try resched", requester_id=patient_id, requester_role="Patient")
        self.assertFalse(res_resched_lock["success"])
        self.assertIn("Completed appointments cannot be altered", res_resched_lock["error"])

    # -------------------------------------------------------------------------
    # 6. Cancellation & Slot Release
    # -------------------------------------------------------------------------
    def test_06_cancellation_and_slot_release(self):
        p_res = self.service.register_patient("Bruce Wayne", "bruce@example.com", "9876543220", 35, "Male")
        doctor = self.service.list_doctors()[0]
        future_date = (date.today() + timedelta(days=4)).strftime("%Y-%m-%d")
        slot = "02:00 PM"

        book_res = self.service.book_appointment(p_res["patient_id"], doctor["id"], future_date, slot, "Night patrol injury", requester_id=p_res["patient_id"], requester_role="Patient")
        appt_id = book_res["appointment_id"]

        # Cancel appointment
        cancel_res = self.service.cancel_appointment(appt_id, reason="Emergency in Gotham", cancelled_by="Bruce Wayne", requester_id=p_res["patient_id"], requester_role="Patient")
        self.assertTrue(cancel_res["success"])

        # Check status is Cancelled and cancellation reason preserved
        appt = self.service.get_appointment_by_id(appt_id)
        self.assertEqual(appt["status"], "Cancelled")
        self.assertEqual(appt["cancellation_reason"], "Emergency in Gotham")

        # Double cancellation blocked
        cancel_again = self.service.cancel_appointment(appt_id, requester_id=p_res["patient_id"], requester_role="Patient")
        self.assertFalse(cancel_again["success"])
        self.assertIn("already cancelled", cancel_again["error"])

        # Cancelled visit does NOT block slot -> another patient can now book that slot!
        p2_res = self.service.register_patient("Clark Kent", "clark@example.com", "9876543221", 33, "Male")
        rebook_res = self.service.book_appointment(p2_res["patient_id"], doctor["id"], future_date, slot, "Routine checkup", requester_id=p2_res["patient_id"], requester_role="Patient")
        self.assertTrue(rebook_res["success"], "Slot should be available after cancellation")

    # -------------------------------------------------------------------------
    # 7. Rescheduling Lifecycle & Conflict Checks
    # -------------------------------------------------------------------------
    def test_07_rescheduling_lifecycle(self):
        p_res = self.service.register_patient("Diana Prince", "diana@example.com", "9876543222", 30, "Female")
        doctor = self.service.list_doctors()[0]
        date1 = (date.today() + timedelta(days=5)).strftime("%Y-%m-%d")
        date2 = (date.today() + timedelta(days=6)).strftime("%Y-%m-%d")

        book_res = self.service.book_appointment(p_res["patient_id"], doctor["id"], date1, "03:00 PM", "Shield check", requester_id=p_res["patient_id"], requester_role="Patient")
        appt_id = book_res["appointment_id"]

        # Reschedule appointment
        resched_res = self.service.reschedule_appointment(
            appointment_id=appt_id,
            new_date=date2,
            new_time_slot="04:00 PM",
            reason="Diplomatic meeting",
            changed_by="Diana Prince",
            requester_id=p_res["patient_id"],
            requester_role="Patient"
        )
        self.assertTrue(resched_res["success"])

        appt = self.service.get_appointment_by_id(appt_id)
        self.assertEqual(appt["status"], "Rescheduled")
        self.assertEqual(appt["appointment_date"], date2)
        self.assertEqual(appt["time_slot"], "04:00 PM")

    # -------------------------------------------------------------------------
    # 8. Role-Based Data Isolation & History Audit
    # -------------------------------------------------------------------------
    def test_08_role_isolation_and_audit_history(self):
        patients = self.service.list_patients()
        doctors = self.service.list_doctors()

        # Patient view only returns that patient's appointments
        p1 = patients[0]
        p1_appts = self.service.get_appointments(requester_id=p1["id"], requester_role="Patient")
        for a in p1_appts:
            self.assertEqual(a["patient_id"], p1["id"])

        # Doctor view only returns that doctor's appointments
        d1 = doctors[0]
        d1_appts = self.service.get_appointments(requester_id=d1["id"], requester_role="Doctor")
        for a in d1_appts:
            self.assertEqual(a["doctor_id"], d1["id"])

        # Admin view returns all appointments
        admin_appts = self.service.get_appointments(requester_role="Admin")
        self.assertGreaterEqual(len(admin_appts), len(p1_appts))

        # Check audit trail logs
        audit_logs = self.service.get_appointment_history_logs(requester_role="Admin")
        self.assertGreater(len(audit_logs), 0)

    # -------------------------------------------------------------------------
    # 9. Database Persistence & Consistency Across Restarts
    # -------------------------------------------------------------------------
    def test_09_database_persistence_across_restarts(self):
        # Create a fresh service instance targeting the same DB
        new_service_instance = HealthcareService(TEST_DB_PATH)
        patients = new_service_instance.list_patients()
        doctors = new_service_instance.list_doctors()
        appts = new_service_instance.get_appointments(requester_role="Admin")

        self.assertGreater(len(patients), 0)
        self.assertGreater(len(doctors), 0)
        self.assertGreater(len(appts), 0)

        # Check system summary
        summary = new_service_instance.get_system_summary()
        self.assertEqual(summary["patients"], len(patients))
        self.assertEqual(summary["doctors"], len(doctors))

if __name__ == "__main__":
    unittest.main()
