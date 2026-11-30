import os
import secrets
import time
from datetime import datetime, date, timedelta
from functools import wraps

from flask import Flask, render_template, request, jsonify, session, Response
from database import init_db
from services import HealthcareService, DEFAULT_ADMIN_PASSWORD, DEFAULT_ADMIN_EMAIL
import validators

app = Flask(__name__)

# Production Startup Guard & Security Configuration
_DEFAULT_DEV_SECRET = "jeevan-enterprise-healthcare-secret-key-2026"
_env_mode = os.environ.get("FLASK_ENV", "development").strip().lower()
_secret_key = os.environ.get("SECRET_KEY", "").strip()
_insecure_secrets = {
    "",
    _DEFAULT_DEV_SECRET,
    "change_this_to_a_random_secure_hex_key_in_production",
    "secret",
    "dev",
}

if _env_mode == "production":
    if _secret_key in _insecure_secrets or len(_secret_key) < 16:
        raise RuntimeError(
            "Production startup refused: SECRET_KEY must be set to a strong, non-placeholder value (>= 16 chars)."
        )
    if DEFAULT_ADMIN_PASSWORD in {"", "admin123", "change_this_demo_password_in_production"} or len(DEFAULT_ADMIN_PASSWORD) < 8:
        raise RuntimeError(
            "Production startup refused: ADMIN_PASSWORD must be set to a strong non-default password (>= 8 chars)."
        )

app.config["SECRET_KEY"] = _secret_key or _DEFAULT_DEV_SECRET
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(hours=8)
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = _env_mode == "production"
app.config["MAX_CONTENT_LENGTH"] = 1 * 1024 * 1024  # 1 MB request size limit

# Initialize DB and migrations on start
init_db()
service = HealthcareService()

# -----------------------------------------------------------------------------
# Rate Limiting for Authentication (In-Memory IP & Identifier tracking)
# -----------------------------------------------------------------------------
FAILED_ATTEMPTS = {}  # key: ip_or_ident, value: [timestamps]
RATE_LIMIT_WINDOW_SECS = 300  # 5 minutes
MAX_FAILED_ATTEMPTS = 5

def is_rate_limited(identifier: str) -> bool:
    now = time.time()
    attempts = FAILED_ATTEMPTS.get(identifier, [])
    # Filter attempts within current window
    valid_attempts = [t for t in attempts if now - t < RATE_LIMIT_WINDOW_SECS]
    FAILED_ATTEMPTS[identifier] = valid_attempts
    return len(valid_attempts) >= MAX_FAILED_ATTEMPTS

def record_failed_attempt(identifier: str):
    now = time.time()
    attempts = FAILED_ATTEMPTS.get(identifier, [])
    attempts.append(now)
    FAILED_ATTEMPTS[identifier] = attempts

def clear_failed_attempts(identifier: str):
    if identifier in FAILED_ATTEMPTS:
        FAILED_ATTEMPTS.pop(identifier, None)

# -----------------------------------------------------------------------------
# CSRF Token Management
# -----------------------------------------------------------------------------
def get_or_create_csrf_token() -> str:
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(24)
    return session["csrf_token"]

def verify_csrf():
    """Verify CSRF token for state-changing requests when session is active."""
    if app.config.get("TESTING"):
        return True
    # Login, logout, and public patient registration do not require prior CSRF token
    if request.path in ["/api/auth/login", "/api/auth/logout"] or (request.path == "/api/patients" and request.method == "POST"):
        return True
    if request.method in ["POST", "PUT", "PATCH", "DELETE"]:
        if "user_id" in session:
            client_csrf = (
                request.headers.get("X-CSRF-Token")
                or (request.is_json and request.get_json(silent=True) and request.get_json(silent=True).get("csrf_token"))
                or request.form.get("csrf_token")
            )
            session_csrf = session.get("csrf_token")
            if not client_csrf or not session_csrf or not secrets.compare_digest(str(client_csrf), str(session_csrf)):
                return False
    return True

