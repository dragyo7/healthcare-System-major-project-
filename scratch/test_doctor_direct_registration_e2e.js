/**
 * scratch/test_doctor_direct_registration_e2e.js
 *
 * Comprehensive End-to-End Test Suite for Direct Doctor Registration & Immediate Login:
 *
 * Test A: New Doctor Signup (API 201, DB persistence in users & doctors, usable immediately)
 * Test B: Immediate Doctor Login (API 200, JWT token issued, protected doctor API access)
 * Test C: Negative Authentication & Authorization (Wrong password, duplicate email, missing fields,
 *         missing consent, role guard rejection, unauthenticated rejection, BOLA defense)
 * Test D: Existing Account Compatibility (Doctor, Patient, Receptionist logins remain 100% intact)
 * Test E: Database Safety Invariant (Primary rag_healthcare is 100% untouched)
 */

const path = require("path");
const mysql = require(path.join(__dirname, "../Portal Major P/Bhumi/Doctor portal/backend/node_modules/mysql2/promise"));
const crypto = require("crypto");
const fs = require("fs");

const PORT = 5001;
const BASE_URL = `http://127.0.0.1:${PORT}`;

let passCount = 0;
let failCount = 0;

function assert(condition, message) {
    if (condition) {
        console.log(`  ✓ [PASS] ${message}`);
        passCount++;
    } else {
        console.error(`  ✗ [FAIL] ${message}`);
        failCount++;
    }
}

async function api(endpoint, options = {}) {
    const url = `${BASE_URL}${endpoint}`;
    const res = await fetch(url, options);
    let data = {};
    const ct = res.headers.get("content-type") || "";
    if (ct.includes("application/json")) {
        data = await res.json().catch(() => ({}));
    }
    return { status: res.status, data, headers: res.headers };
}

