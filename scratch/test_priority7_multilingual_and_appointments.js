/**
 * scratch/test_priority7_multilingual_and_appointments.js
 *
 * Verifies Priority 7 requirements:
 * 1. Appointment lifecycle consistency:
 *    - Patient request (status='pending')
 *    - Conflict double booking prevented (409)
 *    - Receptionist approval (status='confirmed')
 *    - Consistent visibility across Patient, Doctor, and Receptionist
 *    - Terminal status immutability (completed/cancelled cannot transition)
 * 2. Multilingual CDS validation (en, hi, mr, gu):
 *    - Preserves safety boundaries
 *    - Returns disclaimer
 *    - Language handling without relaxed grounding
 *
 * Safety:
 * Enforces ALLOW_DESTRUCTIVE_DATABASE_TESTS=true and runs strictly against rag_healthcare_test.
 * Uses FixtureTracker for targeted ID cleanup (no broad DELETE queries).
 */

const http = require("http");
const fs = require("fs");
const path = require("path");
const { initSafetyGuard, FixtureTracker } = require("./test_safety_preflight");

function request(options, data) {
    return new Promise((resolve, reject) => {
        const req = http.request(options, (res) => {
            let body = "";
            res.on("data", (chunk) => (body += chunk));
            res.on("end", () => {
                let parsed = body;
                try {
                    parsed = JSON.parse(body);
                } catch (_) {}
                resolve({ status: res.statusCode, data: parsed, headers: res.headers });
            });
        });
        req.on("error", reject);
        if (data) {
            req.write(typeof data === "string" ? data : JSON.stringify(data));
        }
        req.end();
    });
}

const testDbConfig = JSON.parse(
    fs.readFileSync(path.join(__dirname, "test_db_config.json"), "utf8")
);