# -----------------------------------------------------------------------------
# Authentication & Identity Extraction (Strict Server-Side Session Driven)
# -----------------------------------------------------------------------------
def get_current_user_context():
    """
    Extract authenticated requester context.
    Identity is obtained ONLY from verified Flask server-side session.
    Client-controlled headers (X-User-Role, X-User-Id) are never trusted for authorization.
    """
    if "user_role" in session and "user_id" in session:
        return session.get("user_role"), session.get("user_id")
    return None, None

def has_spoofed_identity_headers() -> bool:
    """Detect unauthenticated attempts to inject client-controlled identity headers."""
    return bool(
        request.headers.get("X-User-Role")
        or request.headers.get("X-User-Id")
        or (request.is_json and request.get_json(silent=True) and request.get_json(silent=True).get("requester_role"))
    )

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        role, user_id = get_current_user_context()
        if not role or user_id is None:
            if has_spoofed_identity_headers():
                return jsonify({"error": "Forbidden: Client-controlled identity headers are untrusted and rejected.", "success": False}), 403
            return jsonify({"error": "Authentication required. Please sign in to proceed.", "success": False}), 401
        if not _is_session_account_active(role, user_id):
            session.clear()
            return jsonify({"error": "Account is inactive or no longer exists.", "success": False}), 401
        return f(*args, **kwargs)
    return decorated_function

def _is_session_account_active(role: str, user_id) -> bool:
    r = (role or "").lower()
    if r == "admin":
        return True
    if r == "doctor":
        doc = service.get_doctor_by_id(user_id)
        return bool(doc and doc.get("is_active") != 0)
    if r == "patient":
        pat = service.get_patient_by_id(user_id)
        return bool(pat and pat.get("status") != "Inactive")
    return False

def role_required(allowed_roles: list):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            role, user_id = get_current_user_context()
            if not role or user_id is None:
                if has_spoofed_identity_headers():
                    return jsonify({"error": "Forbidden: Client-controlled identity headers are untrusted and rejected.", "success": False}), 403
                return jsonify({"error": "Authentication required.", "success": False}), 401
            if not _is_session_account_active(role, user_id):
                session.clear()
                return jsonify({"error": "Account is inactive or no longer exists.", "success": False}), 401

            norm_role = role.capitalize()
            norm_allowed = [r.capitalize() for r in allowed_roles]
            if norm_role not in norm_allowed:
                return jsonify({"error": f"Access denied. Requires one of roles: {', '.join(allowed_roles)}.", "success": False}), 403

            return f(*args, **kwargs)
        return decorated_function
    return decorator

# -----------------------------------------------------------------------------
# Global Security Filter: CSRF Enforcement
# -----------------------------------------------------------------------------
@app.before_request
def csrf_protect():
    if not verify_csrf():
        return jsonify({"error": "Invalid or missing CSRF token. Request rejected.", "success": False}), 403

@app.after_request
def apply_security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response

# -----------------------------------------------------------------------------
# Web Page Route
# -----------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")

# -----------------------------------------------------------------------------
# Authentication Endpoints
# -----------------------------------------------------------------------------
@app.route("/api/auth/csrf", methods=["GET"])
def get_csrf():
    """Return CSRF token for current session."""
    token = get_or_create_csrf_token()
    return jsonify({"csrf_token": token})

@app.route("/api/auth/change-password", methods=["POST"])
@login_required
def auth_change_password():
    data = request.get_json(silent=True) or {}
    role, user_id = get_current_user_context()
    current_pw = data.get("current_password", "")
    new_pw = data.get("new_password", "")

    res = service.change_password(
        role=role,
        user_id=user_id,
        current_password=current_pw,
        new_password=new_pw
    )
    status_code = 200 if res["success"] else 400
    return jsonify(res), status_code

