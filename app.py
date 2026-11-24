from flask import Flask, render_template, request, jsonify
from datetime import date
from database import init_db
from services import HealthcareService, DEFAULT_ADMIN_PASSWORD
import validators

app = Flask(__name__)

# Initialize DB and migrations on start
init_db()
service = HealthcareService()

def get_requester_context():
    """Extract requester identity from headers, JSON payload, or query parameters."""
    role = (
        request.headers.get("X-User-Role")
        or (request.is_json and request.json and request.json.get("requester_role"))
        or request.args.get("requester_role")
        or request.args.get("role")
    )
    user_id = (
        request.headers.get("X-User-Id")
        or (request.is_json and request.json and request.json.get("requester_id"))
        or request.args.get("requester_id")
        or request.args.get("user_id")
    )
    try:
        user_id = int(user_id) if user_id is not None and str(user_id).isdigit() else None
    except Exception:
        user_id = None
    return role, user_id

@app.route("/")
def index():
    return render_template("index.html")

# -----------------------------------------------------------------------------
# Authentication Endpoints
# -----------------------------------------------------------------------------
@app.route("/api/auth/login", methods=["POST"])
def auth_login():
    data = request.json or {}
    role = data.get("role", "")
    identifier = data.get("identifier", "")
    password = data.get("password", "")
    res = service.authenticate_user(role, identifier, password)
    status_code = 200 if res["success"] else 401
    return jsonify(res), status_code

# -----------------------------------------------------------------------------
# System Summary
# -----------------------------------------------------------------------------
@app.route("/api/summary", methods=["GET"])
def get_summary():
    stats = service.get_system_summary()
    return jsonify(stats)

# -----------------------------------------------------------------------------
# Doctor Endpoints
# -----------------------------------------------------------------------------
@app.route("/api/doctors", methods=["GET"])
def get_doctors():
    query = request.args.get("q", "").strip()
    doctors = service.search_doctors(query) if query else service.list_doctors()
    return jsonify(doctors)

@app.route("/api/doctors", methods=["POST"])
def add_doctor():
    data = request.json or {}
    role, user_id = get_requester_context()
    res = service.add_doctor(
        name=data.get("name", ""),
        specialization=data.get("specialization", ""),
        experience=data.get("experience", ""),
        contact=data.get("contact", ""),
        requester_role=role
    )
    if not res["success"]:
        status_code = 403 if "Unauthorized" in res["error"] else 400
    else:
        status_code = 201
    return jsonify(res), status_code

@app.route("/api/doctors/<int:doctor_id>/slots", methods=["GET"])
def get_doctor_slots(doctor_id):
    date_str = request.args.get("date", str(date.today()))
    slots = service.get_available_slots(doctor_id, date_str)
    return jsonify({"doctor_id": doctor_id, "date": date_str, "slots": slots})

# -----------------------------------------------------------------------------
# Patient Endpoints
# -----------------------------------------------------------------------------
@app.route("/api/patients", methods=["GET"])
def get_patients():
    patients = service.list_patients()
    return jsonify(patients)

@app.route("/api/patients", methods=["POST"])
def register_patient():
    data = request.json or {}
    res = service.register_patient(
        name=data.get("name", ""),
        email=data.get("email", ""),
        phone=data.get("phone", ""),
        age=data.get("age", ""),
        gender=data.get("gender", "")
    )
    status_code = 201 if res["success"] else 400
    return jsonify(res), status_code

@app.route("/api/patients/<int:patient_id>", methods=["GET"])
def get_patient(patient_id):
    patient = service.get_patient_by_id(patient_id)
    if not patient:
        return jsonify({"error": "Patient not found"}), 404
    return jsonify(patient)

# -----------------------------------------------------------------------------
# Appointment Endpoints
# -----------------------------------------------------------------------------
@app.route("/api/appointments", methods=["GET"])
def get_appointments():
    role, user_id = get_requester_context()
    patient_id = request.args.get("patient_id", type=int)
    doctor_id = request.args.get("doctor_id", type=int)
    status = request.args.get("status")
    timeline = request.args.get("timeline")
    
    appts = service.get_appointments(
        patient_id=patient_id,
        doctor_id=doctor_id,
        status=status,
        timeline=timeline,
        requester_id=user_id,
        requester_role=role
    )
    return jsonify(appts)

@app.route("/api/appointments", methods=["POST"])
def book_appointment():
    data = request.json or {}
    role, user_id = get_requester_context()
    patient_id_val = int(data.get("patient_id", 0))
    res = service.book_appointment(
        patient_id=patient_id_val,
        doctor_id=int(data.get("doctor_id", 0)),
        appointment_date=data.get("appointment_date", ""),
        time_slot=data.get("time_slot", ""),
        notes=data.get("notes", ""),
        booked_by=data.get("booked_by", f"Patient #{user_id or patient_id_val}"),
        requester_id=user_id,
        requester_role=role or "Patient"
    )
    if not res["success"]:
        status_code = 403 if "Unauthorized" in res["error"] else 400
    else:
        status_code = 201
    return jsonify(res), status_code

