import sys
import os
import subprocess
import webbrowser
from datetime import date
from database import init_db
from services import HealthcareService
import validators

# ANSI styling for friendly CLI presentation
CYAN = "\033[96m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
BOLD = "\033[1m"
RESET = "\033[0m"

def print_header(title: str):
    print("\n" + "=" * 68)
    print(f"{BOLD}{CYAN}{title.center(68)}{RESET}")
    print("=" * 68)

def print_success(msg: str):
    print(f"{GREEN}[✓ SUCCESS]{RESET} {msg}")

def print_error(msg: str):
    print(f"{RED}[✗ ERROR]{RESET} {msg}")

def print_info(msg: str):
    print(f"{YELLOW}[ℹ INFO]{RESET} {msg}")

def format_table(headers: list, rows: list):
    if not rows:
        print_info("No records found.")
        return
    col_widths = [len(h) for h in headers]
    for row in rows:
        for i, val in enumerate(row):
            col_widths[i] = max(col_widths[i], len(str(val)))

    header_line = " | ".join(h.ljust(col_widths[i]) for i, h in enumerate(headers))
    sep_line = "-+-".join("-" * col_widths[i] for i in range(len(headers)))
    print(f"{BOLD}{header_line}{RESET}")
    print(sep_line)
    for row in rows:
        print(" | ".join(str(val).ljust(col_widths[i]) for i, val in enumerate(row)))