@app.route("/api/auth/login", methods=["POST"])
def auth_login():
    client_ip = request.remote_addr or "unknown"
    data = request.json or {}
    role = data.get("role", "")
    identifier = data.get("identifier", "")
    password = data.get("password", "")

    rate_key = f"{client_ip}:{identifier}"
    if is_rate_limited(rate_key):
        return jsonify({
            "success": False,
            "error": "Too many failed login attempts. Please wait 5 minutes before trying again."
        }), 429

    res = service.authenticate_user(role, identifier, password)
    if not res["success"]:
        record_failed_attempt(rate_key)
        return jsonify(res), 401

    # Login succeeded: clear rate limiter and establish server-side session
    clear_failed_attempts(rate_key)
    session.clear()
    session.permanent = True
    session["user_role"] = res["role"]
    session["user_id"] = res["user"]["id"]
    session["user_name"] = res["user"]["name"]
    csrf_token = get_or_create_csrf_token()

    res["csrf_token"] = csrf_token
    return jsonify(res), 200

@app.route("/api/auth/logout", methods=["POST"])
def auth_logout():
    session.clear()
    return jsonify({"success": True, "message": "Successfully logged out."}), 200

@app.route("/api/auth/me", methods=["GET"])
def auth_me():
    """Retrieve currently authenticated session info."""
    role, user_id = get_current_user_context()
    if not role or user_id is None:
        return jsonify({"authenticated": False}), 200

    user_info = None
    if role.lower() == "admin":
        user_info = {"id": 0, "name": "Hospital Administrator", "email": DEFAULT_ADMIN_EMAIL, "role": "Admin"}
    elif role.lower() == "doctor":
        user_info = service.get_doctor_by_id(user_id)
        if user_info:
            user_info.pop("password_hash", None)
    elif role.lower() == "patient":
        user_info = service.get_patient_by_id(user_id)
        if user_info:
            user_info.pop("password_hash", None)

    if not user_info or not _is_session_account_active(role, user_id):
        session.clear()
        return jsonify({"authenticated": False}), 200

    return jsonify({
        "authenticated": True,
        "role": role,
        "user": user_info,
        "csrf_token": get_or_create_csrf_token()
    }), 200

# -----------------------------------------------------------------------------
# In-App Notification Endpoints
# -----------------------------------------------------------------------------
@app.route("/api/notifications", methods=["GET"])
@login_required
def get_notifications():
    role, user_id = get_current_user_context()
    unread_only = request.args.get("unread", "0") == "1"
    notifs = service.get_notifications(role, user_id, unread_only=unread_only)
    return jsonify(notifs)

@app.route("/api/notifications/<int:notification_id>/read", methods=["POST"])
@login_required
def mark_notification_read(notification_id):
    if not verify_csrf():
        return jsonify({"error": "Invalid or missing CSRF token", "success": False}), 403
    role, user_id = get_current_user_context()
    success = service.mark_notification_as_read(notification_id, recipient_role=role, recipient_id=user_id)
    return jsonify({"success": success})

@app.route("/api/notifications/read-all", methods=["POST"])
@login_required
def mark_all_notifications_read():
    if not verify_csrf():
        return jsonify({"error": "Invalid or missing CSRF token", "success": False}), 403
    role, user_id = get_current_user_context()
    success = service.mark_all_notifications_read(recipient_role=role, recipient_id=user_id)
    return jsonify({"success": success})

# -----------------------------------------------------------------------------
# System Summary & Hospital Analytics
# -----------------------------------------------------------------------------
@app.route("/api/summary", methods=["GET"])
@role_required(["Admin"])
def get_summary():
    stats = service.get_system_summary()
    return jsonify(stats)

@app.route("/api/admin/analytics", methods=["GET"])
@role_required(["Admin"])
def get_admin_analytics():
    stats = service.get_system_summary()
    return jsonify(stats)

@app.route("/api/admin/export/appointments", methods=["GET"])
@role_required(["Admin"])
def export_appointments_csv():
    csv_data = service.export_appointments_csv()
    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment;filename=jeevan_appointments_{date.today()}.csv"}
    )

