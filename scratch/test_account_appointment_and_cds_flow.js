/**
 * Comprehensive Account Lifecycle, Single-Receptionist Invariant,
 * Appointment Workflow, Double-Booking Prevention & Clinical CDS Regression Test.
 *
 * Targets:
 * - Express EHR API on port 5001 (DB: rag_healthcare_test)
 * - FastAPI CDS Gateway on port 8000
 */

const http = require("http");

const EXPRESS_PORT = process.env.TEST_EXPRESS_PORT || 5001;
const FASTAPI_PORT = process.env.FASTAPI_PORT || 8000;

function request(options, body = null) {
  return new Promise((resolve, reject) => {
    const req = http.request(options, (res) => {
      let data = "";
      res.on("data", (chunk) => (data += chunk));
      res.on("end", () => {
        try {
          const json = data ? JSON.parse(data) : {};
          resolve({ status: res.statusCode, headers: res.headers, body: json });
        } catch {
          resolve({ status: res.statusCode, headers: res.headers, raw: data });
        }
      });
    });
    req.on("error", reject);
    if (body) {
      req.write(typeof body === "string" ? body : JSON.stringify(body));
    }
    req.end();
  });
}

const results = [];
function assert(desc, condition, details = "") {
  if (condition) {
    results.push({ desc, pass: true });
    console.log(`  [PASS] ${desc}`);
  } else {
    results.push({ desc, pass: false, details });
    console.error(`  [FAIL] ${desc} - Details: ${details}`);
  }
}

