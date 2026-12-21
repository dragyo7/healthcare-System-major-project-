/**
 * scratch/test_priority4_patient_semantics.js
 *
 * Priority 4 Regression Suite:
 * Proves that unknown patient facts (DOB, blood group, allergies) remain unknown/NULL
 * and do NOT become fabricated false data ("1990-01-01", "O+", "None", "No known allergies").
 * Traces missing values through:
 * 1. Patient self-registration
 * 2. Receptionist registration
 * 3. Doctor dossier retrieval
 * 4. CDS context sanitization (age calculation)
 * 5. Explicit NKDA preservation vs Unknown omission
 */

const assert = require("assert");
const fs = require("fs");
const path = require("path");
const mysql = require("../Portal Major P/Bhumi/Doctor portal/backend/node_modules/mysql2/promise");
const { sanitizePatientContext } = require("../Portal Major P/Bhumi/Doctor portal/backend/src/services/cdsBridgeService");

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
    console.log("   PRIORITY 4 REGRESSION SUITE: UNKNOWN CLINICAL DATA SEMANTICS                ");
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

        // 1. Patient self-registration with completely omitted DOB, gender, blood group, allergies
        const pSignupRes = await request(`${BASE_EXPRESS}/api/auth/patient/signup`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                full_name: "Sparse Data Patient",
                email: `sparse_patient_${uniqueTimestamp}@test.com`,
                password: "PatientPassword123!",
                phone: "9123456780",
                terms_accepted: true
                // date_of_birth, blood_group, allergies omitted
            })
        });

        check(
            "TEST 1.1: Patient self-registration completes successfully",
            pSignupRes.status === 201 && Boolean(pSignupRes.body?.patient?.patient_id),
            `Status: ${pSignupRes.status}`
        );

        const sparsePatientId = pSignupRes.body?.patient?.patient_id;

        // Query database directly to verify raw column values
        const [sparseDbRows] = await pool.execute(
            `SELECT date_of_birth, gender, blood_group, allergies FROM patients WHERE patient_id = ?`,
            [sparsePatientId]
        );
        const sparsePatient = sparseDbRows[0];

        check(
            "TEST 1.2: Missing DOB is saved as NULL (NOT '1990-01-01')",
            sparsePatient?.date_of_birth === null,
            `date_of_birth: ${sparsePatient?.date_of_birth}`
        );
        check(
            "TEST 1.3: Missing Blood Group is saved as NULL (NOT 'O+')",
            sparsePatient?.blood_group === null,
            `blood_group: ${sparsePatient?.blood_group}`
        );
        check(
            "TEST 1.4: Missing Allergies is saved as NULL (NOT 'None' or 'No known allergies')",
            sparsePatient?.allergies === null,
            `allergies: ${sparsePatient?.allergies}`
        );

        // 2. Receptionist patient registration with omitted allergies
        const recLogin = await request(`${BASE_EXPRESS}/api/auth/receptionist/login`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ email: "receptionist@gmail.com", password: "receptionist123" })
        });
        const recToken = recLogin.body?.token;

        const recRegRes = await request(`${BASE_EXPRESS}/api/receptionist/patients`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                Authorization: `Bearer ${recToken}`
            },
            body: JSON.stringify({
                full_name: "Receptionist Registered Patient",
                email: `rec_patient_${uniqueTimestamp}@test.com`,
                password: "PatientPass123!",
                phone: "9876543299",
                date_of_birth: "1975-08-20"
                // allergies and blood_group omitted
            })
        });

        check(
            "TEST 2.1: Receptionist patient registration succeeds",
            recRegRes.status === 201 && Boolean(recRegRes.body?.patient?.patient_id),
            `Status: ${recRegRes.status}`
        );

        const recPatientId = recRegRes.body?.patient?.patient_id;
        const [recDbRows] = await pool.execute(
            `SELECT blood_group, allergies FROM patients WHERE patient_id = ?`,
            [recPatientId]
        );
        const recDbPatient = recDbRows[0];

        check(
            "TEST 2.2: Receptionist patient missing allergy is saved as NULL (NOT 'No known allergies')",
            recDbPatient?.allergies === null,
            `allergies: ${recDbPatient?.allergies}`
        );

        // 3. Authenticate doctor and verify dossier API returns null (not fabricated strings)
        const docLogin = await request(`${BASE_EXPRESS}/api/auth/doctor/login`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ email: "doctor@gmail.com", password: "doctor123" })
        });
        const docToken = docLogin.body?.token;
        const doctorId = docLogin.body?.doctor?.doctor_id;

        // Authorize doctor for sparse patient
        await pool.execute(
            `INSERT INTO appointments (patient_id, doctor_id, appointment_date, start_time, end_time, status, reason)
             VALUES (?, ?, CURDATE(), '11:00:00', '11:30:00', 'confirmed', 'Clinical Review')`,
            [sparsePatientId, doctorId]
        );

        const dossierRes = await request(`${BASE_EXPRESS}/api/doctor/patients/${sparsePatientId}`, {
            headers: { Authorization: `Bearer ${docToken}` }
        });

        check(
            "TEST 3.1: Doctor Dossier API returns raw nulls for unknown fields",
            dossierRes.status === 200 &&
            dossierRes.body?.patient?.date_of_birth === null &&
            dossierRes.body?.patient?.blood_group === null &&
            dossierRes.body?.patient?.allergies === null,
            `DOB: ${dossierRes.body?.patient?.date_of_birth}, Blood: ${dossierRes.body?.patient?.blood_group}, Allergies: ${dossierRes.body?.patient?.allergies}`
        );

        // 4. CDS Context Sanitization: verify calculateAge returns null when DOB is null
        const sanitizedContext = sanitizePatientContext({
            patient: dossierRes.body?.patient,
            symptoms: [],
            medical_history: [],
            prescriptions: [],
            medical_reports: []
        });

        check(
            "TEST 4.1: CDS PatientContext age is null when DOB is unknown (not 36 or default)",
            sanitizedContext.age === null,
            `Context Age: ${sanitizedContext.age}`
        );
        check(
            "TEST 4.2: CDS PatientContext allergies array is empty [] when unknown",
            Array.isArray(sanitizedContext.allergies) && sanitizedContext.allergies.length === 0,
            `Context Allergies: ${JSON.stringify(sanitizedContext.allergies)}`
        );

        // 5. Explicit NKDA preservation vs Unknown omission
        const explicitNkdaContext = sanitizePatientContext({
            patient: {
                date_of_birth: "1995-04-10",
                gender: "Male",
                allergies: "No known drug allergies"
            },
            symptoms: [],
            medical_history: [],
            prescriptions: [],
            medical_reports: []
        });

        check(
            "TEST 5.1: Explicit NKDA documentation is captured in allergies if documented",
            explicitNkdaContext.allergies.includes("No known drug allergies"),
            `Context Allergies: ${JSON.stringify(explicitNkdaContext.allergies)}`
        );

    } finally {
        await pool.end();
    }

    console.log("================================================================================");
    console.log(`TOTAL PRIORITY 4 TESTS: ${passed + failed} | PASSED: ${passed} | FAILED: ${failed}`);
    console.log("================================================================================");

    if (failed > 0) {
        process.exit(1);
    }
}

runTests().catch(err => {
    console.error("FATAL ERROR in test_priority4_patient_semantics.js:", err);
    process.exit(1);
});