@app.route("/api/admin/export/audit", methods=["GET"])
@role_required(["Admin"])
def export_audit_csv():
    csv_data = service.export_audit_logs_csv()
    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment;filename=jeevan_audit_trail_{date.today()}.csv"}
    )

# -----------------------------------------------------------------------------
# Doctor Endpoints
# -----------------------------------------------------------------------------
@app.route("/api/doctors", methods=["GET"])
def get_doctors():
    query = request.args.get("q", "").strip()
    include_inactive = request.args.get("include_inactive", "0") == "1"
    role, _ = get_current_user_context()
    if include_inactive and role and role.lower() == "admin":
        doctors = service.list_doctors(include_inactive=True)
    elif query:
        doctors = service.search_doctors(query)
    else:
        doctors = service.list_doctors(include_inactive=False)
    return jsonify(doctors)

@app.route("/api/doctors/<int:doctor_id>", methods=["GET"])
def get_doctor_details(doctor_id):
    doc = service.get_doctor_by_id(doctor_id)
    if not doc:
        return jsonify({"error": "Doctor not found"}), 404
    safe_doc = dict(doc)
    safe_doc.pop("password_hash", None)
    return jsonify(safe_doc)

@app.route("/api/doctors", methods=["POST"])
@role_required(["Admin"])
def add_doctor():
    if not verify_csrf():
        return jsonify({"error": "Invalid or missing CSRF token", "success": False}), 403
    data = request.json or {}
    role, user_id = get_current_user_context()
    res = service.add_doctor(
        name=data.get("name", ""),
        specialization=data.get("specialization", ""),
        experience=data.get("experience", ""),
        contact=data.get("contact", ""),
        requester_role=role,
        qualifications=data.get("qualifications", "MD, MBBS"),
        bio=data.get("bio", ""),
        certifications=data.get("certifications", ""),
        password=data.get("password", "password123")
    )
    if not res["success"]:
        status_code = 403 if "Unauthorized" in res["error"] else 400
    else:
        status_code = 201
    return jsonify(res), status_code

@app.route("/api/doctors/<int:doctor_id>/schedule", methods=["PUT"])
@role_required(["Admin"])
def update_doctor_schedule(doctor_id):
    if not verify_csrf():
        return jsonify({"error": "Invalid or missing CSRF token", "success": False}), 403
    data = request.json or {}
    role, _ = get_current_user_context()
    try:
        slot_dur = int(data.get("slot_duration_mins", 60))
    except (ValueError, TypeError):
        return jsonify({"error": "Invalid slot_duration_mins value.", "success": False}), 400
    res = service.update_doctor_schedule(
        doctor_id=doctor_id,
        working_hours_start=data.get("working_hours_start", "09:00 AM"),
        working_hours_end=data.get("working_hours_end", "05:00 PM"),
        slot_duration_mins=slot_dur,
        requester_role=role
    )
    status_code = 200 if res["success"] else 400
    return jsonify(res), status_code

@app.route("/api/doctors/<int:doctor_id>/status", methods=["PUT"])
@role_required(["Admin"])
def update_doctor_status(doctor_id):
    if not verify_csrf():
        return jsonify({"error": "Invalid or missing CSRF token", "success": False}), 403
    data = request.json or {}
    try:
        is_active = int(data.get("is_active", 1))
    except (ValueError, TypeError):
        return jsonify({"error": "Invalid is_active value.", "success": False}), 400
    role, _ = get_current_user_context()
    res = service.update_doctor_status(doctor_id, is_active, requester_role=role)
    status_code = 200 if res["success"] else 400
    return jsonify(res), status_code

