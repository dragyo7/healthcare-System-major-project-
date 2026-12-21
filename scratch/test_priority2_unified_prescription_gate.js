/**
 * scratch/test_priority2_unified_prescription_gate.js
 *
 * Priority 2 Regression Test:
 * Proves that equivalent Direct and OCR prescription creation paths receive
 * strictly equivalent safety decisions, including:
 * 1. Documented allergy hard-stop (cannot_override: true, 422)
 * 2. Severe drug-drug interaction requiring clinician override reason (422)
 * 3. Severe DDI permitted only with documented clinician reason (201)
 * 4. Generic truthy safety_override without reason is strictly rejected
 * 5. Replay idempotency / duplicate prevention under concurrency locks
 */

const assert = require("assert");
const fs = require("fs");
const path = require("path");
const mysql = require("../Portal Major P/Bhumi/Doctor portal/backend/node_modules/mysql2/promise");

const BASE_EXPRESS = "http://127.0.0.1:5001";
const cfgPath = path.join(__dirname, "test_db_config.json");
const testDbConfig = JSON.parse(fs.readFileSync(cfgPath, "utf8"));

// Strict safety boundary: verify test DB target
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
    console.log("   PRIORITY 2 REGRESSION SUITE: UNIFIED PRESCRIPTION SAFETY GATE (DIRECT & OCR) ");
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
        // Authenticate as approved demo doctor
        const docLogin = await request(`${BASE_EXPRESS}/api/auth/doctor/login`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ email: "doctor@gmail.com", password: "doctor123" })
        });
        check("SETUP-01: Approved Doctor Login", docLogin.status === 200 && docLogin.body?.token);
        const token = docLogin.body.token;
        const doctorId = docLogin.body.doctor.doctor_id;

        // Setup a synthetic test patient with documented Penicillin allergy and active Warfarin prescription
        const [uRes] = await pool.execute(
            `INSERT INTO users (full_name, email, password, role, phone)
             VALUES (?, ?, '$2b$10$abcdefghijklmnopqrstuv', 'patient', '9998887776')`,
            [`Test Allergy Rx Patient ${Date.now()}`, `allergy_rx_${Date.now()}@test.com`]
        );
        const testUserId = uRes.insertId;

        const [pRes] = await pool.execute(
            `INSERT INTO patients (user_id, date_of_birth, gender, blood_group, allergies)
             VALUES (?, '1985-05-15', 'Female', 'B+', 'Penicillin, Sulfa')`,
            [testUserId]
        );
        const testPatientId = pRes.insertId;

        // Establish clinical relationship with doctor
        await pool.execute(
            `INSERT INTO appointments (patient_id, doctor_id, appointment_date, start_time, end_time, status, reason)
             VALUES (?, ?, CURDATE(), '10:00:00', '10:30:00', 'confirmed', 'Clinical Safety Evaluation')`,
            [testPatientId, doctorId]
        );

        // Record active Warfarin prescription for the patient to test severe DDI with Aspirin
        const [rxActive] = await pool.execute(
            `INSERT INTO prescriptions (doctor_id, patient_id, diagnosis, notes, prescription_date)
             VALUES (?, ?, 'Atrial Fibrillation', 'Long-term anticoagulation', NOW())`,
            [doctorId, testPatientId]
        );
        await pool.execute(
            `INSERT INTO prescription_medicines (prescription_id, medicine_name, dosage, frequency, duration)
             VALUES (?, 'Warfarin', '5mg', 'OD', '30 days')`,
            [rxActive.insertId]
        );

        // Create an unconfirmed OCR job in prescription_ocr_jobs for this patient
        const [ocrJobRes] = await pool.execute(
            `INSERT INTO prescription_ocr_jobs (
                patient_id, doctor_id, file_path, original_filename,
                mime_type, file_size_bytes, raw_extracted_text, candidate_fields,
                review_status, confidence_score
             ) VALUES (?, ?, 'uploads/prescriptions/mock.png', 'mock.png', 'image/png', 1024,
                       'Rx: Amoxicillin 500mg', '[]', 'pending_review', 0.95)`,
            [testPatientId, doctorId]
        );
        const ocrJobAllergyId = ocrJobRes.insertId;

        // ----------------------------------------------------------------------
        // TEST 1: Direct Entry Allergy Hard Stop
        // ----------------------------------------------------------------------
        const directAllergyRes = await request(`${BASE_EXPRESS}/api/doctor/prescriptions`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                Authorization: `Bearer ${token}`
            },
            body: JSON.stringify({
                patient_id: testPatientId,
                diagnosis: "Bacterial Infection",
                notes: "Standard course",
                medicines: [{ medicine_name: "Amoxicillin", dosage: "500mg", frequency: "TID", duration: "7 days" }]
            })
        });
        check(
            "TEST 1: Direct Entry Allergy Hard Stop",
            directAllergyRes.status === 422 &&
            directAllergyRes.body?.cannot_override === true &&
            directAllergyRes.body?.rule_id === "ALLERGY_RULE",
            `Status: ${directAllergyRes.status}, cannot_override: ${directAllergyRes.body?.cannot_override}`
        );

        // ----------------------------------------------------------------------
        // TEST 2: OCR Confirmation Allergy Hard Stop (Equivalent Decision)
        // ----------------------------------------------------------------------
        const ocrAllergyRes = await request(`${BASE_EXPRESS}/api/doctor/prescriptions/confirm-ocr`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                Authorization: `Bearer ${token}`
            },
            body: JSON.stringify({
                job_id: ocrJobAllergyId,
                diagnosis: "Bacterial Infection",
                notes: "Confirmed from OCR",
                confirmed_medicines: [{ medicine_name: "Amoxicillin", dosage: "500mg", frequency: "TID", duration: "7 days" }]
            })
        });
        check(
            "TEST 2: OCR Confirmation Allergy Hard Stop",
            ocrAllergyRes.status === 422 &&
            ocrAllergyRes.body?.cannot_override === true &&
            ocrAllergyRes.body?.rule_id === "ALLERGY_RULE",
            `Status: ${ocrAllergyRes.status}, cannot_override: ${ocrAllergyRes.body?.cannot_override}`
        );

        // ----------------------------------------------------------------------
        // TEST 3: Direct Entry Severe DDI Without Override Reason (Blocked)
        // ----------------------------------------------------------------------
        const directDdiBlocked = await request(`${BASE_EXPRESS}/api/doctor/prescriptions`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                Authorization: `Bearer ${token}`
            },
            body: JSON.stringify({
                patient_id: testPatientId,
                diagnosis: "Pain management",
                notes: "Aspirin for headaches",
                medicines: [{ medicine_name: "Aspirin", dosage: "325mg", frequency: "PRN", duration: "5 days" }]
            })
        });
        check(
            "TEST 3: Direct Entry Severe DDI Blocked Without Reason",
            directDdiBlocked.status === 422 &&
            directDdiBlocked.body?.safety_override_required === true,
            `Status: ${directDdiBlocked.status}, safety_override_required: ${directDdiBlocked.body?.safety_override_required}`
        );

        // ----------------------------------------------------------------------
        // TEST 4: Direct Entry Generic Truthy Override (Must Still Be Blocked)
        // ----------------------------------------------------------------------
        const directGenericOverride = await request(`${BASE_EXPRESS}/api/doctor/prescriptions`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                Authorization: `Bearer ${token}`
            },
            body: JSON.stringify({
                patient_id: testPatientId,
                diagnosis: "Pain management",
                notes: "Aspirin for headaches",
                safety_override: true, // generic truthy without valid reason
                safety_override_reason: "",
                medicines: [{ medicine_name: "Aspirin", dosage: "325mg", frequency: "PRN", duration: "5 days" }]
            })
        });
        check(
            "TEST 4: Generic Truthy Override Rejected Without Reason",
            directGenericOverride.status === 422 &&
            directGenericOverride.body?.requires_clinician_reason === true,
            `Status: ${directGenericOverride.status}, requires_clinician_reason: ${directGenericOverride.body?.requires_clinician_reason}`
        );

        // ----------------------------------------------------------------------
        // TEST 5: Create a second OCR job for DDI test
        // ----------------------------------------------------------------------
        const [ocrJobDdiRes] = await pool.execute(
            `INSERT INTO prescription_ocr_jobs (
                patient_id, doctor_id, file_path, original_filename,
                mime_type, file_size_bytes, raw_extracted_text, candidate_fields,
                review_status, confidence_score
             ) VALUES (?, ?, 'uploads/prescriptions/mock_ddi.png', 'mock_ddi.png', 'image/png', 1024,
                       'Rx: Aspirin 325mg', '[]', 'pending_review', 0.95)`,
            [testPatientId, doctorId]
        );
        const ocrJobDdiId = ocrJobDdiRes.insertId;

        // OCR Confirmation Severe DDI Without Reason (Blocked)
        const ocrDdiBlocked = await request(`${BASE_EXPRESS}/api/doctor/prescriptions/confirm-ocr`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                Authorization: `Bearer ${token}`
            },
            body: JSON.stringify({
                job_id: ocrJobDdiId,
                diagnosis: "Pain management",
                notes: "OCR scan confirmed",
                confirmed_medicines: [{ medicine_name: "Aspirin", dosage: "325mg", frequency: "PRN", duration: "5 days" }]
            })
        });
        check(
            "TEST 5: OCR Confirmation Severe DDI Blocked Without Reason",
            ocrDdiBlocked.status === 422 &&
            ocrDdiBlocked.body?.safety_override_required === true,
            `Status: ${ocrDdiBlocked.status}, safety_override_required: ${ocrDdiBlocked.body?.safety_override_required}`
        );

        // ----------------------------------------------------------------------
        // TEST 6: Direct Entry Severe DDI With Valid Clinician Override Reason
        // ----------------------------------------------------------------------
        const directDdiAllowed = await request(`${BASE_EXPRESS}/api/doctor/prescriptions`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                Authorization: `Bearer ${token}`,
                "Idempotency-Key": `direct_override_${Date.now()}`
            },
            body: JSON.stringify({
                patient_id: testPatientId,
                diagnosis: "Acute coronary syndrome protocol",
                notes: "Under continuous clinical observation",
                safety_override: true,
                safety_override_reason: "Cardiology consult approved low-dose aspirin with INR monitoring",
                medicines: [{ medicine_name: "Aspirin", dosage: "75mg", frequency: "OD", duration: "7 days" }]
            })
        });
        check(
            "TEST 6: Direct Entry Severe DDI Allowed With Valid Clinician Reason",
            directDdiAllowed.status === 201 && Boolean(directDdiAllowed.body?.prescription_id),
            `Status: ${directDdiAllowed.status}, RxId: ${directDdiAllowed.body?.prescription_id}`
        );

        // Verify audit banner recorded in database notes
        if (directDdiAllowed.body?.prescription_id) {
            const [savedRx] = await pool.execute(
                `SELECT notes FROM prescriptions WHERE prescription_id = ?`,
                [directDdiAllowed.body.prescription_id]
            );
            check(
                "TEST 6.1: Clinician Override Audit Trail in Notes",
                savedRx[0]?.notes?.includes("[CLINICIAN OVERRIDE: Cardiology consult approved low-dose aspirin with INR monitoring]"),
                `Notes: ${savedRx[0]?.notes}`
            );
        }

        // ----------------------------------------------------------------------
        // TEST 7: OCR Confirmation Severe DDI With Valid Clinician Override Reason
        // ----------------------------------------------------------------------
        const ocrDdiAllowed = await request(`${BASE_EXPRESS}/api/doctor/prescriptions/confirm-ocr`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                Authorization: `Bearer ${token}`
            },
            body: JSON.stringify({
                job_id: ocrJobDdiId,
                diagnosis: "Acute coronary syndrome protocol",
                notes: "Confirmed from handwritten OCR note",
                safety_override: true,
                safety_override_reason: "INR level 2.1; short-term aspirin authorized by attending physician",
                confirmed_medicines: [{ medicine_name: "Aspirin", dosage: "75mg", frequency: "OD", duration: "7 days" }]
            })
        });
        check(
            "TEST 7: OCR Confirmation Allowed With Valid Clinician Reason",
            ocrDdiAllowed.status === 201 && Boolean(ocrDdiAllowed.body?.prescription_id),
            `Status: ${ocrDdiAllowed.status}, RxId: ${ocrDdiAllowed.body?.prescription_id}`
        );

        // Verify OCR job status updated to 'confirmed'
        const [confirmedJob] = await pool.execute(
            `SELECT review_status, confirmed_prescription_id FROM prescription_ocr_jobs WHERE job_id = ?`,
            [ocrJobDdiId]
        );
        check(
            "TEST 7.1: OCR Job Marked Confirmed With Linked Prescription ID",
            confirmedJob[0]?.review_status === "confirmed" &&
            confirmedJob[0]?.confirmed_prescription_id === ocrDdiAllowed.body?.prescription_id,
            `Review Status: ${confirmedJob[0]?.review_status}, Linked Rx: ${confirmedJob[0]?.confirmed_prescription_id}`
        );

        // ----------------------------------------------------------------------
        // TEST 8: Retry Confirmation of Already-Confirmed OCR Job (Idempotent / Duplicate Prevented)
        // ----------------------------------------------------------------------
        const ocrRetryRes = await request(`${BASE_EXPRESS}/api/doctor/prescriptions/confirm-ocr`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                Authorization: `Bearer ${token}`
            },
            body: JSON.stringify({
                job_id: ocrJobDdiId,
                diagnosis: "Acute coronary syndrome protocol",
                confirmed_medicines: [{ medicine_name: "Aspirin", dosage: "75mg", frequency: "OD", duration: "7 days" }]
            })
        });
        check(
            "TEST 8: Re-confirming Already-Confirmed OCR Job Prevents Duplication",
            (ocrRetryRes.status === 200 && ocrRetryRes.body?.duplicate_prevented === true) ||
            (ocrRetryRes.status === 400 && ocrRetryRes.body?.message?.includes("already")),
            `Status: ${ocrRetryRes.status}, duplicate_prevented: ${ocrRetryRes.body?.duplicate_prevented}`
        );

    } finally {
        await pool.end();
    }

    console.log("================================================================================");
    console.log(`TOTAL PRIORITY 2 TESTS: ${passed + failed} | PASSED: ${passed} | FAILED: ${failed}`);
    console.log("================================================================================");

    if (failed > 0) {
        process.exit(1);
    }
}

runTests().catch(err => {
    console.error("FATAL ERROR in test_priority2_unified_prescription_gate.js:", err);
    process.exit(1);
});
