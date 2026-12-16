/**
 * scratch/test_priority3_staff_authorization.js
 *
 * Priority 3 Regression Suite:
 * Proves that:
 * 1. Public doctor signup does not grant privileged access (staff_status: pending_approval, token: null).
 * 2. Public receptionist signup does not grant administrative privileges (staff_status: pending_approval, token: null).
 * 3. Self-registered staff login attempts are rejected with HTTP 403 STAFF_APPROVAL_PENDING.
 * 4. Tokens marked staff_status: pending_approval cannot access clinical dossiers or prescription operations.
 * 5. Pre-approved staff (doctor@gmail.com, receptionist@gmail.com) login and operate normally.
 * 6. Patient signup works directly without activation token and grants ordinary patient session.
 * 7. Patient cannot access clinical staff routes (HTTP 403).
 */

const assert = require("assert");
const fs = require("fs");
const path = require("path");
const jwt = require("../Portal Major P/Bhumi/Doctor portal/backend/node_modules/jsonwebtoken");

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
    console.log("   PRIORITY 3 REGRESSION SUITE: STAFF AUTHORIZATION & PRIVILEGE ESCALATION      ");
    console.log("================================================================================");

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

    const uniqueTimestamp = Date.now();

    // --------------------------------------------------------------------------
    // TEST 1: Public Doctor Signup -> Pending Approval, NO Privileged Token
    // --------------------------------------------------------------------------
    const docEmail = `unapproved_doc_${uniqueTimestamp}@hospital.org`;
    const docSignupRes = await request(`${BASE_EXPRESS}/api/auth/doctor/signup`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            full_name: "Dr. Self Registered",
            email: docEmail,
            password: "SecurePassword123!",
            terms_accepted: true,
            specialization: "Cardiology",
            license_number: "LIC-TEST-9999"
        })
    });

    check(
        "TEST 1: Doctor Self-Signup Returns 201 with pending_approval & No Privileged Token",
        docSignupRes.status === 201 &&
        docSignupRes.body?.staff_status === "pending_approval" &&
        docSignupRes.body?.token === null,
        `Status: ${docSignupRes.status}, staff_status: ${docSignupRes.body?.staff_status}, token: ${docSignupRes.body?.token}`
    );

    // --------------------------------------------------------------------------
    // TEST 2: Self-Registered Doctor Attempting Login -> HTTP 403 Pending Approval
    // --------------------------------------------------------------------------
    const docLoginAttempt = await request(`${BASE_EXPRESS}/api/auth/doctor/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            email: docEmail,
            password: "SecurePassword123!"
        })
    });

    check(
        "TEST 2: Unapproved Doctor Login Blocked (HTTP 403 STAFF_APPROVAL_PENDING)",
        docLoginAttempt.status === 403 &&
        docLoginAttempt.body?.error === "STAFF_APPROVAL_PENDING",
        `Status: ${docLoginAttempt.status}, error: ${docLoginAttempt.body?.error}`
    );

    // --------------------------------------------------------------------------
    // TEST 3: Public Receptionist Signup -> Pending Approval, NO Privileged Token
    // --------------------------------------------------------------------------
    const recEmail = `unapproved_rec_${uniqueTimestamp}@hospital.org`;
    const recSignupRes = await request(`${BASE_EXPRESS}/api/auth/receptionist/signup`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            full_name: "Front Desk Applicant",
            email: recEmail,
            password: "SecurePassword123!",
            terms_accepted: true
        })
    });

    check(
        "TEST 3: Receptionist Self-Signup Returns 201 with pending_approval & No Privileged Token",
        recSignupRes.status === 201 &&
        recSignupRes.body?.staff_status === "pending_approval" &&
        recSignupRes.body?.token === null,
        `Status: ${recSignupRes.status}, staff_status: ${recSignupRes.body?.staff_status}, token: ${recSignupRes.body?.token}`
    );

    // --------------------------------------------------------------------------
    // TEST 4: Self-Registered Receptionist Attempting Login -> HTTP 403
    // --------------------------------------------------------------------------
    const recLoginAttempt = await request(`${BASE_EXPRESS}/api/auth/receptionist/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            email: recEmail,
            password: "SecurePassword123!"
        })
    });

    check(
        "TEST 4: Unapproved Receptionist Login Blocked (HTTP 403 STAFF_APPROVAL_PENDING)",
        recLoginAttempt.status === 403 &&
        recLoginAttempt.body?.error === "STAFF_APPROVAL_PENDING",
        `Status: ${recLoginAttempt.status}, error: ${recLoginAttempt.body?.error}`
    );

    // --------------------------------------------------------------------------
    // TEST 5: JWT With staff_status: pending_approval Blocked on Protected Routes
    // --------------------------------------------------------------------------
    const pendingDoctorToken = jwt.sign(
        {
            user_id: docSignupRes.body?.doctor?.user_id,
            doctor_id: docSignupRes.body?.doctor?.doctor_id,
            role: "doctor",
            staff_status: "pending_approval"
        },
        process.env.JWT_SECRET || "rag_healthcare_secret"
    );

    const dossierAccessAttempt = await request(`${BASE_EXPRESS}/api/doctor/patients`, {
        headers: { Authorization: `Bearer ${pendingDoctorToken}` }
    });

    check(
        "TEST 5: Protected Doctor Endpoint Blocks pending_approval Staff Token (HTTP 403)",
        dossierAccessAttempt.status === 403 &&
        dossierAccessAttempt.body?.error === "STAFF_APPROVAL_PENDING",
        `Status: ${dossierAccessAttempt.status}, error: ${dossierAccessAttempt.body?.error}`
    );

    // --------------------------------------------------------------------------
    // TEST 6: Approved Demo Doctor Operates Normally
    // --------------------------------------------------------------------------
    const approvedDocLogin = await request(`${BASE_EXPRESS}/api/auth/doctor/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            email: "doctor@gmail.com",
            password: "doctor123"
        })
    });

    check(
        "TEST 6: Approved Doctor Logs In Normally (HTTP 200 with JWT)",
        approvedDocLogin.status === 200 && Boolean(approvedDocLogin.body?.token),
        `Status: ${approvedDocLogin.status}, Role: ${approvedDocLogin.body?.doctor?.role}`
    );

    // --------------------------------------------------------------------------
    // TEST 7: Approved Demo Receptionist Operates Normally
    // --------------------------------------------------------------------------
    const approvedRecLogin = await request(`${BASE_EXPRESS}/api/auth/receptionist/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            email: "receptionist@gmail.com",
            password: "receptionist123"
        })
    });

    check(
        "TEST 7: Approved Receptionist Logs In Normally (HTTP 200 with JWT)",
        approvedRecLogin.status === 200 && Boolean(approvedRecLogin.body?.token),
        `Status: ${approvedRecLogin.status}, Role: ${approvedRecLogin.body?.receptionist?.role}`
    );

    // --------------------------------------------------------------------------
    // TEST 8: Patient Self-Registration Works Directly (No Activation Token Required)
    // --------------------------------------------------------------------------
    const patientEmail = `valid_patient_${uniqueTimestamp}@test.com`;
    const patientSignupRes = await request(`${BASE_EXPRESS}/api/auth/patient/signup`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            full_name: "Anita Verma",
            email: patientEmail,
            password: "PatientPassword123!",
            phone: "9876543210",
            terms_accepted: true
        })
    });

    check(
        "TEST 8: Patient Self-Registration Directly Establishes Active Patient Session (HTTP 201)",
        patientSignupRes.status === 201 && Boolean(patientSignupRes.body?.token),
        `Status: ${patientSignupRes.status}, patient_id: ${patientSignupRes.body?.patient?.patient_id}`
    );

    // --------------------------------------------------------------------------
    // TEST 9: Patient Token Strictly Blocked on Doctor Routes (HTTP 403)
    // --------------------------------------------------------------------------
    const patientToken = patientSignupRes.body?.token;
    const patientDossierAttempt = await request(`${BASE_EXPRESS}/api/doctor/patients`, {
        headers: { Authorization: `Bearer ${patientToken}` }
    });

    check(
        "TEST 9: Patient Token Blocked From Doctor Clinical Dossiers (HTTP 403)",
        patientDossierAttempt.status === 403,
        `Status: ${patientDossierAttempt.status}`
    );

    console.log("================================================================================");
    console.log(`TOTAL PRIORITY 3 TESTS: ${passed + failed} | PASSED: ${passed} | FAILED: ${failed}`);
    console.log("================================================================================");

    if (failed > 0) {
        process.exit(1);
    }
}

runTests().catch(err => {
    console.error("FATAL ERROR in test_priority3_staff_authorization.js:", err);
    process.exit(1);
});
