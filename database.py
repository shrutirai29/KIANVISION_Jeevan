import sqlite3
import os
from datetime import datetime, date
from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def resolve_db_path(raw_path: str = None) -> str:
    env_path = raw_path or os.environ.get("DATABASE_PATH", "healthcare.db")
    if env_path == ":memory:" or os.path.isabs(env_path):
        return env_path
    return os.path.join(BASE_DIR, env_path)

DEFAULT_DB_PATH = resolve_db_path()

def get_connection(db_path: str = None):
    target_path = resolve_db_path(db_path) if db_path else resolve_db_path()
    conn = sqlite3.connect(target_path, timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    if target_path != ":memory:":
        conn.execute("PRAGMA journal_mode = WAL;")
    return conn

def migrate_db(conn):
    """Safely apply schema migrations without data loss for existing databases."""
    cursor = conn.cursor()
    
    # 1. Check appointments table columns
    cursor.execute("PRAGMA table_info(appointments);")
    appts_cols = {row["name"] for row in cursor.fetchall()}
    if "diagnosis" not in appts_cols:
        cursor.execute("ALTER TABLE appointments ADD COLUMN diagnosis TEXT DEFAULT '';")
    if "prescription" not in appts_cols:
        cursor.execute("ALTER TABLE appointments ADD COLUMN prescription TEXT DEFAULT '';")
    if "recommendations" not in appts_cols:
        cursor.execute("ALTER TABLE appointments ADD COLUMN recommendations TEXT DEFAULT '';")
    if "cancellation_reason" not in appts_cols:
        cursor.execute("ALTER TABLE appointments ADD COLUMN cancellation_reason TEXT DEFAULT '';")

    # 2. Check appointment_history table columns
    cursor.execute("PRAGMA table_info(appointment_history);")
    hist_cols = {row["name"] for row in cursor.fetchall()}
    if "role" not in hist_cols:
        cursor.execute("ALTER TABLE appointment_history ADD COLUMN role TEXT DEFAULT '';")

    # 3. Check patients table columns
    cursor.execute("PRAGMA table_info(patients);")
    pat_cols = {row["name"] for row in cursor.fetchall()}
    if "password_hash" not in pat_cols:
        cursor.execute("ALTER TABLE patients ADD COLUMN password_hash TEXT DEFAULT '';")
    if "status" not in pat_cols:
        cursor.execute("ALTER TABLE patients ADD COLUMN status TEXT DEFAULT 'Active';")
    if "updated_at" not in pat_cols:
        cursor.execute("ALTER TABLE patients ADD COLUMN updated_at TEXT DEFAULT '';")

    # 4. Check doctors table columns
    cursor.execute("PRAGMA table_info(doctors);")
    doc_cols = {row["name"] for row in cursor.fetchall()}
    if "password_hash" not in doc_cols:
        cursor.execute("ALTER TABLE doctors ADD COLUMN password_hash TEXT DEFAULT '';")
    if "qualifications" not in doc_cols:
        cursor.execute("ALTER TABLE doctors ADD COLUMN qualifications TEXT DEFAULT 'MD, MBBS';")
    if "bio" not in doc_cols:
        cursor.execute("ALTER TABLE doctors ADD COLUMN bio TEXT DEFAULT '';")
    if "certifications" not in doc_cols:
        cursor.execute("ALTER TABLE doctors ADD COLUMN certifications TEXT DEFAULT '';")
    if "is_active" not in doc_cols:
        cursor.execute("ALTER TABLE doctors ADD COLUMN is_active INTEGER DEFAULT 1;")
    if "working_hours_start" not in doc_cols:
        cursor.execute("ALTER TABLE doctors ADD COLUMN working_hours_start TEXT DEFAULT '09:00 AM';")
    if "working_hours_end" not in doc_cols:
        cursor.execute("ALTER TABLE doctors ADD COLUMN working_hours_end TEXT DEFAULT '05:00 PM';")
    if "slot_duration_mins" not in doc_cols:
        cursor.execute("ALTER TABLE doctors ADD COLUMN slot_duration_mins INTEGER DEFAULT 60;")
    if "avatar_url" not in doc_cols:
        cursor.execute("ALTER TABLE doctors ADD COLUMN avatar_url TEXT DEFAULT '';")

    # 5. Create notifications table if not exists
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS notifications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        recipient_role TEXT NOT NULL,
        recipient_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        message TEXT NOT NULL,
        type TEXT NOT NULL,
        is_read INTEGER DEFAULT 0,
        created_at TEXT NOT NULL
    );
    """)

    # 6. Create indexes for performance and concurrent conflict protection
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_appts_doc_slot ON appointments(doctor_id, appointment_date, time_slot);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_appts_pat_slot ON appointments(patient_id, appointment_date, time_slot);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_notif_recipient ON notifications(recipient_role, recipient_id, is_read);")
    try:
        cursor.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS uq_active_doctor_slot
            ON appointments(doctor_id, appointment_date, time_slot)
            WHERE status != 'Cancelled';
        """)
    except sqlite3.IntegrityError:
        pass

    # Populate default passwords if empty for existing demo records
    default_hash = generate_password_hash("password123")
    cursor.execute("UPDATE patients SET password_hash = ? WHERE password_hash IS NULL OR password_hash = ''", (default_hash,))
    cursor.execute("UPDATE doctors SET password_hash = ? WHERE password_hash IS NULL OR password_hash = ''", (default_hash,))
    
    conn.commit()