class HealthcareCLI:
    def __init__(self):
        init_db()
        self.service = HealthcareService()

    def run(self):
        while True:
            print_header("SMART HEALTHCARE APPOINTMENT & MANAGEMENT SYSTEM")
            print(" 1. [Admin Portal]    - Secure Hospital System Administration")
            print(" 2. [Doctor Portal]   - Doctor Consultation Queue & Clinical Notes")
            print(" 3. [Patient Portal]  - Register, Search, Book, Reschedule & History")
            print(" 4. [Quick Search]    - Search Doctors by Name or Specialization")
            print(" 5. [Launch Web App]  - Start Local Web Browser Interface")
            print(" 0. [Exit Application]")
            print("-" * 68)
            choice = input(f"{BOLD}Select an option (0-5): {RESET}").strip()

            if choice == "1":
                self.admin_login()
            elif choice == "2":
                self.doctor_login()
            elif choice == "3":
                self.patient_menu()
            elif choice == "4":
                self.quick_doctor_search()
            elif choice == "5":
                self.launch_web_app()
            elif choice == "0":
                print("\nThank you for using Smart Healthcare Appointment Management System. Goodbye!\n")
                sys.exit(0)
            else:
                print_error("Invalid selection. Please enter a number between 0 and 5.")

    # =========================================================================
    # ADMIN PORTAL
    # =========================================================================
    def admin_login(self):
        print_header("ADMIN PORTAL AUTHENTICATION")
        password = input("Enter Admin Password (Default: admin123): ").strip()
        auth = self.service.authenticate_user("Admin", "admin", password)
        if not auth["success"]:
            print_error(auth["error"])
            return

        print_success("Admin authenticated successfully.")
        self.admin_menu()

    def admin_menu(self):
        while True:
            print_header("ADMIN MANAGEMENT CONSOLE")
            print(" 1. Add New Doctor")
            print(" 2. View All Doctors")
            print(" 3. View All Patients")
            print(" 4. View Master Appointments (Filter by Status / Timeline)")
            print(" 5. Reschedule an Appointment")
            print(" 6. Cancel an Appointment")
            print(" 7. Complete an Appointment (Admin Override)")
            print(" 8. View Complete Appointment History & Audit Logs")
            print(" 9. View Hospital Statistics & Metric Overview")
            print(" 0. Logout to Main Menu")
            print("-" * 68)
            choice = input(f"{BOLD}Admin choice (0-9): {RESET}").strip()

            if choice == "1":
                self.admin_add_doctor()
            elif choice == "2":
                self.view_all_doctors()
            elif choice == "3":
                self.view_all_patients()
            elif choice == "4":
                self.admin_view_appointments()
            elif choice == "5":
                self.admin_reschedule_appointment()
            elif choice == "6":
                self.admin_cancel_appointment()
            elif choice == "7":
                self.admin_complete_appointment()
            elif choice == "8":
                self.view_audit_history()
            elif choice == "9":
                self.view_system_statistics()
            elif choice == "0":
                break
            else:
                print_error("Invalid selection.")

    def admin_add_doctor(self):
        print_header("ADD NEW DOCTOR (ADMIN)")
        name = input("Enter Doctor's Full Name (e.g. Dr. Alan Grant): ").strip()
        spec = input("Enter Specialization (e.g. Cardiology, Neurology): ").strip()
        exp = input("Enter Years of Experience (e.g. 12): ").strip()
        contact = input("Enter Contact Number / Email: ").strip()

        res = self.service.add_doctor(name, spec, exp, contact, requester_role="Admin")
        if res["success"]:
            print_success(res["message"])
        else:
            print_error(res["error"])

    def view_all_doctors(self):
        print_header("ALL REGISTERED DOCTORS")
        doctors = self.service.list_doctors()
        rows = [[d["id"], d["name"], d["specialization"], f"{d['experience']} yrs", d["contact"]] for d in doctors]
        format_table(["ID", "Name", "Specialization", "Experience", "Contact"], rows)

    def view_all_patients(self):
        print_header("ALL REGISTERED PATIENTS")
        patients = self.service.list_patients()
        rows = [[p["id"], p["name"], p["email"], p["phone"], p["age"], p["gender"]] for p in patients]
        format_table(["ID", "Name", "Email", "Phone", "Age", "Gender"], rows)

    def admin_view_appointments(self):
        print_header("MASTER APPOINTMENTS FILTER")
        print(" 1. All Appointments")
        print(" 2. Upcoming Scheduled Visits")
        print(" 3. Previous / Historical Visits")
        print(" 4. Filter by Status (Scheduled, Completed, Cancelled, Rescheduled)")
        sub = input("Select filter (1-4): ").strip()

        timeline = None
        status = None
        if sub == "2":
            timeline = "upcoming"
        elif sub == "3":
            timeline = "previous"
        elif sub == "4":
            print(f"Allowed statuses: {', '.join(validators.VALID_STATUSES)}")
            status = input("Enter status: ").strip().capitalize()
            if status not in validators.VALID_STATUSES:
                print_error("Invalid status.")
                return

        appts = self.service.get_appointments(status=status, timeline=timeline, requester_role="Admin")
        rows = [[
            a["id"], a["appointment_date"], a["time_slot"],
            a["patient_name"], a["doctor_name"], a["status"],
            a["notes"] or "-"
        ] for a in appts]
        format_table(["Appt ID", "Date", "Slot", "Patient", "Doctor", "Status", "Symptoms / Notes"], rows)

    def admin_reschedule_appointment(self):
        print_header("RESCHEDULE APPOINTMENT (ADMIN)")
        appt_id_str = input("Enter Appointment ID to reschedule: ").strip()
        try:
            appt_id = int(appt_id_str)
        except ValueError:
            print_error("Invalid Appointment ID.")
            return

        appt = self.service.get_appointment_by_id(appt_id)
        if not appt:
            print_error(f"Appointment #{appt_id} not found.")
            return

        print_info(f"Current: {appt['doctor_name']} with {appt['patient_name']} on {appt['appointment_date']} at {appt['time_slot']} [{appt['status']}]")
        print(f"Available Time Slots: {', '.join(validators.TIME_SLOTS)}")
        new_date = input("Enter New Date (YYYY-MM-DD): ").strip()
        new_slot = input("Enter New Time Slot (e.g. 11:00 AM): ").strip()
        reason = input("Enter Reason for Rescheduling: ").strip() or "Rescheduled by Admin"

        res = self.service.reschedule_appointment(
            appointment_id=appt_id,
            new_date=new_date,
            new_time_slot=new_slot,
            reason=reason,
            changed_by="Admin",
            requester_role="Admin"
        )
        if res["success"]:
            print_success(res["message"])
        else:
            print_error(res["error"])

    def admin_cancel_appointment(self):
        print_header("CANCEL APPOINTMENT (ADMIN)")
        appt_id_str = input("Enter Appointment ID to cancel: ").strip()
        try:
            appt_id = int(appt_id_str)
        except ValueError:
            print_error("Invalid Appointment ID.")
            return
        reason = input("Enter Reason for Cancellation: ").strip() or "Cancelled by Admin"
        res = self.service.cancel_appointment(
            appointment_id=appt_id,
            reason=reason,
            cancelled_by="Admin",
            requester_role="Admin"
        )
        if res["success"]:
            print_success(res["message"])
        else:
            print_error(res["error"])

    def admin_complete_appointment(self):
        print_header("COMPLETE APPOINTMENT (ADMIN OVERRIDE)")
        appt_id_str = input("Enter Appointment ID to complete: ").strip()
        try:
            appt_id = int(appt_id_str)
        except ValueError:
            print_error("Invalid Appointment ID.")
            return
        diag = input("Enter Clinical Diagnosis: ").strip()
        rx = input("Enter Prescription details: ").strip()
        rec = input("Enter Recommendations / Advice: ").strip()

        res = self.service.complete_appointment(
            appointment_id=appt_id,
            diagnosis=diag,
            prescription=rx,
            recommendations=rec,
            changed_by="Admin",
            requester_role="Admin"
        )
        if res["success"]:
            print_success(res["message"])
        else:
            print_error(res["error"])

    def view_audit_history(self):
        print_header("COMPREHENSIVE APPOINTMENT AUDIT LOG")
        logs = self.service.get_appointment_history_logs(requester_role="Admin")
        rows = [[
            l["id"], f"#{l['appointment_id']}", l["patient_name"], l["doctor_name"],
            l["previous_status"] or "NEW", "-> " + l["new_status"], l["changed_by"],
            l["reason"][:30] if l["reason"] else "-", l["timestamp"][:19]
        ] for l in logs]
        format_table(["Log #", "Appt #", "Patient", "Doctor", "Prev", "New Status", "Actor", "Reason/Clinical", "Timestamp"], rows)

    def view_system_statistics(self):
        print_header("HOSPITAL OVERVIEW & METRICS")
        stats = self.service.get_system_summary()
        print(f"  • Registered Patients:   {BOLD}{stats['patients']}{RESET}")
        print(f"  • Active Doctors:         {BOLD}{stats['doctors']}{RESET}")
        print(f"  • Total Appointments:     {BOLD}{stats['appointments']}{RESET}")
        print(f"      - Scheduled:   {CYAN}{stats['scheduled']}{RESET}")
        print(f"      - Completed:   {GREEN}{stats['completed']}{RESET}")
        print(f"      - Cancelled:   {RED}{stats['cancelled']}{RESET}")
        print(f"      - Rescheduled: {YELLOW}{stats['rescheduled']}{RESET}")

    # =========================================================================
    # DOCTOR PORTAL
    # =========================================================================
    def doctor_login(self):
        print_header("DOCTOR SIGN IN")
        doctors = self.service.list_doctors()
        rows = [[d["id"], d["name"], d["specialization"], d["contact"]] for d in doctors]
        format_table(["Doctor ID", "Name", "Specialization", "Contact"], rows)

        ident = input(f"\n{BOLD}Enter Doctor ID or Name to Sign In: {RESET}").strip()
        doc_pw = input("Enter Doctor Password (Demo default: password123): ").strip()
        auth = self.service.authenticate_user("Doctor", ident, doc_pw)
        if not auth["success"]:
            print_error(auth["error"])
            return

        doctor = auth["user"]
        print_success(auth["message"])
        self.doctor_dashboard(doctor)

    def doctor_dashboard(self, doctor: dict):
        doc_id = doctor["id"]
        while True:
            print_header(f"DOCTOR WORKSPACE - {doctor['name'].upper()} ({doctor['specialization']})")
            print(f"Experience: {doctor['experience']} Years | Contact: {doctor['contact']}")
            print("-" * 68)
            print(" 1. View Upcoming Appointments (Consultation Queue)")
            print(" 2. Mark Appointment as Completed (Enter Diagnosis, Rx, Advice)")
            print(" 3. Reschedule an Appointment")
            print(" 4. Cancel an Appointment")
            print(" 5. View Previous / Completed / Cancelled Patient History")
            print(" 0. Sign Out / Switch Doctor")
            print("-" * 68)
            choice = input(f"{BOLD}Doctor choice (0-5): {RESET}").strip()

            if choice == "1":
                appts = self.service.get_appointments(doctor_id=doc_id, timeline="upcoming", requester_id=doc_id, requester_role="Doctor")
                rows = [[
                    a["id"], a["appointment_date"], a["time_slot"],
                    a["patient_name"], f"{a['patient_age']}y / {a['patient_gender']}",
                    a["patient_phone"], a["status"], a["notes"] or "-"
                ] for a in appts]
                format_table(["Appt #", "Date", "Slot", "Patient", "Age/Gender", "Phone", "Status", "Symptoms / Notes"], rows)

            elif choice == "2":
                appt_id_str = input("Enter Appointment ID to mark Completed: ").strip()
                try:
                    appt_id = int(appt_id_str)
                except ValueError:
                    print_error("Invalid Appointment ID.")
                    continue

                appt = self.service.get_appointment_by_id(appt_id)
                if not appt:
                    print_error(f"Appointment #{appt_id} not found.")
                    continue
                if appt["doctor_id"] != doc_id:
                    print_error("Unauthorized: Doctors can only complete appointments assigned to them.")
                    continue

                print_info(f"Consultation for: {appt['patient_name']} (Symptoms: {appt['notes'] or 'None specified'})")
                diag = input("Enter Diagnosis (Required): ").strip()
                rx = input("Enter Prescription (Medications & Dosages): ").strip()
                rec = input("Enter Clinical Recommendations / Follow-up Advice: ").strip()

                res = self.service.complete_appointment(
                    appointment_id=appt_id,
                    diagnosis=diag,
                    prescription=rx,
                    recommendations=rec,
                    changed_by=f"Dr. {doctor['name']}",
                    requester_id=doc_id,
                    requester_role="Doctor"
                )
                if res["success"]:
                    print_success(res["message"])
                else:
                    print_error(res["error"])

            elif choice == "3":
                appt_id_str = input("Enter Appointment ID to reschedule: ").strip()
                try:
                    appt_id = int(appt_id_str)
                except ValueError:
                    print_error("Invalid ID.")
                    continue

                appt = self.service.get_appointment_by_id(appt_id)
                if not appt or appt["doctor_id"] != doc_id:
                    print_error("Unauthorized: Doctors can only reschedule appointments assigned to them.")
                    continue

                new_date = input("Enter New Date (YYYY-MM-DD): ").strip()
                print(f"Available Slots: {', '.join(validators.TIME_SLOTS)}")
                new_slot = input("Enter New Time Slot: ").strip()
                reason = input("Enter Reschedule Reason: ").strip() or "Doctor rescheduled"

                res = self.service.reschedule_appointment(
                    appointment_id=appt_id,
                    new_date=new_date,
                    new_time_slot=new_slot,
                    reason=reason,
                    changed_by=f"Dr. {doctor['name']}",
                    requester_id=doc_id,
                    requester_role="Doctor"
                )
                if res["success"]:
                    print_success(res["message"])
                else:
                    print_error(res["error"])

            elif choice == "4":
                appt_id_str = input("Enter Appointment ID to cancel: ").strip()
                try:
                    appt_id = int(appt_id_str)
                except ValueError:
                    print_error("Invalid ID.")
                    continue
                reason = input("Enter Reason for Doctor Cancellation: ").strip() or "Doctor unavailable"
                res = self.service.cancel_appointment(
                    appointment_id=appt_id,
                    reason=reason,
                    cancelled_by=f"Dr. {doctor['name']}",
                    requester_id=doc_id,
                    requester_role="Doctor"
                )
                if res["success"]:
                    print_success(res["message"])
                else:
                    print_error(res["error"])

            elif choice == "5":
                past_records = self.service.get_past_appointment_records(doctor_id=doc_id, requester_id=doc_id, requester_role="Doctor")
                rows = [[
                    a["id"], a["appointment_date"], a["time_slot"],
                    a["patient_name"], a["status"],
                    a["diagnosis"] or (a["cancellation_reason"] and f"Cancelled: {a['cancellation_reason']}") or "-",
                    a["prescription"] or "-"
                ] for a in past_records]
                format_table(["Appt #", "Date", "Slot", "Patient", "Status", "Diagnosis / Cancellation Reason", "Prescription"], rows)

            elif choice == "0":
                break
            else:
                print_error("Invalid choice.")

    # =========================================================================
    # PATIENT PORTAL
    # =========================================================================
    def patient_menu(self):
        while True:
            print_header("PATIENT PORTAL")
            print(" 1. Register as New Patient")
            print(" 2. Sign In as Existing Patient (Patient ID or Email)")
            print(" 0. Return to Main Menu")
            print("-" * 68)
            choice = input(f"{BOLD}Patient choice (0-2): {RESET}").strip()

            if choice == "1":
                self.patient_register_flow()
            elif choice == "2":
                self.patient_login_flow()
            elif choice == "0":
                break
            else:
                print_error("Invalid choice.")

    def patient_register_flow(self):
        print_header("NEW PATIENT REGISTRATION")
        name = input("Enter Full Name: ").strip()
        email = input("Enter Email Address: ").strip()
        phone = input("Enter Phone Number (10 to 15 digits): ").strip()
        age = input("Enter Age: ").strip()
        print(f"Allowed genders: {', '.join(validators.VALID_GENDERS)}")
        gender = input("Enter Gender: ").strip()

        res = self.service.register_patient(name, email, phone, age, gender)
        if res["success"]:
            print_success(res["message"])
            print_info(f"Your registered Patient ID is: {BOLD}{res['patient_id']}{RESET}. You can now sign in.")
        else:
            print_error(res["error"])

    def patient_login_flow(self):
        ident = input("\nEnter Patient ID or Email to Sign In: ").strip()
        pat_pw = input("Enter Patient Password (Demo default: password123): ").strip()
        auth = self.service.authenticate_user("Patient", ident, pat_pw)
        if not auth["success"]:
            print_error(auth["error"])
            return

        patient = auth["user"]
        print_success(auth["message"])
        self.patient_dashboard(patient)

    def patient_dashboard(self, patient: dict):
        p_id = patient["id"]
        while True:
            print_header(f"PATIENT DASHBOARD - WELCOME, {patient['name'].upper()}")
            print(f"Account ID: #{p_id} | Age: {patient['age']} | Gender: {patient['gender']} | Phone: {patient['phone']} | Email: {patient['email']}")
            print("-" * 68)
            print(" 1. Search Doctors by Name/Specialization & Check Available Slots")
            print(" 2. Book an Appointment with an Available Doctor")
            print(" 3. View My Upcoming Appointments")
            print(" 4. View My Appointment History (Completed & Cancelled Records)")
            print(" 5. Cancel an Appointment")
            print(" 6. Reschedule an Appointment")
            print(" 0. Sign Out / Switch Patient")
            print("-" * 68)
            choice = input(f"{BOLD}Select an action (0-6): {RESET}").strip()

            if choice == "1":
                self.quick_doctor_search()

            elif choice == "2":
                self.patient_book_appointment(patient)

            elif choice == "3":
                appts = self.service.get_appointments(patient_id=p_id, timeline="upcoming", requester_id=p_id, requester_role="Patient")
                rows = [[
                    a["id"], a["appointment_date"], a["time_slot"],
                    a["doctor_name"], a["doctor_specialization"], a["status"], a["notes"] or "-"
                ] for a in appts]
                format_table(["Appt #", "Date", "Slot", "Doctor", "Specialization", "Status", "Symptoms / Notes"], rows)

            elif choice == "4":
                past_appts = self.service.get_past_appointment_records(patient_id=p_id, requester_id=p_id, requester_role="Patient")
                rows = [[
                    a["id"], a["appointment_date"], a["time_slot"], a["doctor_name"], a["status"],
                    a["diagnosis"] or (a["cancellation_reason"] and f"Cancelled: {a['cancellation_reason']}") or "-",
                    a["prescription"] or "-"
                ] for a in past_appts]
                format_table(["Appt #", "Date", "Slot", "Doctor", "Status", "Diagnosis / Cancellation Reason", "Prescription / Advice"], rows)

            elif choice == "5":
                appt_id_str = input("Enter Appointment ID to cancel: ").strip()
                try:
                    appt_id = int(appt_id_str)
                except ValueError:
                    print_error("Invalid ID.")
                    continue
                appt = self.service.get_appointment_by_id(appt_id)
                if not appt or appt["patient_id"] != p_id:
                    print_error(f"Unauthorized: Appointment #{appt_id} does not belong to your account.")
                    continue
                reason = input("Enter Reason for Cancellation: ").strip() or "Cancelled by patient"
                res = self.service.cancel_appointment(
                    appointment_id=appt_id,
                    reason=reason,
                    cancelled_by=f"Patient ({patient['name']})",
                    requester_id=p_id,
                    requester_role="Patient"
                )
                if res["success"]:
                    print_success(res["message"])
                else:
                    print_error(res["error"])

            elif choice == "6":
                appt_id_str = input("Enter Appointment ID to reschedule: ").strip()
                try:
                    appt_id = int(appt_id_str)
                except ValueError:
                    print_error("Invalid ID.")
                    continue
                appt = self.service.get_appointment_by_id(appt_id)
                if not appt or appt["patient_id"] != p_id:
                    print_error(f"Unauthorized: Appointment #{appt_id} does not belong to your account.")
                    continue
                print(f"Doctor: {appt['doctor_name']} | Current: {appt['appointment_date']} at {appt['time_slot']}")
                new_date = input("Enter New Date (YYYY-MM-DD): ").strip()
                print(f"Available Slots: {', '.join(validators.TIME_SLOTS)}")
                new_slot = input("Enter New Time Slot: ").strip()
                reason = input("Enter Reason for Reschedule: ").strip() or "Patient requested reschedule"
                res = self.service.reschedule_appointment(
                    appointment_id=appt_id,
                    new_date=new_date,
                    new_time_slot=new_slot,
                    reason=reason,
                    changed_by=f"Patient ({patient['name']})",
                    requester_id=p_id,
                    requester_role="Patient"
                )
                if res["success"]:
                    print_success(res["message"])
                else:
                    print_error(res["error"])

            elif choice == "0":
                break
            else:
                print_error("Invalid selection.")

    def patient_book_appointment(self, patient: dict):
        print_header("BOOK AN APPOINTMENT")
        doctors = self.service.list_doctors()
        rows = [[d["id"], d["name"], d["specialization"], f"{d['experience']} yrs", d["contact"]] for d in doctors]
        format_table(["Doctor ID", "Name", "Specialization", "Experience", "Contact"], rows)

        doc_id_str = input("\nEnter Doctor ID to book with: ").strip()
        try:
            doc_id = int(doc_id_str)
        except ValueError:
            print_error("Invalid Doctor ID.")
            return

        doctor = self.service.get_doctor_by_id(doc_id)
        if not doctor:
            print_error("Doctor not found.")
            return

        date_str = input(f"Enter Appointment Date (YYYY-MM-DD, Today: {date.today()}): ").strip()
        valid_date, d_res = validators.validate_date(date_str, allow_past=False)
        if not valid_date:
            print_error(d_res)
            return

        slots = self.service.get_available_slots(doc_id, d_res)
        print(f"\nSlots for {doctor['name']} on {d_res}:")
        for s in slots:
            status_text = f"{GREEN}[Available]{RESET}" if s["available"] else f"{RED}[Booked]{RESET}"
            print(f"  • {s['slot']} - {status_text}")

        chosen_slot = input("\nEnter Time Slot to book (e.g. 10:00 AM): ").strip()
        notes = input("Enter Symptoms / Reason for Visit (Optional): ").strip()

        res = self.service.book_appointment(
            patient_id=patient["id"],
            doctor_id=doc_id,
            appointment_date=d_res,
            time_slot=chosen_slot,
            notes=notes,
            booked_by=f"Patient ({patient['name']})",
            requester_id=patient["id"],
            requester_role="Patient"
        )
        if res["success"]:
            print_success(res["message"])
        else:
            print_error(res["error"])

    # =========================================================================
    # QUICK SEARCH
    # =========================================================================
    def quick_doctor_search(self):
        print_header("SEARCH DOCTORS BY NAME OR SPECIALIZATION")
        query = input("Enter search query (Doctor Name or Specialization): ").strip()
        results = self.service.search_doctors(query)
        rows = [[d["id"], d["name"], d["specialization"], f"{d['experience']} yrs", d["contact"]] for d in results]
        format_table(["Doctor ID", "Doctor Name", "Specialization", "Experience", "Contact"], rows)

        if results and input("\nCheck live time slot availability for a doctor? (y/n): ").strip().lower() == "y":
            doc_id_str = input("Enter Doctor ID: ").strip()
            date_str = input(f"Enter Date (YYYY-MM-DD, default today {date.today()}): ").strip() or str(date.today())
            try:
                doc_id = int(doc_id_str)
                slots = self.service.get_available_slots(doc_id, date_str)
                print(f"\nAvailability for Doctor ID #{doc_id} on {date_str}:")
                for s in slots:
                    status_text = f"{GREEN}Available{RESET}" if s["available"] else f"{RED}Booked{RESET}"
                    print(f"  • {s['slot'].ljust(12)} : {status_text}")
            except Exception as e:
                print_error(f"Error checking slots: {e}")

    # =========================================================================
    # LAUNCH WEB APP
    # =========================================================================
    def launch_web_app(self):
        print_header("STARTING HEALTHCARE WEB APPLICATION")
        print_info("Starting Flask Web Server on http://127.0.0.1:5000 ...")
        try:
            webbrowser.open("http://127.0.0.1:5000")
            subprocess.run([sys.executable, "app.py"])
        except KeyboardInterrupt:
            print_info("\nWeb server stopped. Returning to CLI menu.")
        except Exception as e:
            print_error(f"Failed to start web server: {e}")

if __name__ == "__main__":
    cli = HealthcareCLI()
    try:
        cli.run()
    except KeyboardInterrupt:
        print("\n\nProcess interrupted by user. Exiting.\n")
        sys.exit(0)