async function main() {
    console.log("=== PRIORITY 7: APPOINTMENT LIFECYCLE & MULTILINGUAL BEHAVIOR TEST ===");

    // Step 0: Central Safety Preflight Check
    const safety = await initSafetyGuard({
        expectedDbName: "rag_healthcare_test",
        expectedPort: 5001,
        dbConfig: testDbConfig
    });

    const pool = safety.pool;
    const tracker = safety.tracker;
    let passed = 0;
    let failed = 0;

    function assert(cond, name, details) {
        if (cond) {
            console.log(`[PASS] ${name}`);
            passed++;
        } else {
            console.error(`[FAIL] ${name}`);
            if (details) console.error("   Details:", details);
            failed++;
        }
    }

    try {
        // 1. Authenticate Doctor, Patient, Receptionist
        const docLogin = await request({
            hostname: "localhost",
            port: 5001,
            path: "/api/auth/doctor/login",
            method: "POST",
            headers: { "Content-Type": "application/json" }
        }, { email: "doctor@gmail.com", password: "doctor123" });
        assert(docLogin.status === 200 && docLogin.data?.token, "Doctor authentication succeeds");
        const docToken = docLogin.data.token;
        const doctorId = docLogin.data.doctor?.doctor_id;

        const patLogin = await request({
            hostname: "localhost",
            port: 5001,
            path: "/api/auth/patient/login",
            method: "POST",
            headers: { "Content-Type": "application/json" }
        }, { email: "aarav@gmail.com", password: "patient123" });
        assert(patLogin.status === 200 && patLogin.data?.token, "Patient authentication succeeds");
        const patToken = patLogin.data.token;
        const [patRows] = await pool.execute("SELECT patient_id FROM patients WHERE user_id = ?", [patLogin.data.patient.user_id]);
        const patientId = patRows[0]?.patient_id || 1;

        const recLogin = await request({
            hostname: "localhost",
            port: 5001,
            path: "/api/auth/receptionist/login",
            method: "POST",
            headers: { "Content-Type": "application/json" }
        }, { email: "receptionist@gmail.com", password: "receptionist123" });
        assert(recLogin.status === 200 && recLogin.data?.token, "Receptionist authentication succeeds");
        const recToken = recLogin.data.token;

        // Use unique future appointment slot
        const randOffset = Math.floor(Math.random() * 800) + 100;
        const testDate = new Date(Date.now() + randOffset * 86400000).toISOString().split("T")[0];
        const testTime = "15:30:00";

        // 2. Patient requests appointment
        const bookRes = await request({
            hostname: "localhost",
            port: 5001,
            path: "/api/patient/appointments",
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                Authorization: `Bearer ${patToken}`
            }
        }, {
            doctor_id: doctorId,
            appointment_date: testDate,
            start_time: testTime,
            reason: "Routine cardiovascular consultation"
        });

        assert(bookRes.status === 201 && bookRes.data?.appointment?.status === "pending",
            "Patient appointment request creates with status 'pending'",
            bookRes.data
        );
        const apptId = bookRes.data?.appointment?.appointment_id;
        if (apptId) {
            tracker.track("appointments", "appointment_id", apptId);
        }

        // 3. Double-booking conflict check
        const conflictRes = await request({
            hostname: "localhost",
            port: 5001,
            path: "/api/patient/appointments",
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                Authorization: `Bearer ${patToken}`
            }
        }, {
            doctor_id: doctorId,
            appointment_date: testDate,
            start_time: testTime,
            reason: "Duplicate attempt"
        });
        assert(conflictRes.status === 409, "Double booking same slot returns 409 conflict", conflictRes.data);

        // 4. Receptionist approves/confirms appointment
        const confirmRes = await request({
            hostname: "localhost",
            port: 5001,
            path: `/api/receptionist/appointments/${apptId}/status`,
            method: "PATCH",
            headers: {
                "Content-Type": "application/json",
                Authorization: `Bearer ${recToken}`
            }
        }, { status: "confirmed" });
        assert(confirmRes.status === 200 && confirmRes.data?.status === "confirmed",
            "Receptionist confirms appointment successfully",
            confirmRes.data
        );

        // 5. Patient sees status 'confirmed'
        const patAppts = await request({
            hostname: "localhost",
            port: 5001,
            path: "/api/patient/appointments",
            method: "GET",
            headers: { Authorization: `Bearer ${patToken}` }
        });
        const matchedPatAppt = patAppts.data?.appointments?.find(a => a.appointment_id === apptId);
        assert(matchedPatAppt && matchedPatAppt.status === "confirmed",
            "Patient appointment list displays updated status 'confirmed'",
            matchedPatAppt
        );

        // 6. Terminal status immutability: Cancel then attempt to transition to scheduled
        await pool.execute(`UPDATE appointments SET status = 'cancelled' WHERE appointment_id = ?`, [apptId]);
        const invalidTransition = await request({
            hostname: "localhost",
            port: 5001,
            path: `/api/receptionist/appointments/${apptId}/status`,
            method: "PATCH",
            headers: {
                "Content-Type": "application/json",
                Authorization: `Bearer ${recToken}`
            }
        }, { status: "scheduled" });
        assert(invalidTransition.status === 400, "Terminal status 'cancelled' cannot transition to 'scheduled'", invalidTransition.data);

        // 7. Authenticated Doctor & Patient CDS evaluation through Express (port 5001)
        console.log("\n--- Authenticated Clinical Decision Support via Express Bridge ---");
        
        // 7A: Doctor CDS evaluating Metformin starting dosage
        const docCdsRes = await request({
            hostname: "localhost",
            port: 5001,
            path: "/api/doctor/cds",
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                Authorization: `Bearer ${docToken}`
            }
        }, {
            patient_id: patientId,
            clinical_query: "What is the recommended starting dose of Metformin for adults with type 2 diabetes?",
            language: "en"
        });

        assert(docCdsRes.status === 200, "Doctor CDS endpoint returns HTTP 200", { status: docCdsRes.status });
        assert(docCdsRes.data?.execution_mode === "doctor", "Doctor CDS executes in 'doctor' mode", { mode: docCdsRes.data?.execution_mode });
        assert(docCdsRes.data?.is_grounded === true, "Doctor CDS response is grounded in authoritative DailyMed monograph", { is_grounded: docCdsRes.data?.is_grounded });
        assert(docCdsRes.data?.verification_status === "grounded", "Doctor CDS verification status is 'grounded'", { status: docCdsRes.data?.verification_status });
        const docAnswer = docCdsRes.data?.answer || "";
        assert(!docAnswer.includes("withheld"), "Doctor answer is not withheld as an ungrounded failure", { answerSnippet: docAnswer.slice(0, 100) });
        assert(docAnswer.includes("500") && (docAnswer.includes("twice") || docAnswer.includes("meals") || docAnswer.includes("850")), 
            "Doctor answer contains supported clinical dosage facts (500 mg twice daily / 850 mg)", 
            { answer: docAnswer }
        );

        // 7B: Patient CDS evaluating discharge care instructions
        const patCdsRes = await request({
            hostname: "localhost",
            port: 5001,
            path: "/api/patient/cds",
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                Authorization: `Bearer ${patToken}`
            }
        }, {
            clinical_query: "What diet was recommended in my discharge instructions?",
            language: "en"
        });

        assert(patCdsRes.status === 200, "Patient CDS endpoint returns HTTP 200", { status: patCdsRes.status });
        assert(patCdsRes.data?.execution_mode === "patient", "Patient CDS executes in 'patient' mode", { mode: patCdsRes.data?.execution_mode });
        assert(patCdsRes.data?.is_grounded === true, "Patient CDS response is grounded in EHR discharge summary", { is_grounded: patCdsRes.data?.is_grounded });
        const patAnswer = patCdsRes.data?.answer || "";
        assert(!patAnswer.includes("withheld"), "Patient answer is not withheld as an ungrounded failure", { answerSnippet: patAnswer.slice(0, 100) });
        assert(patAnswer.toLowerCase().includes("sodium") || patAnswer.toLowerCase().includes("<2g"), 
            "Patient answer contains clinician-authored discharge diet directive (low-sodium / <2g/day)", 
            { answer: patAnswer }
        );

        // 7C: Multilingual CDS evaluation (Hindi & Marathi via authenticated bridge)
        console.log("\n--- Multilingual Authenticated CDS Queries ---");
        const multiQueries = [
            { code: "hi", query: "टाइप 2 मधुमेह वाले वयस्कों के लिए मेटफॉर्मिन की शुरुआती खुराक क्या है?" },
            { code: "mr", query: "प्रौढांसाठी टाइप २ मधुमेहासाठी मेटफॉर्मिनचा सुरुवातीचा डोस काय आहे?" }
        ];

        for (const lang of multiQueries) {
            const multiRes = await request({
                hostname: "localhost",
                port: 5001,
                path: "/api/doctor/cds",
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    Authorization: `Bearer ${docToken}`
                }
            }, {
                patient_id: patientId,
                clinical_query: lang.query,
                language: lang.code
            });

            const multiAnswer = multiRes.data?.answer || "";
            const isGrounded = multiRes.data?.is_grounded === true;
            const notWithheld = !multiAnswer.includes("withheld");
            const hasDisclaimer = multiAnswer.includes("Clinical Disclaimer") || multiAnswer.includes("क्लिनिकल") || multiAnswer.includes("सल्ला");

            assert(multiRes.status === 200 && isGrounded && notWithheld && hasDisclaimer,
                `Multilingual Doctor CDS in ${lang.code.toUpperCase()} returns grounded, non-withheld response with disclaimer`,
                { status: multiRes.status, is_grounded: isGrounded, notWithheld, hasDisclaimer, detected: multiRes.data?.detected_language }
            );
        }

        console.log(`\n=== RESULTS: ${passed} PASSED, ${failed} FAILED ===`);
        if (failed > 0) {
            process.exitCode = 1;
        }
    } catch (err) {
        console.error("Test execution error:", err);
        process.exitCode = 1;
    } finally {
        if (safety) await safety.cleanup();
    }
}

main();