def init_db(db_path: str = DEFAULT_DB_PATH, seed: bool = True):
    conn = get_connection(db_path)
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS patients (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        phone TEXT NOT NULL,
        age INTEGER NOT NULL,
        gender TEXT NOT NULL,
        password_hash TEXT DEFAULT '',
        status TEXT DEFAULT 'Active',
        created_at TEXT NOT NULL,
        updated_at TEXT DEFAULT ''
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS doctors (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        specialization TEXT NOT NULL,
        experience INTEGER NOT NULL,
        contact TEXT NOT NULL,
        password_hash TEXT DEFAULT '',
        qualifications TEXT DEFAULT 'MD, MBBS',
        bio TEXT DEFAULT '',
        certifications TEXT DEFAULT '',
        is_active INTEGER DEFAULT 1,
        working_hours_start TEXT DEFAULT '09:00 AM',
        working_hours_end TEXT DEFAULT '05:00 PM',
        slot_duration_mins INTEGER DEFAULT 60,
        avatar_url TEXT DEFAULT '',
        created_at TEXT NOT NULL
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS appointments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        patient_id INTEGER NOT NULL,
        doctor_id INTEGER NOT NULL,
        appointment_date TEXT NOT NULL,
        time_slot TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'Scheduled',
        notes TEXT DEFAULT '',
        diagnosis TEXT DEFAULT '',
        prescription TEXT DEFAULT '',
        recommendations TEXT DEFAULT '',
        cancellation_reason TEXT DEFAULT '',
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY (patient_id) REFERENCES patients(id) ON DELETE CASCADE,
        FOREIGN KEY (doctor_id) REFERENCES doctors(id) ON DELETE CASCADE
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS appointment_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        appointment_id INTEGER NOT NULL,
        previous_status TEXT,
        new_status TEXT NOT NULL,
        changed_by TEXT NOT NULL,
        role TEXT DEFAULT '',
        reason TEXT DEFAULT '',
        timestamp TEXT NOT NULL,
        FOREIGN KEY (appointment_id) REFERENCES appointments(id) ON DELETE CASCADE
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS notifications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        recipient_role TEXT NOT NULL,
        recipient_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        message TEXT NOT NULL,
        type TEXT NOT NULL,
        is_read INTEGER DEFAULT 0,
        created_at TEXT NOT NULL
    );
    """)

    conn.commit()

    # Run column migrations in case tables existed from previous version
    migrate_db(conn)

    if seed:
        seed_sample_data(conn)

    conn.close()

def seed_sample_data(conn):
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) as count FROM doctors")
    default_pw_hash = generate_password_hash("password123")
    now = datetime.now().isoformat()

    if cursor.fetchone()["count"] == 0:
        sample_doctors = [
            ("Dr. Sarah Jenkins", "Cardiology", 14, "+1-555-010-0001", default_pw_hash, "MD, FACC, Harvard Medical", "Board-certified cardiologist specializing in preventive cardiology and coronary artery disease management.", "American Board of Internal Medicine - Cardiology", 1, "09:00 AM", "05:00 PM"),
            ("Dr. Rajesh Sharma", "Neurology", 18, "+1-555-010-0002", default_pw_hash, "MD, DM (Neuro), Johns Hopkins", "Senior neurologist with deep expertise in neurodegenerative conditions, migraines, and cognitive disorders.", "American Board of Psychiatry and Neurology", 1, "09:00 AM", "05:00 PM"),
            ("Dr. Emily Chen", "Pediatrics", 9, "+1-555-010-0003", default_pw_hash, "MD, FAAP, Stanford University", "Compassionate pediatrician committed to whole-child wellness, developmental milestones, and preventive pediatric health.", "American Board of Pediatrics", 1, "09:00 AM", "05:00 PM"),
            ("Dr. Michael Adams", "Dermatology", 12, "+1-555-010-0004", default_pw_hash, "MD, FAAD, Columbia University", "Specialist in medical dermatology, psoriasis management, and clinical skin oncological screenings.", "American Board of Dermatology", 1, "09:00 AM", "05:00 PM"),
            ("Dr. Priya Patel", "General Medicine", 10, "+1-555-010-0005", default_pw_hash, "MD, University of Pennsylvania", "Primary care physician focusing on holistic internal medicine, metabolic health, and routine physicals.", "American Board of Internal Medicine", 1, "09:00 AM", "05:00 PM"),
            ("Dr. Robert Taylor", "Orthopedics", 16, "+1-555-010-0006", default_pw_hash, "MD, FAAOS, Mayo Clinic", "Orthopedic surgeon specializing in sports injuries, joint preservation, and musculoskeletal rehabilitation.", "American Board of Orthopaedic Surgery", 1, "09:00 AM", "05:00 PM")
        ]
        cursor.executemany("""
            INSERT INTO doctors (name, specialization, experience, contact, password_hash, qualifications, bio, certifications, is_active, working_hours_start, working_hours_end, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, [(d[0], d[1], d[2], d[3], d[4], d[5], d[6], d[7], d[8], d[9], d[10], now) for d in sample_doctors])

    cursor.execute("SELECT COUNT(*) as count FROM patients")
    if cursor.fetchone()["count"] == 0:
        sample_patients = [
            ("Alice Smith", "alice.smith@example.com", "+1-555-9001", 29, "Female", default_pw_hash, "Active"),
            ("Bob Miller", "bob.miller@example.com", "+1-555-9002", 45, "Male", default_pw_hash, "Active"),
            ("Chloe Garcia", "chloe.g@example.com", "+1-555-9003", 34, "Female", default_pw_hash, "Active"),
            ("David Kim", "david.kim@example.com", "+1-555-9004", 62, "Male", default_pw_hash, "Active")
        ]
        cursor.executemany("""
            INSERT INTO patients (name, email, phone, age, gender, password_hash, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, [(p[0], p[1], p[2], p[3], p[4], p[5], p[6], now, now) for p in sample_patients])

    cursor.execute("SELECT COUNT(*) as count FROM appointments")
    if cursor.fetchone()["count"] == 0:
        today = date.today().strftime("%Y-%m-%d")
        sample_appointments = [
            (1, 1, today, "09:00 AM", "Scheduled", "Routine heart checkup", "", "", "", ""),
            (2, 2, today, "10:00 AM", "Scheduled", "Migraine follow-up", "", "", "", ""),
            (3, 3, today, "01:00 PM", "Completed", "Annual child wellness check", "Normal growth milestone", "Multivitamins daily", "Maintain balanced diet", ""),
            (4, 5, today, "02:00 PM", "Cancelled", "General consultation", "", "", "", "Patient had a schedule conflict")
        ]
        for appt in sample_appointments:
            cursor.execute("""
                INSERT INTO appointments (patient_id, doctor_id, appointment_date, time_slot, status, notes, diagnosis, prescription, recommendations, cancellation_reason, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (appt[0], appt[1], appt[2], appt[3], appt[4], appt[5], appt[6], appt[7], appt[8], appt[9], now, now))
            appt_id = cursor.lastrowid
            
            cursor.execute("""
                INSERT INTO appointment_history (appointment_id, previous_status, new_status, changed_by, role, reason, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (appt_id, None, "Scheduled", "System", "System", "Initial appointment booking", now))
            
            if appt[4] in ["Completed", "Cancelled"]:
                cursor.execute("""
                    INSERT INTO appointment_history (appointment_id, previous_status, new_status, changed_by, role, reason, timestamp)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (appt_id, "Scheduled", appt[4], "Doctor" if appt[4] == "Completed" else "Admin", "Doctor" if appt[4] == "Completed" else "Admin", appt[6] or appt[9], now))

    conn.commit()

if __name__ == "__main__":
    init_db()
    print("Database initialized and migrated successfully at:", DEFAULT_DB_PATH)
