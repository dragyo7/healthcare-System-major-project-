import re

# 1. Update doctorAuthorizationService.js
auth_service_path = "Portal Major P/Bhumi/Doctor portal/backend/src/services/doctorAuthorizationService.js"
with open(auth_service_path, "r", encoding="utf-8") as f:
    auth_service_code = f.read()

old_appt_sql = """        SELECT 1
         FROM appointments
         WHERE doctor_id = ? AND patient_id = ?"""

new_appt_sql = """        SELECT 1
         FROM appointments
         WHERE doctor_id = ? AND patient_id = ?
         AND status IN ('confirmed', 'completed')"""

if old_appt_sql in auth_service_code:
    auth_service_code = auth_service_code.replace(old_appt_sql, new_appt_sql, 1)
    with open(auth_service_path, "w", encoding="utf-8") as f:
        f.write(auth_service_code)
    print("doctorAuthorizationService.js updated: appointments restricted to confirmed/completed.")
else:
    print("Warning: old_appt_sql not found in doctorAuthorizationService.js.")

# 2. Update doctorController.js dashboard queries
controller_path = "Portal Major P/Bhumi/Doctor portal/backend/src/controllers/doctorController.js"
with open(controller_path, "r", encoding="utf-8") as f:
    ctrl_code = f.read()

# Update pending followups in getDoctorDashboard
old_followups = """        // Post-discharge care episodes authored by this doctor
        const [followups] = await db.execute(
            `SELECT COUNT(*) AS pending_followups
             FROM discharges
             WHERE doctor_id = ?`,
            [doctorId]
        );"""

new_followups = """        // Genuinely pending post-discharge follow-up reviews authored by this doctor
        const [followups] = await db.execute(
            `SELECT COUNT(*) AS pending_followups
             FROM discharges
             WHERE doctor_id = ?
             AND follow_up_date >= CURDATE()`,
            [doctorId]
        );"""

if old_followups in ctrl_code:
    ctrl_code = ctrl_code.replace(old_followups, new_followups, 1)
    print("doctorController.js updated: pending_followups query filtered by follow_up_date >= CURDATE().")
else:
    print("Warning: old_followups not found.")

# Update recent patients last_visit in getDoctorDashboard
old_last_visit = "COALESCE(MAX(a.appointment_date), '2026-10-01') AS last_visit"
new_last_visit = "MAX(a.appointment_date) AS last_visit"
if old_last_visit in ctrl_code:
    ctrl_code = ctrl_code.replace(old_last_visit, new_last_visit, 1)
    print("doctorController.js updated: removed fake '2026-10-01' last_visit date.")
else:
    print("Warning: old_last_visit not found.")

with open(controller_path, "w", encoding="utf-8") as f:
    f.write(ctrl_code)

print("Dashboard queries successfully updated!")