@app.route("/api/appointments/<int:appointment_id>/cancel", methods=["POST"])
def cancel_appointment(appointment_id):
    data = request.json or {}
    role, user_id = get_requester_context()
    cancelled_by = data.get("cancelled_by", f"{role} (ID #{user_id})" if user_id else (role or "User"))
    reason = data.get("reason", "Cancelled via Portal")
    res = service.cancel_appointment(
        appointment_id=appointment_id,
        reason=reason,
        cancelled_by=cancelled_by,
        requester_id=user_id,
        requester_role=role
    )
    if not res["success"]:
        status_code = 403 if "Unauthorized" in res["error"] else 400
    else:
        status_code = 200
    return jsonify(res), status_code

@app.route("/api/appointments/<int:appointment_id>/reschedule", methods=["POST"])
def reschedule_appointment(appointment_id):
    data = request.json or {}
    role, user_id = get_requester_context()
    new_date = data.get("new_date", "")
    new_time_slot = data.get("new_time_slot", "")
    reason = data.get("reason", "Rescheduled via Portal")
    changed_by = data.get("changed_by", f"{role} (ID #{user_id})" if user_id else (role or "User"))

    res = service.reschedule_appointment(
        appointment_id=appointment_id,
        new_date=new_date,
        new_time_slot=new_time_slot,
        reason=reason,
        changed_by=changed_by,
        requester_id=user_id,
        requester_role=role
    )
    if not res["success"]:
        status_code = 403 if "Unauthorized" in res["error"] else 400
    else:
        status_code = 200
    return jsonify(res), status_code

@app.route("/api/appointments/<int:appointment_id>/complete", methods=["POST"])
def complete_appointment(appointment_id):
    data = request.json or {}
    role, user_id = get_requester_context()
    diagnosis = data.get("diagnosis", "")
    prescription = data.get("prescription", "")
    recommendations = data.get("recommendations", "")
    changed_by = data.get("changed_by", f"Doctor #{user_id}" if user_id else (role or "Doctor"))

    res = service.complete_appointment(
        appointment_id=appointment_id,
        diagnosis=diagnosis,
        prescription=prescription,
        recommendations=recommendations,
        changed_by=changed_by,
        requester_id=user_id,
        requester_role=role
    )
    if not res["success"]:
        status_code = 403 if "Unauthorized" in res["error"] else 400
    else:
        status_code = 200
    return jsonify(res), status_code

@app.route("/api/appointments/<int:appointment_id>/status", methods=["POST"])
def update_status(appointment_id):
    data = request.json or {}
    role, user_id = get_requester_context()
    new_status = data.get("status", "")
    changed_by = data.get("changed_by", f"{role} (ID #{user_id})" if user_id else (role or "System"))
    reason = data.get("reason", "")
    new_date = data.get("new_date")
    new_time_slot = data.get("new_time_slot")
    diagnosis = data.get("diagnosis", "")
    prescription = data.get("prescription", "")
    recommendations = data.get("recommendations", "")

    res = service.update_appointment_status(
        appointment_id=appointment_id,
        new_status=new_status,
        changed_by=changed_by,
        reason=reason,
        new_date=new_date,
        new_time_slot=new_time_slot,
        diagnosis=diagnosis,
        prescription=prescription,
        recommendations=recommendations,
        requester_id=user_id,
        requester_role=role
    )
    if not res["success"]:
        status_code = 403 if "Unauthorized" in res["error"] else 400
    else:
        status_code = 200
    return jsonify(res), status_code

# -----------------------------------------------------------------------------
# History & Audit Endpoints
# -----------------------------------------------------------------------------
@app.route("/api/history", methods=["GET"])
def get_history():
    role, user_id = get_requester_context()
    appointment_id = request.args.get("appointment_id", type=int)
    patient_id = request.args.get("patient_id", type=int)
    doctor_id = request.args.get("doctor_id", type=int)

    logs = service.get_appointment_history_logs(
        appointment_id=appointment_id,
        patient_id=patient_id,
        doctor_id=doctor_id,
        requester_id=user_id,
        requester_role=role
    )
    return jsonify(logs)

@app.route("/api/history/past", methods=["GET"])
def get_past_records():
    role, user_id = get_requester_context()
    patient_id = request.args.get("patient_id", type=int)
    doctor_id = request.args.get("doctor_id", type=int)

    records = service.get_past_appointment_records(
        patient_id=patient_id,
        doctor_id=doctor_id,
        requester_id=user_id,
        requester_role=role
    )
    return jsonify(records)

@app.route("/api/time-slots", methods=["GET"])
def get_time_slots():
    return jsonify(validators.TIME_SLOTS)

if __name__ == "__main__":
    print("\n" + "=" * 60)
    print(" Smart Healthcare Web App running at http://127.0.0.1:5000")
    print("=" * 60 + "\n")
    app.run(host="0.0.0.0", port=5000, debug=True)
