/**
 * test_consultation_endpoints.js
 *
 * Verifies Appointment-Scoped Telehealth Consultation endpoints:
 * 1. Unauthenticated rejection (401)
 * 2. Confirmed appointment status enforcement (pending -> 400 APPOINTMENT_NOT_CONFIRMED)
 * 3. Consultation join window enforcement (future date -> 400 JOIN_WINDOW_NOT_OPEN)
 * 4. Active appointment within window -> 200 with deterministic room binding
 * 5. Patient consultation token matching doctor room identically
 * 6. Cross-role and cross-user BOLA attack prevention (403/404 rejection)
 * 7. Inactive / cancelled appointment prevention (400 APPOINTMENT_INACTIVE)
 * 8. LiveKit token generation service directly with configured credentials
 */

const { httpRequest, generateToken, mysql, DB_CONFIG } = require("./testHelper");

async function runVerification() {
  console.log("==========================================================================");
  console.log("     APPOINTMENT-SCOPED TELEHEALTH CONSULTATION ENDPOINTS TEST SUITE      ");
  console.log("==========================================================================\n");

  const db = await mysql.createConnection(DB_CONFIG);

  try {
    console.log("► [Setup] Verifying test doctors and patients in rag_healthcare_test...");

    const [docRows] = await db.execute("SELECT d.doctor_id, d.user_id, u.email FROM doctors d JOIN users u ON d.user_id = u.user_id LIMIT 2");
    if (docRows.length < 2) {
      throw new Error("Requires at least two doctors in test database.");
    }
    const doc1 = docRows[0];
    const doc2 = docRows[1];

    const [patRows] = await db.execute("SELECT p.patient_id, p.user_id, u.email FROM patients p JOIN users u ON p.user_id = u.user_id LIMIT 2");
    if (patRows.length < 2) {
      throw new Error("Requires at least two patients in test database.");
    }
    const pat1 = patRows[0];
    const pat2 = patRows[1];

    const todayStr = new Date().toISOString().split("T")[0];
    const now = new Date();
    const pad = (n) => String(n).padStart(2, "0");
    const activeStart = `${pad(now.getHours())}:${pad(Math.max(0, now.getMinutes() - 5))}:00`;
    const activeEnd = `${pad(Math.min(23, now.getHours() + 1))}:${pad(now.getMinutes())}:00`;

    // 1. Active appointment inside join window (today, confirmed)
    const [insActive] = await db.execute(
      `INSERT INTO appointments (doctor_id, patient_id, appointment_date, start_time, end_time, reason, status)
       VALUES (?, ?, ?, ?, ?, 'Active telehealth consultation test', 'confirmed')`,
      [doc1.doctor_id, pat1.patient_id, todayStr, activeStart, activeEnd]
    );
    const activeApptId = insActive.insertId;

    // 2. Future appointment outside join window (next month, confirmed)
    const [insFuture] = await db.execute(
      `INSERT INTO appointments (doctor_id, patient_id, appointment_date, start_time, end_time, reason, status)
       VALUES (?, ?, '2026-12-25', '10:00:00', '10:30:00', 'Future telehealth test', 'confirmed')`,
      [doc1.doctor_id, pat1.patient_id]
    );
    const futureApptId = insFuture.insertId;

    // 3. Pending appointment (not confirmed)
    const [insPending] = await db.execute(
      `INSERT INTO appointments (doctor_id, patient_id, appointment_date, start_time, end_time, reason, status)
       VALUES (?, ?, ?, ?, ?, 'Pending telehealth test', 'pending')`,
      [doc1.doctor_id, pat1.patient_id, todayStr, activeStart, activeEnd]
    );
    const pendingApptId = insPending.insertId;

    // 4. Cancelled appointment
    const [insCanc] = await db.execute(
      `INSERT INTO appointments (doctor_id, patient_id, appointment_date, start_time, end_time, reason, status)
       VALUES (?, ?, ?, ?, ?, 'Cancelled telehealth test', 'cancelled')`,
      [doc1.doctor_id, pat1.patient_id, todayStr, activeStart, activeEnd]
    );
    const cancApptId = insCanc.insertId;

    const tokenDoc1 = generateToken({ user_id: doc1.user_id, role: "doctor", email: doc1.email });
    const tokenDoc2 = generateToken({ user_id: doc2.user_id, role: "doctor", email: doc2.email });
    const tokenPat1 = generateToken({ user_id: pat1.user_id, role: "patient", email: pat1.email });
    const tokenPat2 = generateToken({ user_id: pat2.user_id, role: "patient", email: pat2.email });

    console.log(`  ✓ Active appointment created: ID ${activeApptId} (inside join window)`);
    console.log(`  ✓ Future appointment created: ID ${futureApptId} (outside join window)`);
    console.log(`  ✓ Pending appointment created: ID ${pendingApptId}`);
    console.log(`  ✓ Cancelled appointment created: ID ${cancApptId}\n`);

    // ------------------------------------------------------------------------
    // TEST 1: Unauthenticated Requests -> HTTP 401
    // ------------------------------------------------------------------------
    console.log("► [Test 1] Unauthenticated token requests denied with HTTP 401...");
    const res1Doc = await httpRequest({
      path: `/api/doctor/appointments/${activeApptId}/consultation/token`,
      method: "POST"
    });
    if (res1Doc.status !== 401) throw new Error(`Expected 401 for unauth doctor, got ${res1Doc.status}`);

    const res1Pat = await httpRequest({
      path: `/api/patient/appointments/${activeApptId}/consultation/token`,
      method: "POST"
    });
    if (res1Pat.status !== 401) throw new Error(`Expected 401 for unauth patient, got ${res1Pat.status}`);
    console.log("  ✓ Confirmed: Unauthenticated requests strictly rejected with HTTP 401.\n");

    // ------------------------------------------------------------------------
    // TEST 2: Status Enforcement -> Pending appointment rejected with 400
    // ------------------------------------------------------------------------
    console.log("► [Test 2] Enforce confirmed appointment status (pending rejected)...");
    const res2 = await httpRequest({
      path: `/api/doctor/appointments/${pendingApptId}/consultation/token`,
      method: "POST",
      headers: { Authorization: `Bearer ${tokenDoc1}` }
    });
    if (res2.status !== 400 || res2.data?.code !== "APPOINTMENT_NOT_CONFIRMED") {
      throw new Error(`Expected 400 APPOINTMENT_NOT_CONFIRMED for pending appointment, got: ${res2.status} ${JSON.stringify(res2.data)}`);
    }
    console.log("  ✓ Confirmed: Pending appointment strictly rejected with APPOINTMENT_NOT_CONFIRMED.\n");

    // ------------------------------------------------------------------------
    // TEST 3: Join Window Enforcement -> Future date rejected with 400
    // ------------------------------------------------------------------------
    console.log("► [Test 3] Enforce consultation join window (future date rejected)...");
    const res3 = await httpRequest({
      path: `/api/doctor/appointments/${futureApptId}/consultation/token`,
      method: "POST",
      headers: { Authorization: `Bearer ${tokenDoc1}` }
    });
    if (res3.status !== 400 || res3.data?.code !== "JOIN_WINDOW_NOT_OPEN") {
      throw new Error(`Expected 400 JOIN_WINDOW_NOT_OPEN for future appointment, got: ${res3.status} ${JSON.stringify(res3.data)}`);
    }
    console.log("  ✓ Confirmed: Future appointment strictly rejected with JOIN_WINDOW_NOT_OPEN.\n");

    // ------------------------------------------------------------------------
    // TEST 4: Doctor 1 Requests Consultation Token for Active Confirmed Appointment
    // ------------------------------------------------------------------------
    console.log("► [Test 4] Doctor 1 requesting token for active confirmed appointment inside join window...");
    const res4 = await httpRequest({
      path: `/api/doctor/appointments/${activeApptId}/consultation/token`,
      method: "POST",
      headers: { Authorization: `Bearer ${tokenDoc1}` }
    });
    if (res4.status !== 200) throw new Error(`Expected 200, got ${res4.status}: ${JSON.stringify(res4.data)}`);
    const body4 = res4.data;
    if (body4.code !== "LIVEKIT_CREDENTIALS_MISSING") {
      throw new Error(`Expected LIVEKIT_CREDENTIALS_MISSING code, got: ${body4.code}`);
    }
    if (!body4.room_name || !body4.room_name.includes(`appt_${activeApptId}`)) {
      throw new Error(`Expected room_name containing appointment ID, got: ${body4.room_name}`);
    }
    if (!Array.isArray(body4.required_env) || !body4.required_env.includes("LIVEKIT_API_KEY")) {
      throw new Error("Missing required_env configuration guidance.");
    }
    console.log(`  ✓ Confirmed: Handled gracefully with room binding '${body4.room_name}' and required env checklist.\n`);

    // ------------------------------------------------------------------------
    // TEST 5: Patient 1 Requests Consultation Token (Matches Doctor Room)
    // ------------------------------------------------------------------------
    console.log("► [Test 5] Patient 1 requesting token for active confirmed appointment...");
    const res5 = await httpRequest({
      path: `/api/patient/appointments/${activeApptId}/consultation/token`,
      method: "POST",
      headers: { Authorization: `Bearer ${tokenPat1}` }
    });
    if (res5.status !== 200) throw new Error(`Expected 200, got ${res5.status}: ${JSON.stringify(res5.data)}`);
    const body5 = res5.data;
    if (body5.code !== "LIVEKIT_CREDENTIALS_MISSING") {
      throw new Error(`Expected LIVEKIT_CREDENTIALS_MISSING code, got: ${body5.code}`);
    }
    if (body5.room_name !== body4.room_name) {
      throw new Error(`Patient room '${body5.room_name}' does not match doctor room '${body4.room_name}'`);
    }
    console.log(`  ✓ Confirmed: Patient room '${body5.room_name}' matches doctor room identically.\n`);

    // ------------------------------------------------------------------------
    // TEST 6: BOLA Prevention -> Doctor 2 attempting to access Doctor 1's appointment
    // ------------------------------------------------------------------------
    console.log("► [Test 6] BOLA Attack: Doctor 2 attempting to access Doctor 1's appointment...");
    const res6 = await httpRequest({
      path: `/api/doctor/appointments/${activeApptId}/consultation/token`,
      method: "POST",
      headers: { Authorization: `Bearer ${tokenDoc2}` }
    });
    if (res6.status !== 404) throw new Error(`Expected 404 for unauthorized doctor, got: ${res6.status}`);
    console.log("  ✓ Confirmed: Unauthorized doctor blocked with HTTP 404.\n");

    // ------------------------------------------------------------------------
    // TEST 7: BOLA Prevention -> Patient 2 attempting to access Patient 1's appointment
    // ------------------------------------------------------------------------
    console.log("► [Test 7] BOLA Attack: Patient 2 attempting to access Patient 1's appointment...");
    const res7 = await httpRequest({
      path: `/api/patient/appointments/${activeApptId}/consultation/token`,
      method: "POST",
      headers: { Authorization: `Bearer ${tokenPat2}` }
    });
    if (res7.status !== 404) throw new Error(`Expected 404 for unauthorized patient, got: ${res7.status}`);
    console.log("  ✓ Confirmed: Unauthorized patient blocked with HTTP 404.\n");

    // ------------------------------------------------------------------------
    // TEST 8: Cancelled Appointment Rejection -> HTTP 400 APPOINTMENT_INACTIVE
    // ------------------------------------------------------------------------
    console.log("► [Test 8] Cancelled appointment consultation rejection...");
    const res8 = await httpRequest({
      path: `/api/doctor/appointments/${cancApptId}/consultation/token`,
      method: "POST",
      headers: { Authorization: `Bearer ${tokenDoc1}` }
    });
    if (res8.status !== 400 || res8.data?.code !== "APPOINTMENT_INACTIVE") {
      throw new Error(`Expected 400 APPOINTMENT_INACTIVE for cancelled appointment, got: ${res8.status}`);
    }
    console.log("  ✓ Confirmed: Inactive/cancelled appointment rejected with HTTP 400 APPOINTMENT_INACTIVE.\n");

    // ------------------------------------------------------------------------
    // TEST 9: Direct Token Service Generation with Mock Credentials
    // ------------------------------------------------------------------------
    console.log("► [Test 9] Verifying LiveKit token generation service directly with configured credentials...");
    process.env.LIVEKIT_API_KEY = "devkey";
    process.env.LIVEKIT_API_SECRET = "secretsecretsecretsecretsecretsecretsecretsecret";
    process.env.LIVEKIT_URL = "wss://careunity-test.livekit.cloud";

    const { generateConsultationToken } = require(require("path").resolve(__dirname, "../../Portal Major P/Bhumi/Doctor portal/backend/src/services/consultationService"));
    const signedResult = await generateConsultationToken({
      appointmentId: activeApptId,
      doctorId: doc1.doctor_id,
      patientId: pat1.patient_id,
      role: "doctor",
      identity: `doctor_${doc1.doctor_id}`,
      displayName: "Dr. Verified"
    });

    if (!signedResult.success || !signedResult.token) {
      throw new Error(`Expected success and signed JWT token, got: ${JSON.stringify(signedResult)}`);
    }
    console.log(`  ✓ Confirmed: Signed LiveKit JWT generated successfully (${signedResult.token.length} chars).`);
    console.log(`  ✓ Room Name: ${signedResult.room_name}`);
    console.log(`  ✓ Mode: ${signedResult.consultation_mode}\n`);

    // Cleanup
    await db.execute("DELETE FROM appointments WHERE appointment_id IN (?, ?, ?, ?)", [activeApptId, futureApptId, pendingApptId, cancApptId]);
    console.log("  ✓ Cleaned up test appointments.");

    console.log("==========================================================================");
    console.log("     ALL 9 CONSULTATION ENDPOINT TESTS PASSED WITH 100% SUCCESS!          ");
    console.log("==========================================================================\n");

  } finally {
    await db.end();
  }
}

if (require.main === module) {
  runVerification().catch((err) => {
    console.error("\nConsultation test failed:", err);
    process.exit(1);
  });
}

module.exports = { runVerification };
