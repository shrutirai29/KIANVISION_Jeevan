import re
from datetime import datetime, date

EMAIL_REGEX = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
PHONE_REGEX = r"^\+?[0-9]{10,15}$"

VALID_GENDERS = ["Male", "Female", "Other"]
VALID_ROLES = ["Admin", "Doctor", "Patient"]
VALID_STATUSES = ["Scheduled", "Completed", "Cancelled", "Rescheduled"]
TIME_SLOTS = [
    "09:00 AM", "10:00 AM", "11:00 AM",
    "01:00 PM", "02:00 PM", "03:00 PM", "04:00 PM", "05:00 PM"
]

def validate_name(name: str) -> tuple[bool, str]:
    if not name or not name.strip():
        return False, "Name cannot be empty."
    if len(name.strip()) < 2:
        return False, "Name must be at least 2 characters long."
    return True, name.strip()

def validate_email(email: str) -> tuple[bool, str]:
    if not email or not re.match(EMAIL_REGEX, email.strip()):
        return False, "Invalid email address format (e.g., user@example.com)."
    return True, email.strip().lower()

def validate_phone(phone: str) -> tuple[bool, str]:
    cleaned = re.sub(r"[\s\-\(\)]", "", phone.strip()) if phone else ""
    if not re.match(PHONE_REGEX, cleaned):
        return False, "Phone number must contain 10 to 15 digits."
    return True, cleaned

def validate_age(age) -> tuple[bool, str | int]:
    try:
        age_int = int(age)
        if age_int <= 0 or age_int > 125:
            return False, "Age must be between 1 and 125."
        return True, age_int
    except (ValueError, TypeError):
        return False, "Age must be a valid positive integer."

def validate_gender(gender: str) -> tuple[bool, str]:
    if not gender:
        return False, "Gender is required."
    for g in VALID_GENDERS:
        if g.lower() == gender.strip().lower():
            return True, g
    return False, f"Gender must be one of: {', '.join(VALID_GENDERS)}"

def validate_role(role: str) -> tuple[bool, str]:
    if not role:
        return False, "Role is required."
    for r in VALID_ROLES:
        if r.lower() == role.strip().lower():
            return True, r
    return False, "Unauthorized role attempting an operation."

def validate_experience(exp) -> tuple[bool, str | int]:
    try:
        exp_int = int(exp)
        if exp_int < 0 or exp_int > 70:
            return False, "Experience must be between 0 and 70 years."
        return True, exp_int
    except (ValueError, TypeError):
        return False, "Experience must be a valid non-negative integer."

def validate_date(date_str: str, allow_past: bool = False) -> tuple[bool, str]:
    if not date_str or not date_str.strip():
        return False, "Appointment date is required."
    try:
        parsed_date = datetime.strptime(date_str.strip(), "%Y-%m-%d").date()
        if not allow_past and parsed_date < date.today():
            return False, f"Appointment date cannot be in the past (Today is {date.today()})."
        return True, parsed_date.strftime("%Y-%m-%d")
    except ValueError:
        return False, "Invalid date format. Expected YYYY-MM-DD (e.g., 2026-11-20)."

def validate_time_slot(time_slot: str) -> tuple[bool, str]:
    if not time_slot or not time_slot.strip():
        return False, "Time slot is required."
    cleaned = time_slot.strip().upper()
    for slot in TIME_SLOTS:
        if slot.upper() == cleaned:
            return True, slot
    return False, f"Invalid time slot. Allowed slots: {', '.join(TIME_SLOTS)}"

def validate_password(password: str, min_length: int = 6) -> tuple[bool, str]:
    if not password or len(password.strip()) < min_length:
        return False, f"Password must be at least {min_length} characters long."
    return True, password.strip()

def validate_text(text: str, field_name: str = "Input", min_len: int = 1, max_len: int = 2000) -> tuple[bool, str]:
    if not text or not text.strip():
        return False, f"{field_name} cannot be empty."
    clean = text.strip()
    if len(clean) < min_len:
        return False, f"{field_name} must be at least {min_len} characters."
    if len(clean) > max_len:
        return False, f"{field_name} cannot exceed {max_len} characters."
    return True, clean