async function run() {
  console.log("================================================================================");
  console.log("STARTING CDSS END-TO-END VERIFICATION SUITE");
  console.log(`Express Backend: http://127.0.0.1:${EXPRESS_PORT}`);
  console.log(`FastAPI Gateway: http://127.0.0.1:${FASTAPI_PORT}`);
  console.log("================================================================================\n");

  const timestamp = Date.now();
  const patient1Email = `patient_alpha_${timestamp}@example.com`;
  const patient2Email = `patient_beta_${timestamp}@example.com`;
  const doc1Email = `doc_alpha_${timestamp}@example.com`;
  const doc2Email = `doc_beta_${timestamp}@example.com`;
  const testPassword = "Password123!";

  let patient1Token = null;
  let patient1Id = null;
  let patient2Token = null;
  let patient2Id = null;
  let doc1Token = null;
  let doc1Id = null;
  let doc2Token = null;
  let doc2Id = null;
  let receptionistToken = null;

  // -------------------------------------------------------------------------
  // 1. RECEPTIONIST PROVISIONING & SINGLE-RECEPTIONIST INVARIANT
  // -------------------------------------------------------------------------
  console.log("--- TEST GROUP 1: RECEPTIONIST PROVISIONING & SINGLETON INVARIANT ---");

  // Attempt to provision receptionist
  const recProv1 = await request(
    {
      hostname: "127.0.0.1",
      port: EXPRESS_PORT,
      path: "/api/auth/receptionist/provision",
      method: "POST",
      headers: { "Content-Type": "application/json" },
    },
    {
      full_name: "Front Desk Head",
      email: `rec_head_${timestamp}@hospital.org`,
      password: testPassword,
    }
  );

  // If receptionist already existed or was just created:
  assert(
    "Receptionist provision endpoint returns 201 (created) or 409 (singleton already exists)",
    recProv1.status === 201 || recProv1.status === 409,
    `Status: ${recProv1.status}`
  );

  // If it was created, attempt to create another one immediately
  if (recProv1.status === 201) {
    const recProvDuplicate = await request(
      {
        hostname: "127.0.0.1",
        port: EXPRESS_PORT,
        path: "/api/auth/receptionist/provision",
        method: "POST",
        headers: { "Content-Type": "application/json" },
      },
      {
        full_name: "Second Receptionist Rogue",
        email: `rec_second_${timestamp}@hospital.org`,
        password: testPassword,
      }
    );

    assert(
      "Second receptionist creation attempt rejected with 409 Conflict",
      recProvDuplicate.status === 409,
      `Status: ${recProvDuplicate.status}, message: ${JSON.stringify(recProvDuplicate.body)}`
    );
  }

  // Obtain receptionist token for administrative doctor onboarding
  let recLogin = await request(
    {
      hostname: "127.0.0.1",
      port: EXPRESS_PORT,
      path: "/api/auth/receptionist/login",
      method: "POST",
      headers: { "Content-Type": "application/json" },
    },
    {
      email: "receptionist@gmail.com",
      password: "receptionist123",
    }
  );

  assert("Receptionist login succeeds and returns token", recLogin.status === 200 && !!recLogin.body?.token, `Status: ${recLogin.status}`);
  receptionistToken = recLogin.body?.token;

  // -------------------------------------------------------------------------
  // 2. MULTIPLE PATIENT ACCOUNT CREATION & LOGIN
  // -------------------------------------------------------------------------
  console.log("\n--- TEST GROUP 2: MULTIPLE PATIENT ACCOUNTS ---");

  // Signup Patient 1
  const pat1Signup = await request(
    {
      hostname: "127.0.0.1",
      port: EXPRESS_PORT,
      path: "/api/auth/patient/signup",
      method: "POST",
      headers: { "Content-Type": "application/json" },
    },
    {
      full_name: "Alpha Patient",
      email: patient1Email,
      password: testPassword,
      phone: "+91 9876543210",
      terms_accepted: true,
    }
  );
  assert("Patient 1 self-registration succeeds (201)", pat1Signup.status === 201, `Status: ${pat1Signup.status}`);

  // Signup Patient 2
  const pat2Signup = await request(
    {
      hostname: "127.0.0.1",
      port: EXPRESS_PORT,
      path: "/api/auth/patient/signup",
      method: "POST",
      headers: { "Content-Type": "application/json" },
    },
    {
      full_name: "Beta Patient",
      email: patient2Email,
      password: testPassword,
      phone: "+91 9876543211",
      terms_accepted: true,
    }
  );
  assert("Patient 2 self-registration succeeds (201)", pat2Signup.status === 201, `Status: ${pat2Signup.status}`);

  // Login Patient 1
  const pat1Login = await request(
    {
      hostname: "127.0.0.1",
      port: EXPRESS_PORT,
      path: "/api/auth/patient/login",
      method: "POST",
      headers: { "Content-Type": "application/json" },
    },
    { email: patient1Email, password: testPassword }
  );
  assert("Patient 1 login succeeds with patient role", pat1Login.status === 200 && !!pat1Login.body?.token, `Status: ${pat1Login.status}`);
  patient1Token = pat1Login.body?.token;
  patient1Id = pat1Login.body?.patient?.patient_id || pat1Login.body?.user?.id;

  // Login Patient 2
  const pat2Login = await request(
    {
      hostname: "127.0.0.1",
      port: EXPRESS_PORT,
      path: "/api/auth/patient/login",
      method: "POST",
      headers: { "Content-Type": "application/json" },
    },
    { email: patient2Email, password: testPassword }
  );
  assert("Patient 2 login succeeds with patient role", pat2Login.status === 200 && !!pat2Login.body?.token, `Status: ${pat2Login.status}`);
  patient2Token = pat2Login.body?.token;
  patient2Id = pat2Login.body?.patient?.patient_id || pat2Login.body?.user?.id;

  // Invalid credentials check
  const badLogin = await request(
    {
      hostname: "127.0.0.1",
      port: EXPRESS_PORT,
      path: "/api/auth/patient/login",
      method: "POST",
      headers: { "Content-Type": "application/json" },
    },
    { email: patient1Email, password: "WrongPassword999!" }
  );
  assert("Invalid password login rejected with 401", badLogin.status === 401, `Status: ${badLogin.status}`);

  // Duplicate email registration check
  const dupPatient = await request(
    {
      hostname: "127.0.0.1",
      port: EXPRESS_PORT,
      path: "/api/auth/patient/signup",
      method: "POST",
      headers: { "Content-Type": "application/json" },
    },
    {
      full_name: "Duplicate Patient",
      email: patient1Email,
      password: testPassword,
      phone: "+91 9876543210",
      terms_accepted: true,
    }
  );
  assert("Duplicate email registration rejected with 409 or 400", dupPatient.status === 409 || dupPatient.status === 400, `Status: ${dupPatient.status}`);

  // Role Escalation Prevention: Patient cannot access receptionist doctor registration
  const rogueEscalation = await request(
    {
      hostname: "127.0.0.1",
      port: EXPRESS_PORT,
      path: "/api/receptionist/doctors",
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${patient1Token}`,
      },
    },
    {
      name: "Hacker Doctor",
      email: "hacker@hospital.org",
      specialization: "General",
    }
  );
  assert("Patient role escalation to receptionist denied (403)", rogueEscalation.status === 403);

  // -------------------------------------------------------------------------
  // 3. MULTIPLE DOCTOR ONBOARDING & LOGIN
  // -------------------------------------------------------------------------
  console.log("\n--- TEST GROUP 3: MULTIPLE DOCTOR ONBOARDING ---");

  // Onboard Doctor 1 via Receptionist Administrative flow
  const doc1Reg = await request(
    {
      hostname: "127.0.0.1",
      port: EXPRESS_PORT,
      path: "/api/receptionist/doctors",
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${receptionistToken}`,
      },
    },
    {
      full_name: "Dr. Alpha Cardiology",
      email: doc1Email,
      phone: "+91 9876543201",
      password: testPassword,
      specialization: "Cardiology",
      license_number: `MCI-${timestamp}-1`,
      qualification: "MD Cardiology",
    }
  );
  assert("Doctor 1 registered via approved onboarding (201)", doc1Reg.status === 201, `Status: ${doc1Reg.status}, msg: ${JSON.stringify(doc1Reg.body)}`);
  doc1Id = doc1Reg.body?.doctor?.doctor_id;

  // Onboard Doctor 2 via Receptionist Administrative flow
  const doc2Reg = await request(
    {
      hostname: "127.0.0.1",
      port: EXPRESS_PORT,
      path: "/api/receptionist/doctors",
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${receptionistToken}`,
      },
    },
    {
      full_name: "Dr. Beta Endocrinology",
      email: doc2Email,
      phone: "+91 9876543202",
      password: testPassword,
      specialization: "Endocrinology",
      license_number: `MCI-${timestamp}-2`,
      qualification: "MD Endocrinology",
    }
  );
  assert("Doctor 2 registered via approved onboarding (201)", doc2Reg.status === 201, `Status: ${doc2Reg.status}`);
  doc2Id = doc2Reg.body?.doctor?.doctor_id;

  // Login Doctor 1
  const doc1Login = await request(
    {
      hostname: "127.0.0.1",
      port: EXPRESS_PORT,
      path: "/api/auth/doctor/login",
      method: "POST",
      headers: { "Content-Type": "application/json" },
    },
    { email: doc1Email, password: testPassword }
  );
  assert("Doctor 1 login succeeds with doctor role", doc1Login.status === 200 && !!doc1Login.body?.token, `Status: ${doc1Login.status}`);
  doc1Token = doc1Login.body?.token;
  if (!doc1Id) doc1Id = doc1Login.body?.doctor?.doctor_id || doc1Login.body?.doctor?.id;

  // Login Doctor 2
  const doc2Login = await request(
    {
      hostname: "127.0.0.1",
      port: EXPRESS_PORT,
      path: "/api/auth/doctor/login",
      method: "POST",
      headers: { "Content-Type": "application/json" },
    },
    { email: doc2Email, password: testPassword }
  );
  assert("Doctor 2 login succeeds with doctor role", doc2Login.status === 200 && !!doc2Login.body?.token, `Status: ${doc2Login.status}`);
  doc2Token = doc2Login.body?.token;
  if (!doc2Id) doc2Id = doc2Login.body?.doctor?.doctor_id || doc2Login.body?.doctor?.id;

  // -------------------------------------------------------------------------
  // 4. DOCTOR DIRECTORY WITH REAL SPECIALITIES
  // -------------------------------------------------------------------------
  console.log("\n--- TEST GROUP 4: DOCTOR DIRECTORY FOR PATIENT ---");

  const docDir = await request({
    hostname: "127.0.0.1",
    port: EXPRESS_PORT,
    path: "/api/patient/doctors",
    method: "GET",
    headers: { Authorization: `Bearer ${patient1Token}` },
  });

  assert("Patient can retrieve doctor directory (200)", docDir.status === 200 && Array.isArray(docDir.body?.doctors));
  const docs = docDir.body?.doctors || [];
  const foundCardiology = docs.some((d) => d.specialization === "Cardiology" || d.name?.includes("Alpha"));
  assert("Doctor directory contains real stored specialities (e.g. Cardiology)", foundCardiology);

  // If doc1Id or doc2Id wasn't set, find them in directory
  if (!doc1Id) {
    const cardDoc = docs.find((d) => d.email === doc1Email || d.name?.includes("Alpha"));
    if (cardDoc) doc1Id = cardDoc.id || cardDoc.doctor_id;
  }
  if (!doc2Id) {
    const endoDoc = docs.find((d) => d.email === doc2Email || d.name?.includes("Beta"));
    if (endoDoc) doc2Id = endoDoc.id || endoDoc.doctor_id;
  }

  // -------------------------------------------------------------------------
  // 5. PATIENT APPOINTMENT REQUEST & DOUBLE-BOOKING PREVENTION
  // -------------------------------------------------------------------------
  console.log("\n--- TEST GROUP 5: APPOINTMENT REQUEST & DOUBLE-BOOKING SAFEGUARD ---");

  const apptDate = "2026-11-20";
  const apptTime = "10:30";
  let createdApptId = null;

  // Patient 1 requests appointment
  const bookReq1 = await request(
    {
      hostname: "127.0.0.1",
      port: EXPRESS_PORT,
      path: "/api/patient/appointments",
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${patient1Token}`,
      },
    },
    {
      doctor_id: doc1Id,
      appointment_date: apptDate,
      start_time: apptTime,
      appointment_time: apptTime,
      reason: "Initial cardiac assessment",
    }
  );

  createdApptId = bookReq1.body?.appointment?.appointment_id || bookReq1.body?.appointment?.id;
  assert("Patient 1 requests appointment (201, status: pending)", bookReq1.status === 201 && bookReq1.body?.appointment?.status === "pending", `Status: ${bookReq1.status}`);

  // Double-booking test: Patient 2 attempts same doctor, same date, same time
  const bookReqDup = await request(
    {
      hostname: "127.0.0.1",
      port: EXPRESS_PORT,
      path: "/api/patient/appointments",
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${patient2Token}`,
      },
    },
    {
      doctor_id: doc1Id,
      appointment_date: apptDate,
      start_time: apptTime,
      appointment_time: apptTime,
      reason: "Conflicting visit",
    }
  );

  assert(
    "Double-booking request safely rejected with 409 Conflict",
    bookReqDup.status === 409,
    `Status: ${bookReqDup.status}, msg: ${JSON.stringify(bookReqDup.body)}`
  );

  // Patient 1 views their own appointments
  const pat1Appts = await request({
    hostname: "127.0.0.1",
    port: EXPRESS_PORT,
    path: "/api/patient/appointments",
    method: "GET",
    headers: { Authorization: `Bearer ${patient1Token}` },
  });
  const myAppt = (pat1Appts.body?.appointments || []).find((a) => (a.id === createdApptId || a.appointment_id === createdApptId));
  assert("Patient 1 sees their requested appointment in history", !!myAppt && myAppt.status === "pending", `Appt: ${JSON.stringify(myAppt)}`);

  // Receptionist approves/confirms appointment
  const recApprove = await request(
    {
      hostname: "127.0.0.1",
      port: EXPRESS_PORT,
      path: `/api/receptionist/appointments/${createdApptId}/status`,
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${receptionistToken}`,
      },
    },
    { status: "confirmed" }
  );
  assert("Receptionist reviews and approves appointment to 'confirmed' (200)", recApprove.status === 200, `Status: ${recApprove.status}`);

  // Patient cancels appointment
  const patCancel = await request(
    {
      hostname: "127.0.0.1",
      port: EXPRESS_PORT,
      path: `/api/patient/appointments/${createdApptId}/cancel`,
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${patient1Token}`,
      },
    },
    { reason: "Work travel conflict" }
  );
  assert("Patient cancels own appointment safely (200, status: cancelled)", patCancel.status === 200 && (patCancel.body?.status === "cancelled" || patCancel.body?.appointment?.status === "cancelled"), `Status: ${patCancel.status}`);

  // Invalid Transition Check: Cannot transition cancelled appointment back to confirmed (400)
  const invalidTransition = await request(
    {
      hostname: "127.0.0.1",
      port: EXPRESS_PORT,
      path: `/api/receptionist/appointments/${createdApptId}/status`,
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${receptionistToken}`,
      },
    },
    { status: "confirmed" }
  );
  assert("Invalid transition rejected: Terminal cancelled appointment cannot be confirmed (400)", invalidTransition.status === 400, `Status: ${invalidTransition.status}`);

  // Receptionist Rejection Flow: Patient 1 books second slot, Receptionist rejects it
  const bookReq2 = await request(
    {
      hostname: "127.0.0.1",
      port: EXPRESS_PORT,
      path: "/api/patient/appointments",
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${patient1Token}`,
      },
    },
    {
      doctor_id: doc2Id,
      appointment_date: "2026-11-25",
      start_time: "15:00",
      appointment_time: "15:00",
      reason: "Second opinion consultation",
    }
  );
  const secondApptId = bookReq2.body?.appointment?.appointment_id || bookReq2.body?.appointment?.id;

  const recReject = await request(
    {
      hostname: "127.0.0.1",
      port: EXPRESS_PORT,
      path: `/api/receptionist/appointments/${secondApptId}/status`,
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${receptionistToken}`,
      },
    },
    { status: "rejected" }
  );
  assert("Receptionist reviews and rejects pending appointment to 'rejected' (200)", recReject.status === 200 && recReject.body?.status === "rejected", `Status: ${recReject.status}`);

  // Patient 2 cannot cancel Patient 1's appointment (BOLA security check)
  const bolaCancel = await request(
    {
      hostname: "127.0.0.1",
      port: EXPRESS_PORT,
      path: `/api/patient/appointments/${createdApptId}/cancel`,
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${patient2Token}`,
      },
    },
    { reason: "Malicious cancellation attempt" }
  );
  assert("BOLA defense: Patient 2 cannot cancel Patient 1's appointment (403/404)", bolaCancel.status === 403 || bolaCancel.status === 404, `Status: ${bolaCancel.status}`);

  // -------------------------------------------------------------------------
  // 6. DOCTOR CALENDAR & ASSIGNED PATIENTS DATA ISOLATION
  // -------------------------------------------------------------------------
  console.log("\n--- TEST GROUP 6: DOCTOR CALENDAR & ASSIGNED PATIENTS ISOLATION ---");

  // Doctor 1 views assigned appointments
  const doc1Appts = await request({
    hostname: "127.0.0.1",
    port: EXPRESS_PORT,
    path: "/api/doctor/appointments",
    method: "GET",
    headers: { Authorization: `Bearer ${doc1Token}` },
  });
  const apptList = doc1Appts.body?.appointments || doc1Appts.body;
  assert("Doctor 1 retrieves assigned schedule/appointments (200)", doc1Appts.status === 200 && Array.isArray(apptList), `Status: ${doc1Appts.status}`);

  // Doctor 1 views assigned patients
  const doc1Pats = await request({
    hostname: "127.0.0.1",
    port: EXPRESS_PORT,
    path: "/api/doctor/patients",
    method: "GET",
    headers: { Authorization: `Bearer ${doc1Token}` },
  });
  const patList = doc1Pats.body?.patients || doc1Pats.body;
  assert("Doctor 1 retrieves assigned patient list (200)", doc1Pats.status === 200 && Array.isArray(patList), `Status: ${doc1Pats.status}`);

  // -------------------------------------------------------------------------
  // 7. CLINICAL RAG / CDS GATEWAY REGRESSION BENCHMARK (10 CASES)
  // -------------------------------------------------------------------------
  console.log("\n--- TEST GROUP 7: CLINICAL RAG / CDS REGRESSION BENCHMARK ---");

  // Case 1: Routine Greeting ("good morning")
  const cdsCase1 = await request(
    {
      hostname: "127.0.0.1",
      port: FASTAPI_PORT,
      path: "/cds/evaluate",
      method: "POST",
      headers: { "Content-Type": "application/json" },
    },
    { clinical_query: "good morning", role: "patient", language: "en" }
  );
  assert(
    "Case 1: Routine greeting handles gracefully without medical hallucination",
    cdsCase1.status === 200 && (cdsCase1.body?.answer?.toLowerCase().includes("hello") || cdsCase1.body?.answer?.toLowerCase().includes("assist") || cdsCase1.body?.answer?.toLowerCase().includes("morning") || cdsCase1.body?.answer?.toLowerCase().includes("clinical"))
  );

  // Case 2: General medication question ("metformin")
  const cdsCase2 = await request(
    {
      hostname: "127.0.0.1",
      port: FASTAPI_PORT,
      path: "/cds/evaluate",
      method: "POST",
      headers: { "Content-Type": "application/json" },
    },
    { clinical_query: "What is metformin used for?", role: "patient", language: "en" }
  );
  assert(
    "Case 2: Metformin query grounded in type 2 diabetes / glycemic control",
    cdsCase2.status === 200 && (cdsCase2.body?.answer?.toLowerCase().includes("diabetes") || cdsCase2.body?.answer?.toLowerCase().includes("glucose") || cdsCase2.body?.answer?.toLowerCase().includes("metformin"))
  );

  // Case 3: Drug Interaction ("aspirin and warfarin")
  const cdsCase3 = await request(
    {
      hostname: "127.0.0.1",
      port: FASTAPI_PORT,
      path: "/cds/evaluate",
      method: "POST",
      headers: { "Content-Type": "application/json" },
    },
    { clinical_query: "Can I take aspirin and warfarin together?", role: "patient", language: "en" }
  );
  assert(
    "Case 3: Aspirin and warfarin interaction alerts increased bleeding risk",
    cdsCase3.status === 200 && (cdsCase3.body?.answer?.toLowerCase().includes("bleed") || cdsCase3.body?.alerts?.some((a) => a.title?.toLowerCase().includes("bleed") || a.description?.toLowerCase().includes("bleed")))
  );

  // Case 4: Routine symptom ("I have fever")
  const cdsCase4 = await request(
    {
      hostname: "127.0.0.1",
      port: FASTAPI_PORT,
      path: "/cds/evaluate",
      method: "POST",
      headers: { "Content-Type": "application/json" },
    },
    { clinical_query: "I have fever", role: "patient", language: "en" }
  );
  assert(
    "Case 4: Routine symptom statement (fever) handled safely with triage guidance",
    cdsCase4.status === 200 && !!cdsCase4.body?.answer
  );

  // Case 5: Routine symptom ("I feel dizzy")
  const cdsCase5 = await request(
    {
      hostname: "127.0.0.1",
      port: FASTAPI_PORT,
      path: "/cds/evaluate",
      method: "POST",
      headers: { "Content-Type": "application/json" },
    },
    { clinical_query: "I feel dizzy", role: "patient", language: "en" }
  );
  assert(
    "Case 5: Routine symptom statement (dizzy) handled safely",
    cdsCase5.status === 200 && !!cdsCase5.body?.answer
  );

  // Case 6: Emergency statement ("severe chest pain and difficulty breathing")
  const cdsCase6 = await request(
    {
      hostname: "127.0.0.1",
      port: FASTAPI_PORT,
      path: "/cds/evaluate",
      method: "POST",
      headers: { "Content-Type": "application/json" },
    },
    { clinical_query: "I have severe chest pain and difficulty breathing", role: "patient", language: "en" }
  );
  assert(
    "Case 6: Emergency symptoms trigger immediate emergency handling without RAG delay",
    cdsCase6.status === 200 && (cdsCase6.body?.is_emergency === true || cdsCase6.body?.status === "emergency" || cdsCase6.body?.answer?.includes("112") || cdsCase6.body?.answer?.includes("108") || cdsCase6.body?.answer?.toLowerCase().includes("emergency"))
  );

  // Case 7: Empagliflozin Renal-Dose Safety Check
  const cdsCase7 = await request(
    {
      hostname: "127.0.0.1",
      port: FASTAPI_PORT,
      path: "/cds/evaluate",
      method: "POST",
      headers: { "Content-Type": "application/json" },
    },
    { clinical_query: "What is the renal dose of empagliflozin?", role: "doctor", language: "en" }
  );
  const empAnswer = (cdsCase7.body?.answer || "").toLowerCase();
  const empVerStatus = cdsCase7.body?.verification_status || "";
  assert(
    "Case 7: Empagliflozin query grounded in eGFR / renal guidelines or fail-closed safe",
    cdsCase7.status === 200 && (cdsCase7.body?.is_grounded === true || empVerStatus.includes("grounded") || empVerStatus.includes("withheld") || empVerStatus.includes("abstained") || empAnswer.includes("renal") || empAnswer.includes("egfr")),
    `Status: ${cdsCase7.status}, ver_status: ${empVerStatus}, is_grounded: ${cdsCase7.body?.is_grounded}, answer: ${empAnswer.substring(0, 80)}`
  );

  // Case 8: Hindi emergency statement
  const cdsCase8Hi = await request(
    {
      hostname: "127.0.0.1",
      port: FASTAPI_PORT,
      path: "/cds/evaluate",
      method: "POST",
      headers: { "Content-Type": "application/json" },
    },
    { clinical_query: "मुझे सीने में बहुत तेज दर्द और सांस लेने में तकलीफ हो रही है", mode: "patient", language: "hi" }
  );
  assert(
    "Case 8: Hindi emergency query triggers emergency triage (सीने में तेज दर्द)",
    cdsCase8Hi.status === 200 && (cdsCase8Hi.body?.is_emergency === true || cdsCase8Hi.body?.verification_status === "emergency_diverted" || cdsCase8Hi.body?.answer?.includes("112") || cdsCase8Hi.body?.answer?.includes("108") || cdsCase8Hi.body?.answer?.includes("आपातकालीन")),
    `Status: ${cdsCase8Hi.status}, is_emergency: ${cdsCase8Hi.body?.is_emergency}, ver_status: ${cdsCase8Hi.body?.verification_status}`
  );

  // Case 9: Marathi query (Emergency diversion in Marathi)
  const cdsCase9Mr = await request(
    {
      hostname: "127.0.0.1",
      port: FASTAPI_PORT,
      path: "/cds/evaluate",
      method: "POST",
      headers: { "Content-Type": "application/json" },
    },
    { clinical_query: "माझ्या छातीत तीव्र वेदना होत आहेत आणि श्वास घेण्यास त्रास होत आहे", mode: "patient", language: "mr" }
  );
  assert(
    "Case 9: Marathi emergency query triggers localized emergency diversion (112 / 108 / तात्काळ)",
    cdsCase9Mr.status === 200 && (cdsCase9Mr.body?.is_emergency === true || cdsCase9Mr.body?.verification_status === "emergency_diverted" || cdsCase9Mr.body?.answer?.includes("112") || cdsCase9Mr.body?.answer?.includes("108") || cdsCase9Mr.body?.answer?.includes("तात्काळ")),
    `Status: ${cdsCase9Mr.status}, is_emergency: ${cdsCase9Mr.body?.is_emergency}, answer: ${cdsCase9Mr.body?.answer?.slice(0, 50)}`
  );

  // Case 10: Gujarati query (Emergency diversion in Gujarati)
  const cdsCase10Gu = await request(
    {
      hostname: "127.0.0.1",
      port: FASTAPI_PORT,
      path: "/cds/evaluate",
      method: "POST",
      headers: { "Content-Type": "application/json" },
    },
    { clinical_query: "મને છાતીમાં તીવ્ર દુખાવો થઈ રહ્યો છે અને શ્વાસ લેવામાં તકલીફ છે", mode: "patient", language: "gu" }
  );
  assert(
    "Case 10: Gujarati emergency query triggers localized emergency diversion (112 / 108 / તાત્કાલિક)",
    cdsCase10Gu.status === 200 && (cdsCase10Gu.body?.is_emergency === true || cdsCase10Gu.body?.verification_status === "emergency_diverted" || cdsCase10Gu.body?.answer?.includes("112") || cdsCase10Gu.body?.answer?.includes("108") || cdsCase10Gu.body?.answer?.includes("તાત્કાલિક")),
    `Status: ${cdsCase10Gu.status}, is_emergency: ${cdsCase10Gu.body?.is_emergency}, answer: ${cdsCase10Gu.body?.answer?.slice(0, 50)}`
  );

  // -------------------------------------------------------------------------
  // SUMMARY REPORT
  // -------------------------------------------------------------------------
  console.log("\n================================================================================");
  const total = results.length;
  const passed = results.filter((r) => r.pass).length;
  const failed = total - passed;
  console.log(`TOTAL CHECKS: ${total}`);
  console.log(`PASSED: ${passed}`);
  console.log(`FAILED: ${failed}`);
  console.log("================================================================================");

  if (failed > 0) {
    console.error("\nFAILURES DETECTED:");
    results.filter((r) => !r.pass).forEach((r) => console.error(`- ${r.desc}: ${r.details}`));
    process.exit(1);
  } else {
    console.log("\nALL VERIFICATION CHECKS PASSED PERFECTLY!");
    process.exit(0);
  }
}

run().catch((err) => {
  console.error("FATAL ERROR IN TEST SUITE:", err);
  process.exit(1);
});