async function runTests() {
    console.log("==========================================================================");
    console.log("     CDSS DIRECT DOCTOR REGISTRATION & IMMEDIATE LOGIN SUITE              ");
    console.log("==========================================================================\n");

    const pool = mysql.createPool({
        host: "localhost",
        user: "root",
        password: "bhumi",
        database: "rag_healthcare_test"
    });

    const primaryPool = mysql.createPool({
        host: "localhost",
        user: "root",
        password: "bhumi",
        database: "rag_healthcare"
    });

    // Record baseline primary DB counts
    const [pUsers] = await primaryPool.query("SELECT COUNT(*) as c FROM users");
    const [pDocs] = await primaryPool.query("SELECT COUNT(*) as c FROM doctors");
    const baselinePrimaryUsers = pUsers[0].c;
    const baselinePrimaryDocs = pDocs[0].c;

    const uniqueSuffix = Date.now().toString().slice(-6);
    const testDocEmail = `dr.synthetic_${uniqueSuffix}@hospital.org`;
    const testDocPass = "DoctorPass2026!";
    const testDocName = `Dr. Alexander Bennett ${uniqueSuffix}`;
    const testDocLicense = `MCI-2026-${uniqueSuffix}`;

    try {
        // =====================================================================
        // SECTION A: NEW DOCTOR SIGNUP
        // =====================================================================
        console.log("► SECTION A: Direct Doctor Registration");

        const signupRes = await api("/api/auth/doctor/signup", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                full_name: testDocName,
                email: testDocEmail,
                password: testDocPass,
                phone: "+91 9876543210",
                specialization: "Cardiology",
                qualification: "MBBS, MD",
                license_number: testDocLicense,
                terms_accepted: true
            })
        });

        assert(signupRes.status === 201, `Doctor signup returns HTTP 201 (Actual: ${signupRes.status})`);
        assert(signupRes.data.token && typeof signupRes.data.token === "string", "Doctor signup returns valid JWT token");
        assert(signupRes.data.doctor && signupRes.data.doctor.email === testDocEmail, "Doctor signup returns matching doctor profile");
        assert(signupRes.data.doctor.role === "doctor", "Doctor signup role is strictly 'doctor'");
        assert(signupRes.data.doctor.specialization === "Cardiology", "Specialization preserved correctly in response");
        assert(signupRes.data.doctor.doctor_id > 0, `Doctor ID assigned and returned (${signupRes.data.doctor.doctor_id})`);

        // Verify persistence in MySQL test database
        const [dbUsers] = await pool.query(
            "SELECT user_id, full_name, email, password, role FROM users WHERE email = ?",
            [testDocEmail]
        );
        assert(dbUsers.length === 1, `Doctor user record persisted in MySQL test database`);
        assert(dbUsers[0].role === "doctor", `Persisted user has role 'doctor'`);
        assert(!dbUsers[0].password.startsWith("!ACTIVATION_PENDING$"), "Doctor password is real bcrypt hash, NOT activation pending");

        const [dbDocs] = await pool.query(
            "SELECT doctor_id, user_id, specialization, qualification, license_number FROM doctors WHERE user_id = ?",
            [dbUsers[0].user_id]
        );
        assert(dbDocs.length === 1, `Doctor profile record persisted in doctors table`);
        assert(dbDocs[0].specialization === "Cardiology", `Persisted specialization matches input`);
        assert(dbDocs[0].license_number === testDocLicense, `Persisted license number matches input`);

        const signupToken = signupRes.data.token;

        // =====================================================================
        // SECTION B: IMMEDIATE DOCTOR LOGIN
        // =====================================================================
        console.log("\n► SECTION B: Immediate Doctor Login & Protected API Access");

        const loginRes = await api("/api/auth/doctor/login", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                email: testDocEmail,
                password: testDocPass
            })
        });

        assert(loginRes.status === 200, `Immediate doctor login returns HTTP 200 without activation key (Actual: ${loginRes.status})`);
        assert(loginRes.data.token && typeof loginRes.data.token === "string", "Login returns authoritative JWT token");
        assert(loginRes.data.doctor && loginRes.data.doctor.email === testDocEmail, "Login returns doctor user object");
        assert(loginRes.data.doctor.doctor_id === dbDocs[0].doctor_id, "Login returns correct doctor_id");

        const loginToken = loginRes.data.token;

        // Access protected doctor profile using both signupToken and loginToken
        const profileWithSignupToken = await api("/api/doctor/profile", {
            headers: { Authorization: `Bearer ${signupToken}` }
        });
        assert(profileWithSignupToken.status === 200, `Protected doctor profile accessible with signup token (HTTP 200)`);
        assert(profileWithSignupToken.data.doctor.full_name === testDocName, "Doctor profile full_name matches registered name");

        const profileWithLoginToken = await api("/api/doctor/profile", {
            headers: { Authorization: `Bearer ${loginToken}` }
        });
        assert(profileWithLoginToken.status === 200, `Protected doctor profile accessible with login token (HTTP 200)`);

        // Test update doctor profile and reload persistence
        const updateRes = await api("/api/doctor/profile", {
            method: "PUT",
            headers: {
                "Content-Type": "application/json",
                Authorization: `Bearer ${loginToken}`
            },
            body: JSON.stringify({
                full_name: testDocName,
                phone: "+91 9998887776",
                bio: "Senior Interventional Cardiologist with extensive clinical practice."
            })
        });
        assert(updateRes.status === 200, `Doctor profile updated successfully (HTTP 200)`);

        const verifyUpdate = await api("/api/doctor/profile", {
            headers: { Authorization: `Bearer ${loginToken}` }
        });
        assert(verifyUpdate.data.doctor.bio.includes("Senior Interventional Cardiologist"), "Updated bio persists across reloads in database");

        // =====================================================================
        // SECTION C: NEGATIVE AUTHENTICATION & AUTHORIZATION
        // =====================================================================
        console.log("\n► SECTION C: Negative Authentication & Security Boundaries");

        // C1: Incorrect password rejected
        const wrongPassRes = await api("/api/auth/doctor/login", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                email: testDocEmail,
                password: "WrongPassword999"
            })
        });
        assert(wrongPassRes.status === 401, `Incorrect password rejected with HTTP 401 (Actual: ${wrongPassRes.status})`);

        // C2: Duplicate registration rejected
        const duplicateRes = await api("/api/auth/doctor/signup", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                full_name: "Duplicate Doctor Attempt",
                email: testDocEmail,
                password: "ValidPassword123!",
                terms_accepted: true
            })
        });
        assert(duplicateRes.status === 400, `Duplicate email registration rejected with HTTP 400 (Actual: ${duplicateRes.status})`);
        assert(duplicateRes.data.message.includes("already registered"), "Duplicate registration returns clear error message");

        // C3: Missing required fields rejected
        const missingFieldsRes = await api("/api/auth/doctor/signup", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                full_name: "",
                email: "incomplete@hospital.org",
                password: "short",
                terms_accepted: true
            })
        });
        assert(missingFieldsRes.status === 400, `Missing required fields rejected with HTTP 400 (Actual: ${missingFieldsRes.status})`);

        // C4: Missing terms/consent rejected
        const noConsentRes = await api("/api/auth/doctor/signup", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                full_name: "Dr. No Consent",
                email: `dr.noconsent_${uniqueSuffix}@hospital.org`,
                password: "ValidPassword123!",
                terms_accepted: false
            })
        });
        assert(noConsentRes.status === 400, `Missing ethics consent rejected with HTTP 400 (Actual: ${noConsentRes.status})`);

        // C5: Arbitrary user_id / doctor_id injection rejected
        const injectionRes = await api("/api/auth/doctor/signup", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                user_id: 1,
                doctor_id: 1,
                full_name: "Injection Doctor",
                email: `dr.inject_${uniqueSuffix}@hospital.org`,
                password: "ValidPassword123!",
                terms_accepted: true
            })
        });
        assert(injectionRes.status === 400, `Arbitrary identifier injection rejected with HTTP 400 (Actual: ${injectionRes.status})`);

        // C6: Unauthenticated user rejected on doctor API
        const unauthRes = await api("/api/doctor/profile");
        assert(unauthRes.status === 401, `Unauthenticated request to doctor API rejected with HTTP 401 (Actual: ${unauthRes.status})`);

        // C7: Patient token cannot access doctor API
        const patientLoginRes = await api("/api/auth/patient/login", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                email: "aarav@gmail.com",
                password: "patient123"
            })
        });
        assert(patientLoginRes.status === 200, "Existing patient login succeeds (HTTP 200)");
        const patientToken = patientLoginRes.data.token;

        const crossRoleRes = await api("/api/doctor/profile", {
            headers: { Authorization: `Bearer ${patientToken}` }
        });
        assert(crossRoleRes.status === 403, `Patient token rejected on Doctor API with HTTP 403 (Actual: ${crossRoleRes.status})`);

        // C8: Newly registered doctor BOLA defense on unlinked patient records
        // Patient ID 1 is not assigned to this new doctor
        const unlinkedDossierRes = await api("/api/doctor/patients/1", {
            headers: { Authorization: `Bearer ${loginToken}` }
        });
        assert(
            unlinkedDossierRes.status === 403 || unlinkedDossierRes.status === 404,
            `Newly registered doctor cannot access unlinked patient record (Status: ${unlinkedDossierRes.status})`
        );

        // =====================================================================
        // SECTION D: EXISTING ACCOUNT COMPATIBILITY
        // =====================================================================
        console.log("\n► SECTION D: Existing Account Compatibility");

        const existingDocRes = await api("/api/auth/doctor/login", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                email: "doctor@gmail.com",
                password: "doctor123"
            })
        });
        assert(existingDocRes.status === 200, "Existing primary doctor (doctor@gmail.com) logs in successfully (HTTP 200)");
        assert(existingDocRes.data.doctor.role === "doctor", "Existing doctor role is preserved");

        const existingRecRes = await api("/api/auth/receptionist/login", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                email: "receptionist@gmail.com",
                password: "receptionist123"
            })
        });
        assert(existingRecRes.status === 200, "Existing receptionist logs in successfully (HTTP 200)");

        // =====================================================================
        // SECTION E: DATABASE SAFETY INVARIANT
        // =====================================================================
        console.log("\n► SECTION E: Primary Database Safety Invariant");

        const [pUsersAfter] = await primaryPool.query("SELECT COUNT(*) as c FROM users");
        const [pDocsAfter] = await primaryPool.query("SELECT COUNT(*) as c FROM doctors");

        assert(
            pUsersAfter[0].c === baselinePrimaryUsers,
            `Primary database users count 100% UNTOUCHED (${pUsersAfter[0].c} === ${baselinePrimaryUsers})`
        );
        assert(
            pDocsAfter[0].c === baselinePrimaryDocs,
            `Primary database doctors count 100% UNTOUCHED (${pDocsAfter[0].c} === ${baselinePrimaryDocs})`
        );

    } finally {
        await pool.end();
        await primaryPool.end();
    }

    console.log("\n==========================================================================");
    console.log(`RESULTS: ${passCount} PASSED, ${failCount} FAILED`);
    console.log("==========================================================================");

    if (failCount > 0) {
        process.exit(1);
    }
}

runTests().catch((err) => {
    console.error("Test execution error:", err);
    process.exit(1);
});
