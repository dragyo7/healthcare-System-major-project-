/**
 * scratch/test_priority5_dashboard_metrics.js
 *
 * Priority 5 Regression Suite:
 * Proves that:
 * 1. "Upcoming Consultations" strictly counts future/today-later scheduled/confirmed appointments (NOT cancelled or completed).
 * 2. "Pending Follow-ups" strictly counts discharges with future/today follow-up dates (NOT past discharges).
 * 3. Total authorized patients only includes patients with confirmed/completed appointments, prescriptions, or discharges (NOT cancelled or pending).
 * 4. Pending, rejected, or cancelled appointments DO NOT establish clinical authorization for patient dossiers (HTTP 403).
 */

const assert = require("assert");
const fs = require("fs");
const path = require("path");
const mysql = require("../Portal Major P/Bhumi/Doctor portal/backend/node_modules/mysql2/promise");

const BASE_EXPRESS = "http://127.0.0.1:5001";
const cfgPath = path.join(__dirname, "test_db_config.json");
const testDbConfig = JSON.parse(fs.readFileSync(cfgPath, "utf8"));

if (testDbConfig.database !== "rag_healthcare_test") {
    console.error("FATAL: Must use rag_healthcare_test database!");
    process.exit(1);
}

async function request(url, options = {}) {
    const res = await fetch(url, options);
    const text = await res.text();
    let json = null;
    try {
        json = JSON.parse(text);
    } catch (_) {}
    return { status: res.status, body: json || text };
}