@app.route("/api/doctors/<int:doctor_id>/profile", methods=["PUT"])
@role_required(["Doctor", "Admin"])
def update_doctor_profile(doctor_id):
    if not verify_csrf():
        return jsonify({"error": "Invalid or missing CSRF token", "success": False}), 403
    data = request.json or {}
    role, user_id = get_current_user_context()
    if role.lower() == "doctor" and int(user_id) != int(doctor_id):
        return jsonify({"error": "Unauthorized: Doctors can only edit their own profile.", "success": False}), 403
    res = service.update_doctor_profile(
        doctor_id=doctor_id,
        specialization=data.get("specialization"),
        experience=data.get("experience"),
        contact=data.get("contact"),
        qualifications=data.get("qualifications"),
        bio=data.get("bio"),
        certifications=data.get("certifications"),
        requester_role=role
    )
    status_code = 200 if res["success"] else 400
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
@role_required(["Admin"])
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
        gender=data.get("gender", ""),
        password=data.get("password", "password123")
    )
    status_code = 201 if res["success"] else 400
    return jsonify(res), status_code

@app.route("/api/patients/me", methods=["GET"])
@role_required(["Patient"])
def get_current_patient_profile():
    role, user_id = get_current_user_context()
    patient = service.get_patient_by_id(user_id)
    if not patient:
        return jsonify({"error": "Patient profile not found"}), 404
    safe_pat = dict(patient)
    safe_pat.pop("password_hash", None)
    return jsonify(safe_pat)

@app.route("/api/patients/me", methods=["PUT"])
@role_required(["Patient"])
def update_current_patient_profile():
    if not verify_csrf():
        return jsonify({"error": "Invalid or missing CSRF token", "success": False}), 403
    role, user_id = get_current_user_context()
    data = request.json or {}
    res = service.update_patient_profile(
        patient_id=user_id,
        name=data.get("name"),
        phone=data.get("phone"),
        age=data.get("age"),
        gender=data.get("gender"),
        password=data.get("password"),
        requester_id=user_id,
        requester_role=role
    )
    status_code = 200 if res["success"] else 400
    return jsonify(res), status_code

@app.route("/api/patients/me/prescriptions", methods=["GET"])
@role_required(["Patient"])
def get_current_patient_prescriptions():
    role, user_id = get_current_user_context()
    prescriptions = service.get_patient_prescriptions(user_id, requester_id=user_id, requester_role=role)
    return jsonify(prescriptions)

@app.route("/api/patients/me/records", methods=["GET"])
@role_required(["Patient"])
def get_current_patient_records():
    role, user_id = get_current_user_context()
    records = service.get_past_appointment_records(patient_id=user_id, requester_id=user_id, requester_role=role)
    return jsonify(records)

@app.route("/api/patients/<int:patient_id>", methods=["GET"])
@login_required
def get_patient(patient_id):
    role, user_id = get_current_user_context()
    if role.lower() == "patient" and int(user_id) != int(patient_id):
        return jsonify({"error": "Unauthorized: Cannot access other patient records."}), 403
    if role.lower() == "doctor" and not service.is_patient_assigned_to_doctor(patient_id, user_id):
        return jsonify({"error": "Unauthorized: Patient is not assigned to your clinical care."}), 403
    patient = service.get_patient_by_id(patient_id)
    if not patient:
        return jsonify({"error": "Patient not found"}), 404
    safe_pat = dict(patient)
    safe_pat.pop("password_hash", None)
    return jsonify(safe_pat)

@app.route("/api/patients/<int:patient_id>/status", methods=["PUT"])
@role_required(["Admin"])
def update_patient_status(patient_id):
    if not verify_csrf():
        return jsonify({"error": "Invalid or missing CSRF token", "success": False}), 403
    data = request.json or {}
    status = data.get("status", "Active")
    role, _ = get_current_user_context()
    res = service.update_patient_status(patient_id, status, requester_role=role)
    status_code = 200 if res["success"] else 400
    return jsonify(res), status_code

