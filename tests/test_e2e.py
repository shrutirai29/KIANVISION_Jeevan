import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import app
from datetime import date, timedelta

def run_e2e_flow():
    client = app.test_client()

    print("=== STEP 1: PATIENT REGISTRATION ===")
    reg_payload = {
        "name": "Elena Rostova",
        "email": "elena.rostova@example.com",
        "phone": "+1-555-019-4819",
        "age": 29,
        "gender": "Female"
    }
    res = client.post("/api/patients", json=reg_payload)
    data = res.get_json()
    if res.status_code == 400 and "already exists" in data.get("error", ""):
        # Fetch existing by logging in as the patient
        res_login = client.post("/api/auth/login", json={"role": "Patient", "identifier": reg_payload["email"], "password": "password123"})
        assert res_login.status_code == 200, f"Fallback login failed: {res_login.get_json()}"
        p_id = res_login.get_json()["user"]["id"]
    else:
        assert res.status_code == 201, f"Registration failed: {data}"
        p_id = data["patient_id"]
    print(f"[✓] Patient Registered with ID: #{p_id}")

    print("\n=== STEP 2: PATIENT LOGIN ===")
    res = client.post("/api/auth/login", json={"role": "Patient", "identifier": "elena.rostova@example.com", "password": "password123"})
    assert res.status_code == 200, f"Patient login failed: {res.get_json()}"
    patient_info = res.get_json()["user"]
    patient_csrf = res.get_json()["csrf_token"]
    print(f"[✓] Logged in successfully as: {patient_info['name']} (ID: #{patient_info['id']})")

    print("\n=== STEP 3: SEARCH DOCTOR ===")
    res = client.get("/api/doctors?q=cardiology")
    assert res.status_code == 200
    docs = res.get_json()
    assert len(docs) > 0, "No cardiology doctor found"
    doc = docs[0]
    d_id = doc["id"]
    print(f"[✓] Found Doctor: {doc['name']} (ID: #{d_id}, Specialty: {doc['specialization']})")

    print("\n=== STEP 4: BOOK APPOINTMENT ===")
    import time
    offset = 15 + int(time.time() % 30)
    target_date = (date.today() + timedelta(days=offset)).strftime("%Y-%m-%d")
    res_slots = client.get(f"/api/doctors/{d_id}/slots?date={target_date}")
    avail_slots = [s["slot"] for s in res_slots.get_json().get("slots", []) if s.get("available")]
    target_slot = avail_slots[0] if avail_slots else "02:00 PM"

    book_payload = {
        "patient_id": p_id,
        "doctor_id": d_id,
        "appointment_date": target_date,
        "time_slot": target_slot,
        "notes": "Mild chest discomfort after strenuous exercise"
    }
    res = client.post("/api/appointments", json=book_payload, headers={"X-CSRF-Token": patient_csrf})
    assert res.status_code == 201, f"Booking failed: {res.get_json()}"
    appt_id = res.get_json()["appointment_id"]
    print(f"[✓] Booked Appointment #{appt_id} on {target_date} at {target_slot}")

    print("\n=== STEP 5: DOCTOR LOGIN ===")
    res = client.post("/api/auth/login", json={"role": "Doctor", "identifier": str(d_id), "password": "password123"})
    assert res.status_code == 200
    doc_info = res.get_json()["user"]
    doc_csrf = res.get_json()["csrf_token"]
    print(f"[✓] Doctor Logged in: {doc_info['name']}")

    print("\n=== STEP 6: DOCTOR VIEWS APPOINTMENT IN QUEUE ===")
    res = client.get(f"/api/appointments?doctor_id={d_id}&timeline=upcoming", headers={"X-User-Role": "Doctor", "X-User-Id": str(d_id)})
    assert res.status_code == 200
    queue = res.get_json()
    matching = [a for a in queue if a["id"] == appt_id]
    assert len(matching) == 1, "Appointment not found in doctor queue"
    print(f"[✓] Doctor verified appointment #{appt_id}: Patient {matching[0]['patient_name']} | Symptoms: {matching[0]['notes']}")

    print("\n=== STEP 7: COMPLETE CONSULTATION & RECORD CLINICAL NOTES ===")
    complete_payload = {
        "diagnosis": "Exercise-induced musculoskeletal strain, non-cardiac",
        "prescription": "Ibuprofen 400mg with meals TDS for 3 days; Topical menthol gel",
        "recommendations": "Rest from heavy upper-body workouts for 5 days; Gentle stretching; Re-evaluate if pain persists"
    }
    res = client.post(f"/api/appointments/{appt_id}/complete", json=complete_payload, headers={"X-CSRF-Token": doc_csrf})
    assert res.status_code == 200, f"Complete consultation failed: {res.get_json()}"
    print("[✓] Consultation completed and clinical notes saved.")

    print("\n=== STEP 8: PATIENT VIEWS CLINICAL NOTES IN HISTORY ===")
    res_p_relogin = client.post("/api/auth/login", json={"role": "Patient", "identifier": "elena.rostova@example.com", "password": "password123"})
    assert res_p_relogin.status_code == 200
    res = client.get(f"/api/appointments?patient_id={p_id}&timeline=previous")
    assert res.status_code == 200
    past_appts = res.get_json()
    patient_appt = [a for a in past_appts if a["id"] == appt_id][0]
    assert patient_appt["status"] == "Completed"
    assert patient_appt["diagnosis"] == complete_payload["diagnosis"]
    assert patient_appt["prescription"] == complete_payload["prescription"]
    assert patient_appt["recommendations"] == complete_payload["recommendations"]
    print("[✓] Patient successfully retrieved completed clinical notes from history:")
    print("      Diagnosis:      ", patient_appt["diagnosis"])
    print("      Prescription:   ", patient_appt["prescription"])
    print("      Recommendations:", patient_appt["recommendations"])

    print("\n=======================================================")
    print("  ALL 8 END-TO-END FLOW STEPS VERIFIED & PASSED!")
    print("=======================================================\n")

if __name__ == "__main__":
    run_e2e_flow()
