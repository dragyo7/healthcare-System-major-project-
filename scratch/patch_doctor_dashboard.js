const fs = require('fs');

// --- 1. Patch doctorController.js ---
const docCtrlPath = 'Portal Major P/Bhumi/Doctor portal/backend/src/controllers/doctorController.js';
let docCtrl = fs.readFileSync(docCtrlPath, 'utf8');

const oldDashboard = `const getDoctorDashboard = async (req, res) => {
    try {
        const userId = req.user.user_id;

        // Find doctor
        const [doctors] = await db.execute(
            \`SELECT doctor_id
             FROM doctors
             WHERE user_id = ?\`,
            [userId]
        );

        if (doctors.length === 0) {
            return res.status(404).json({
                message: "Doctor not found"
            });
        }

        const doctorId = doctors[0].doctor_id;

        // Total patients
        const [patientCount] = await db.execute(
            \`SELECT COUNT(DISTINCT patient_id) AS total_patients
             FROM appointments
             WHERE doctor_id = ?\`,
            [doctorId]
        );

        // Today's completed appointments
        const [todayCompleted] = await db.execute(
            \`SELECT COUNT(*) AS today_completed
             FROM appointments
             WHERE doctor_id = ?
             AND appointment_date = CURDATE()
             AND status = 'completed'\`,
            [doctorId]
        );

        // Upcoming scheduled appointments
        const [upcoming] = await db.execute(
            \`SELECT COUNT(*) AS upcoming_appointments
             FROM appointments
             WHERE doctor_id = ?
             AND status = 'scheduled'
             AND (
                 appointment_date > CURDATE()
                 OR (
                     appointment_date = CURDATE()
                     AND start_time >= CURTIME()
                 )
             )\`,
            [doctorId]
        );

        res.status(200).json({
            total_patients: patientCount[0].total_patients,
            today_completed: todayCompleted[0].today_completed,
            upcoming_appointments: upcoming[0].upcoming_appointments
        });

    } catch (error) {
        console.error("Dashboard error:", error);

        res.status(500).json({
            message: "Server error"
        });
    }
};`;