# -----------------------------------------------------------------------------
# Appointment Endpoints
# -----------------------------------------------------------------------------
@app.route("/api/appointments", methods=["GET"])
@login_required
def get_appointments():
    role, user_id = get_current_user_context()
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
@login_required
def book_appointment():
    if not verify_csrf():
        return jsonify({"error": "Invalid or missing CSRF token", "success": False}), 403
    data = request.json or {}
    role, user_id = get_current_user_context()
    try:
        if role and role.lower() == "patient":
            patient_id_val = int(user_id)
        else:
            patient_id_val = int(data.get("patient_id", 0))
        doctor_id_val = int(data.get("doctor_id", 0))
    except (ValueError, TypeError):
        return jsonify({"error": "Invalid patient_id or doctor_id.", "success": False}), 400

    res = service.book_appointment(
        patient_id=patient_id_val,
        doctor_id=doctor_id_val,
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
@login_required
def cancel_appointment(appointment_id):
    if not verify_csrf():
        return jsonify({"error": "Invalid or missing CSRF token", "success": False}), 403
    data = request.json or {}
    role, user_id = get_current_user_context()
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
@login_required
def reschedule_appointment(appointment_id):
    if not verify_csrf():
        return jsonify({"error": "Invalid or missing CSRF token", "success": False}), 403
    data = request.json or {}
    role, user_id = get_current_user_context()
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
@role_required(["Doctor", "Admin"])
def complete_appointment(appointment_id):
    if not verify_csrf():
        return jsonify({"error": "Invalid or missing CSRF token", "success": False}), 403
    data = request.json or {}
    role, user_id = get_current_user_context()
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
@role_required(["Doctor", "Admin"])
def update_status(appointment_id):
    if not verify_csrf():
        return jsonify({"error": "Invalid or missing CSRF token", "success": False}), 403
    data = request.json or {}
    role, user_id = get_current_user_context()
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

@app.route("/api/appointments/<int:appointment_id>/summary", methods=["GET"])
@login_required
def get_appointment_clinical_summary(appointment_id):
    """
    Downloadable/printable consultation summary with diagnosis, prescription, recommendations,
    and mandatory clinical disclaimer.
    """
    role, user_id = get_current_user_context()
    appt = service.get_appointment_by_id(appointment_id)
    if not appt:
        return jsonify({"error": "Appointment not found"}), 404

    # Authorization verification
    if role.lower() == "patient" and int(user_id) != int(appt["patient_id"]):
        return jsonify({"error": "Unauthorized: Cannot access other patient summaries"}), 403
    elif role.lower() == "doctor" and int(user_id) != int(appt["doctor_id"]):
        return jsonify({"error": "Unauthorized: Cannot access consultations of other doctors"}), 403

    return jsonify({
        "appointment": appt,
        "facility": {
            "name": "Jeevan",
            "tagline": "Care, Connected. Healthcare, Simplified.",
            "emergency_phone": "+1 (800) 555-KIAN",
            "address": "742 Healthcare Boulevard, Medical District"
        },
        "clinical_disclaimer": "This document is an informational consultation record generated by the attending physician for clinical continuity. It does not constitute automated medical advice. In case of acute medical emergencies, contact emergency services immediately."
    })

# -----------------------------------------------------------------------------
# History & Audit Endpoints
# -----------------------------------------------------------------------------
@app.route("/api/history", methods=["GET"])
@login_required
def get_history():
    role, user_id = get_current_user_context()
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
@login_required
def get_past_records():
    role, user_id = get_current_user_context()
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

# -----------------------------------------------------------------------------
# Safe Global Error Handling
# -----------------------------------------------------------------------------
@app.errorhandler(404)
def handle_404(e):
    return jsonify({"error": "Resource not found", "success": False}), 404

@app.errorhandler(405)
def handle_405(e):
    return jsonify({"error": "HTTP Method not allowed", "success": False}), 405

@app.errorhandler(413)
def handle_413(e):
    return jsonify({"error": "Request payload too large (max 1 MB).", "success": False}), 413

@app.errorhandler(500)
def handle_500(e):
    return jsonify({"error": "An internal server error occurred. Please contact hospital support.", "success": False}), 500

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    host = os.environ.get("HOST", "0.0.0.0")
    print("\n" + "=" * 68)
    print(f" Jeevan Web Application running at http://127.0.0.1:{port}")
    print(" Care, Connected. Healthcare, Simplified.")
    print("=" * 68 + "\n")
    app.run(host=host, port=port, debug=False)