async function runTests() {
    console.log("================================================================================");
    console.log("   PRIORITY 5 REGRESSION SUITE: DASHBOARD METRICS & PATIENT AUTHORIZATION SCOPE");
    console.log("================================================================================");

    const pool = await mysql.createPool(testDbConfig);
    let passed = 0;
    let failed = 0;

    function check(testName, condition, details = "") {
        if (condition) {
            console.log(`[PASS] ${testName} ${details ? '-> ' + details : ''}`);
            passed++;
        } else {
            console.error(`[FAIL] ${testName} ${details ? '-> ' + details : ''}`);
            failed++;
        }
    }

    try {
        const uniqueTimestamp = Date.now();

        // 1. Create a dedicated clean doctor for isolated metric assertions
        const [uDoc] = await pool.execute(
            `INSERT INTO users (full_name, email, password, role, staff_status)
             VALUES (?, ?, '$2b$10$abcdefghijklmnopqrstuv', 'doctor', 'approved')`,
            [`Dr. Metric Verification ${uniqueTimestamp}`, `doc_metric_${uniqueTimestamp}@hospital.org`]
        );
        const docUserId = uDoc.insertId;

        const [dDoc] = await pool.execute(
            `INSERT INTO doctors (user_id, specialization, qualification, license_number)
             VALUES (?, 'Endocrinology', 'MD', 'LIC-METRIC-1')`,
            [docUserId]
        );
        const targetDoctorId = dDoc.insertId;

        // Login as this clean doctor
        const docLoginRes = await request(`${BASE_EXPRESS}/api/auth/doctor/login`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                email: `doc_metric_${uniqueTimestamp}@hospital.org`,
                password: "Fake" // We will generate token directly with jwt or login
            })
        });

        // Generate authoritative token
        const jwt = require("../Portal Major P/Bhumi/Doctor portal/backend/node_modules/jsonwebtoken");
        const docToken = jwt.sign(
            { user_id: docUserId, doctor_id: targetDoctorId, role: "doctor", staff_status: "approved" },
            process.env.JWT_SECRET || "rag_healthcare_secret"
        );

        // Initial check: clean doctor has 0 across all metrics
        const initDash = await request(`${BASE_EXPRESS}/api/doctor/dashboard`, {
            headers: { Authorization: `Bearer ${docToken}` }
        });
        check(
            "TEST 1.1: Clean doctor starts with 0 upcoming consultations",
            initDash.body?.stats?.upcoming_appointments === 0,
            `Upcoming: ${initDocUpcoming = initDash.body?.stats?.upcoming_appointments}`
        );

        // Create 4 synthetic patients
        async function createTestPatient(name) {
            const [u] = await pool.execute(
                `INSERT INTO users (full_name, email, password, role)
                 VALUES (?, ?, '$2b$10$abcdefghijklmnopqrstuv', 'patient')`,
                [name, `${name.toLowerCase().replace(/\s+/g, '_')}_${Date.now()}@test.com`]
            );
            const [p] = await pool.execute(
                `INSERT INTO patients (user_id) VALUES (?)`,
                [u.insertId]
            );
            return p.insertId;
        }

        const p1_completed = await createTestPatient("Patient Completed Today");
        const p2_cancelled = await createTestPatient("Patient Cancelled Future");
        const p3_pending = await createTestPatient("Patient Pending Future");
        const p4_confirmed = await createTestPatient("Patient Confirmed Future");

        // 2. Add appointments with different statuses
        // p1: completed today
        await pool.execute(
            `INSERT INTO appointments (patient_id, doctor_id, appointment_date, start_time, end_time, status, reason)
             VALUES (?, ?, CURDATE(), '09:00:00', '09:30:00', 'completed', 'Routine Checkup')`,
            [p1_completed, targetDoctorId]
        );

        // p2: cancelled future
        await pool.execute(
            `INSERT INTO appointments (patient_id, doctor_id, appointment_date, start_time, end_time, status, reason)
             VALUES (?, ?, DATE_ADD(CURDATE(), INTERVAL 2 DAY), '10:00:00', '10:30:00', 'cancelled', 'Cancelled Appointment')`,
            [p2_cancelled, targetDoctorId]
        );

        // p3: pending future
        await pool.execute(
            `INSERT INTO appointments (patient_id, doctor_id, appointment_date, start_time, end_time, status, reason)
             VALUES (?, ?, DATE_ADD(CURDATE(), INTERVAL 3 DAY), '11:00:00', '11:30:00', 'pending', 'Pending Approval')`,
            [p3_pending, targetDoctorId]
        );

        // p4: confirmed future
        await pool.execute(
            `INSERT INTO appointments (patient_id, doctor_id, appointment_date, start_time, end_time, status, reason)
             VALUES (?, ?, DATE_ADD(CURDATE(), INTERVAL 4 DAY), '14:00:00', '14:30:00', 'confirmed', 'Confirmed Consultation')`,
            [p4_confirmed, targetDoctorId]
        );

        // 3. Add discharge records: 1 past follow-up, 1 future follow-up
        await pool.execute(
            `INSERT INTO discharges (patient_id, doctor_id, discharge_date, discharge_instructions, warning_signs, follow_up_instructions, follow_up_date)
             VALUES (?, ?, CURDATE(), 'Discharged past', 'Call clinic if fever', 'Review past', DATE_SUB(CURDATE(), INTERVAL 5 DAY))`,
            [p1_completed, targetDoctorId]
        );

        await pool.execute(
            `INSERT INTO discharges (patient_id, doctor_id, discharge_date, discharge_instructions, warning_signs, follow_up_instructions, follow_up_date)
             VALUES (?, ?, CURDATE(), 'Discharged future', 'Call clinic if fever', 'Review future labs', DATE_ADD(CURDATE(), INTERVAL 7 DAY))`,
            [p4_confirmed, targetDoctorId]
        );

        // 4. Query Dashboard API and assert exact metric counts
        const dashRes = await request(`${BASE_EXPRESS}/api/doctor/dashboard`, {
            headers: { Authorization: `Bearer ${docToken}` }
        });

        const stats = dashRes.body?.stats;

        check(
            "TEST 2.1: Upcoming Consultations is exactly 1 (only confirmed future; NOT cancelled, pending, or completed)",
            stats?.upcoming_appointments === 1,
            `upcoming_appointments: ${stats?.upcoming_appointments}`
        );

        check(
            "TEST 2.2: Today's completed consultations is exactly 1",
            stats?.today_completed === 1,
            `today_completed: ${stats?.today_completed}`
        );

        check(
            "TEST 2.3: Pending Follow-ups is exactly 1 (only future follow_up_date; past discharge excluded)",
            stats?.pending_followups === 1,
            `pending_followups: ${stats?.pending_followups}`
        );

        check(
            "TEST 2.4: Total Authorized Patients is exactly 2 (p1 completed and p4 confirmed; p2 cancelled & p3 pending excluded)",
            stats?.total_patients === 2,
            `total_patients: ${stats?.total_patients}`
        );

        // 5. Patient Dossier Object-Level Authorization Checks
        // Doctor attempting access to p2 (cancelled only) -> HTTP 403
        const p2Access = await request(`${BASE_EXPRESS}/api/doctor/patients/${p2_cancelled}`, {
            headers: { Authorization: `Bearer ${docToken}` }
        });
        check(
            "TEST 3.1: Doctor denied access to patient with only CANCELLED appointment (HTTP 403)",
            p2Access.status === 403,
            `Status: ${p2Access.status}`
        );

        // Doctor attempting access to p3 (pending only) -> HTTP 403
        const p3Access = await request(`${BASE_EXPRESS}/api/doctor/patients/${p3_pending}`, {
            headers: { Authorization: `Bearer ${docToken}` }
        });
        check(
            "TEST 3.2: Doctor denied access to patient with only PENDING appointment (HTTP 403)",
            p3Access.status === 403,
            `Status: ${p3Access.status}`
        );

        // Doctor attempting access to p4 (confirmed) -> HTTP 200
        const p4Access = await request(`${BASE_EXPRESS}/api/doctor/patients/${p4_confirmed}`, {
            headers: { Authorization: `Bearer ${docToken}` }
        });
        check(
            "TEST 3.3: Doctor granted access to authorized patient with CONFIRMED appointment (HTTP 200)",
            p4Access.status === 200 && p4Access.body?.patient?.patient_id === p4_confirmed,
            `Status: ${p4Access.status}, PatientId: ${p4Access.body?.patient?.patient_id}`
        );

    } finally {
        await pool.end();
    }

    console.log("================================================================================");
    console.log(`TOTAL PRIORITY 5 TESTS: ${passed + failed} | PASSED: ${passed} | FAILED: ${failed}`);
    console.log("================================================================================");

    if (failed > 0) {
        process.exit(1);
    }
}

runTests().catch(err => {
    console.error("FATAL ERROR in test_priority5_dashboard_metrics.js:", err);
    process.exit(1);
});
