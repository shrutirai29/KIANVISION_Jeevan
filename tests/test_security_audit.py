import unittest
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import app
from database import init_db
from services import HealthcareService

TEST_SECURITY_DB = os.path.join(os.path.dirname(__file__), "test_security.db")

class TestSecurityHardening(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.path.exists(TEST_SECURITY_DB):
            try:
                os.remove(TEST_SECURITY_DB)
            except Exception:
                pass
        init_db(TEST_SECURITY_DB, seed=True)
        import app as flask_app
        cls.service = HealthcareService(TEST_SECURITY_DB)
        flask_app.service = cls.service
        flask_app.app.config["TESTING"] = False  # Enable CSRF and live security filters
        cls.client = flask_app.app.test_client()

    @classmethod
    def tearDownClass(cls):
        if os.path.exists(TEST_SECURITY_DB):
            try:
                os.remove(TEST_SECURITY_DB)
            except Exception:
                pass

    def test_01_spoofed_admin_header_blocked(self):
        """Unauthenticated request sending X-User-Role: Admin must be rejected with 403 Forbidden."""
        res = self.client.get(
            "/api/admin/analytics",
            headers={"X-User-Role": "Admin", "X-User-Id": "1", "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
        )
        self.assertEqual(res.status_code, 403)
        data = res.get_json()
        self.assertIn("Forbidden", data.get("error", ""))

    def test_02_unauthenticated_request_rejected(self):
        """Unauthenticated request without headers returns 401."""
        res = self.client.get(
            "/api/admin/analytics",
            headers={"User-Agent": "Mozilla/5.0"}
        )
        self.assertEqual(res.status_code, 401)

    def test_03_patient_cross_data_isolation(self):
        """Logged in patient cannot view another patient's profile."""
        # Log in as patient 1
        login_res = self.client.post("/api/auth/login", json={"role": "Patient", "identifier": "1", "password": "password123"},
                                     headers={"User-Agent": "Mozilla/5.0"})
        self.assertEqual(login_res.status_code, 200)

        # Try to read patient 2's profile
        res = self.client.get("/api/patients/2", headers={"User-Agent": "Mozilla/5.0"})
        self.assertEqual(res.status_code, 403)
        self.assertIn("Cannot access other patient records", res.get_json().get("error", ""))

    def test_04_patient_cannot_complete_consultation(self):
        """Logged in patient cannot complete an appointment."""
        # Patient session active from test_03
        res = self.client.post(
            "/api/appointments/1/complete",
            json={"diagnosis": "Hacked", "csrf_token": "any"},
            headers={"User-Agent": "Mozilla/5.0"}
        )
        self.assertEqual(res.status_code, 403)

    def test_05_csrf_enforcement_on_active_session(self):
        """State-changing requests with invalid CSRF token are blocked."""
        # Log in as doctor
        login_res = self.client.post("/api/auth/login", json={"role": "Doctor", "identifier": "1", "password": "password123"},
                                     headers={"User-Agent": "Mozilla/5.0"})
        self.assertEqual(login_res.status_code, 200)

        # Attempt cancellation without valid CSRF
        res = self.client.post(
            "/api/appointments/1/cancel",
            json={"reason": "Testing CSRF"},
            headers={"User-Agent": "Mozilla/5.0", "X-CSRF-Token": "invalid_fake_csrf_token"}
        )
        self.assertEqual(res.status_code, 403)
        self.assertIn("CSRF", res.get_json().get("error", ""))

    def test_06_password_change_security(self):
        """User can change their password after verifying current password."""
        # Valid doctor session active
        csrf = self.client.get("/api/auth/csrf", headers={"User-Agent": "Mozilla/5.0"}).get_json()["csrf_token"]

        # Wrong current password fails
        res_fail = self.client.post(
            "/api/auth/change-password",
            json={"current_password": "wrong_password", "new_password": "newpassword123", "csrf_token": csrf},
            headers={"User-Agent": "Mozilla/5.0", "X-CSRF-Token": csrf}
        )
        self.assertEqual(res_fail.status_code, 400)
        self.assertIn("does not match", res_fail.get_json().get("error", ""))

        # Correct current password succeeds
        res_ok = self.client.post(
            "/api/auth/change-password",
            json={"current_password": "password123", "new_password": "newpassword123", "csrf_token": csrf},
            headers={"User-Agent": "Mozilla/5.0", "X-CSRF-Token": csrf}
        )
        self.assertEqual(res_ok.status_code, 200)
        self.assertTrue(res_ok.get_json()["success"])

if __name__ == "__main__":
    unittest.main()
