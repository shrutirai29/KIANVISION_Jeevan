import sqlite3
import os
from datetime import datetime, date

DEFAULT_DB_PATH = os.path.join(os.path.dirname(__file__), "healthcare.db")

def get_connection(db_path: str = DEFAULT_DB_PATH):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

def migrate_db(conn):
    """Safely apply schema migrations without data loss for existing databases."""
    cursor = conn.cursor()
    # Check appointments table columns
    cursor.execute("PRAGMA table_info(appointments);")
    cols = {row["name"] for row in cursor.fetchall()}
    
    if "diagnosis" not in cols:
        cursor.execute("ALTER TABLE appointments ADD COLUMN diagnosis TEXT DEFAULT '';")
    if "prescription" not in cols:
        cursor.execute("ALTER TABLE appointments ADD COLUMN prescription TEXT DEFAULT '';")
    if "recommendations" not in cols:
        cursor.execute("ALTER TABLE appointments ADD COLUMN recommendations TEXT DEFAULT '';")
    if "cancellation_reason" not in cols:
        cursor.execute("ALTER TABLE appointments ADD COLUMN cancellation_reason TEXT DEFAULT '';")

    # Check appointment_history table columns
    cursor.execute("PRAGMA table_info(appointment_history);")
    hist_cols = {row["name"] for row in cursor.fetchall()}
    if "role" not in hist_cols:
        cursor.execute("ALTER TABLE appointment_history ADD COLUMN role TEXT DEFAULT '';")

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
        created_at TEXT NOT NULL
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS doctors (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        specialization TEXT NOT NULL,
        experience INTEGER NOT NULL,
        contact TEXT NOT NULL,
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

    conn.commit()

    # Run column migrations in case tables existed from previous version
    migrate_db(conn)

    if seed:
        seed_sample_data(conn)

    conn.close()

def seed_sample_data(conn):
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) as count FROM doctors")
    if cursor.fetchone()["count"] == 0:
        sample_doctors = [
            ("Dr. Sarah Jenkins", "Cardiology", 14, "+1-555-0101"),
            ("Dr. Rajesh Sharma", "Neurology", 18, "+1-555-0102"),
            ("Dr. Emily Chen", "Pediatrics", 9, "+1-555-0103"),
            ("Dr. Michael Adams", "Dermatology", 12, "+1-555-0104"),
            ("Dr. Priya Patel", "General Medicine", 10, "+1-555-0105"),
            ("Dr. Robert Taylor", "Orthopedics", 16, "+1-555-0106")
        ]
        now = datetime.now().isoformat()
        cursor.executemany("""
            INSERT INTO doctors (name, specialization, experience, contact, created_at)
            VALUES (?, ?, ?, ?, ?)
        """, [(d[0], d[1], d[2], d[3], now) for d in sample_doctors])

    cursor.execute("SELECT COUNT(*) as count FROM patients")
    if cursor.fetchone()["count"] == 0:
        sample_patients = [
            ("Alice Smith", "alice.smith@example.com", "+1-555-9001", 29, "Female"),
            ("Bob Miller", "bob.miller@example.com", "+1-555-9002", 45, "Male"),
            ("Chloe Garcia", "chloe.g@example.com", "+1-555-9003", 34, "Female"),
            ("David Kim", "david.kim@example.com", "+1-555-9004", 62, "Male")
        ]
        now = datetime.now().isoformat()
        cursor.executemany("""
            INSERT INTO patients (name, email, phone, age, gender, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, [(p[0], p[1], p[2], p[3], p[4], now) for p in sample_patients])

    cursor.execute("SELECT COUNT(*) as count FROM appointments")
    if cursor.fetchone()["count"] == 0:
        today = date.today().strftime("%Y-%m-%d")
        now = datetime.now().isoformat()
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
    print("Database initialized successfully at:", DEFAULT_DB_PATH)