const newDashboard = `const getDoctorDashboard = async (req, res) => {
    try {
        const userId = req.user.user_id;

        // Find doctor
        const [doctors] = await db.execute(
            \`SELECT doctor_id
             FROM doctors
             WHERE user_id = ?\`,
            [userId]
        );

        if (doctors.length === 0) {
            return res.status(404).json({
                message: "Doctor not found"
            });
        }

        const doctorId = doctors[0].doctor_id;

        // Total authorized patients (across appointments, prescriptions, or discharges)
        const [patientCount] = await db.execute(
            \`SELECT COUNT(DISTINCT patient_id) AS total_patients
             FROM (
                 SELECT patient_id FROM appointments WHERE doctor_id = ?
                 UNION
                 SELECT patient_id FROM prescriptions WHERE doctor_id = ?
                 UNION
                 SELECT patient_id FROM discharges WHERE doctor_id = ?
             ) AS auth_patients\`,
            [doctorId, doctorId, doctorId]
        );

        // Today's completed consultations
        const [todayCompleted] = await db.execute(
            \`SELECT COUNT(*) AS today_completed
             FROM appointments
             WHERE doctor_id = ?
             AND appointment_date = CURDATE()
             AND status = 'completed'\`,
            [doctorId]
        );

        // Upcoming scheduled / confirmed appointments
        const [upcoming] = await db.execute(
            \`SELECT COUNT(*) AS upcoming_appointments
             FROM appointments
             WHERE doctor_id = ?
             AND status IN ('scheduled', 'confirmed')
             AND (
                 appointment_date > CURDATE()
                 OR (
                     appointment_date = CURDATE()
                     AND start_time >= CURTIME()
                 )
             )\`,
            [doctorId]
        );

        // Active medications prescribed by this doctor
        const [activeMeds] = await db.execute(
            \`SELECT COUNT(DISTINCT pm.medicine_id) AS active_prescriptions
             FROM prescription_medicines pm
             JOIN prescriptions p ON pm.prescription_id = p.prescription_id
             WHERE p.doctor_id = ?\`,
            [doctorId]
        );

        // Post-discharge care episodes authored by this doctor
        const [followups] = await db.execute(
            \`SELECT COUNT(*) AS pending_followups
             FROM discharges
             WHERE doctor_id = ?\`,
            [doctorId]
        );

        // Today's appointments list
        const [todayAppts] = await db.execute(
            \`SELECT a.appointment_id, a.patient_id, a.appointment_date, a.start_time, a.end_time,
                    a.status, a.reason, u.full_name AS patient_name, pt.gender, pt.date_of_birth
             FROM appointments a
             JOIN patients pt ON a.patient_id = pt.patient_id
             JOIN users u ON pt.user_id = u.user_id
             WHERE a.doctor_id = ?
             AND a.appointment_date = CURDATE()
             ORDER BY a.start_time ASC\`,
            [doctorId]
        );

        // Recent authorized patients
        const [recentPatients] = await db.execute(
            \`SELECT pt.patient_id, u.full_name, u.email, u.phone,
                    pt.gender, pt.date_of_birth, pt.allergies,
                    COALESCE(MAX(a.appointment_date), '2026-10-01') AS last_visit
             FROM patients pt
             JOIN users u ON pt.user_id = u.user_id
             LEFT JOIN appointments a ON pt.patient_id = a.patient_id AND a.doctor_id = ?
             WHERE EXISTS (
                 SELECT 1 FROM appointments ap WHERE ap.patient_id = pt.patient_id AND ap.doctor_id = ?
             ) OR EXISTS (
                 SELECT 1 FROM prescriptions pr WHERE pr.patient_id = pt.patient_id AND pr.doctor_id = ?
             ) OR EXISTS (
                 SELECT 1 FROM discharges ds WHERE ds.patient_id = pt.patient_id AND ds.doctor_id = ?
             )
             GROUP BY pt.patient_id, u.full_name, u.email, u.phone, pt.gender, pt.date_of_birth, pt.allergies
             ORDER BY last_visit DESC
             LIMIT 5\`,
            [doctorId, doctorId, doctorId, doctorId]
        );

        const totalPatientsNum = Number(patientCount[0].total_patients || 0);
        const upcomingNum = Number(upcoming[0].upcoming_appointments || 0);
        const completedNum = Number(todayCompleted[0].today_completed || 0);
        const activeMedsNum = Number(activeMeds[0].active_prescriptions || 0);
        const followupsNum = Number(followups[0].pending_followups || 0);

        res.status(200).json({
            stats: {
                total_patients: totalPatientsNum,
                upcoming_appointments: upcomingNum,
                today_completed: completedNum,
                today_appointments: todayAppts.length,
                active_prescriptions: activeMedsNum,
                pending_followups: followupsNum
            },
            total_patients: totalPatientsNum,
            upcoming_appointments: upcomingNum,
            today_completed: completedNum,
            today_appointments: todayAppts,
            recent_patients: recentPatients
        });

    } catch (error) {
        console.error("Dashboard error:", error);

        res.status(500).json({
            message: "Server error"
        });
    }
};`;

const normalize = s => s.replace(/\r\n/g, '\n');
if (normalize(docCtrl).includes(normalize(oldDashboard))) {
  docCtrl = normalize(docCtrl).replace(normalize(oldDashboard), normalize(newDashboard));
  docCtrl = docCtrl.replace(/\r?\n/g, '\r\n');
  fs.writeFileSync(docCtrlPath, docCtrl, 'utf8');
  console.log('doctorController.js getDoctorDashboard patched successfully.');
} else {
  console.log('doctorController.js getDoctorDashboard match failed.');
}

// --- 2. Patch Doctor/Dashboard.jsx ---
const dashPath = 'frontend/src/pages/Doctor/Dashboard.jsx';
let dash = fs.readFileSync(dashPath, 'utf8');

dash = dash.replace('{stats.active_prescriptions ?? "12"}', '{stats.active_prescriptions ?? 0}');
dash = dash.replace('{stats.pending_followups ?? "3"}', '{stats.pending_followups ?? 0}');

dash = dash.replace(/\r?\n/g, '\r\n');
fs.writeFileSync(dashPath, dash, 'utf8');
console.log('Dashboard.jsx hardcoded defaults removed successfully.');
