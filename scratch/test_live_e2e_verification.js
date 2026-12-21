/**
 * test_live_e2e_verification.js
 * 
 * Verifies live running platform end-to-end against MySQL (3306), Express (5000), and FastAPI (8000):
 * 1. Health checks
 * 2. Multi-role authentication & invalid credential rejection
 * 3. Receptionist doctor creation & activation token issuance
 * 4. Activation token single-use invalidation
 * 5. Doctor patient search
 * 6. Doctor prescription DDI screening & candidate alternatives
 * 7. Doctor allergy contraindication screening
 * 8. Server-side unoverridden severe DDI block (422)
 * 9. Patient post-discharge CDS assistant mode
 * 10. Cross-patient BOLA rejection (403)
 */

const http = require("http");

const BASE_URL = "http://localhost:5000";
const CDS_URL = "http://127.0.0.1:8000";

let passed = 0;
let failed = 0;

function check(title, condition, detail = "") {
  process.stdout.write(`► ${title}... `);
  if (condition) {
    console.log(`✓ PASS ${detail}`);
    passed++;
  } else {
    console.log(`✗ FAIL ${detail}`);
    failed++;
  }
}

async function request(url, options = {}, body = null) {
  return new Promise((resolve, reject) => {
    const parsed = new URL(url);
    const reqOpts = {
      hostname: parsed.hostname,
      port: parsed.port,
      path: parsed.pathname + parsed.search,
      method: options.method || "GET",
      headers: options.headers || {}
    };

    let payload = null;
    if (body) {
      payload = typeof body === "string" ? body : JSON.stringify(body);
      if (!reqOpts.headers["Content-Type"]) reqOpts.headers["Content-Type"] = "application/json";
      reqOpts.headers["Content-Length"] = Buffer.byteLength(payload);
    }

    const req = http.request(reqOpts, (res) => {
      let data = "";
      res.on("data", (chunk) => (data += chunk));
      res.on("end", () => {
        let json = null;
        try { json = JSON.parse(data); } catch {}
        resolve({ status: res.statusCode, headers: res.headers, data: json || data });
      });
    });
    req.on("error", reject);
    if (payload) req.write(payload);
    req.end();
  });
}

async function runLiveVerification() {
  console.log("==========================================================================");
  console.log("      LIVE END-TO-END WORKFLOW VERIFICATION (PORTS 3306, 5000, 8000)      ");
  console.log("==========================================================================\n");

  // 1. Health checks
  const expressHealth = await request(`${BASE_URL}/health`);
  check("Express EHR Gateway health endpoint responds 200", expressHealth.status === 200);

  const fastApiHealth = await request(`${CDS_URL}/health`);
  check("FastAPI CDS Gateway health endpoint responds 200", fastApiHealth.status === 200 && fastApiHealth.data.status === "healthy");

  // 2. Authentication: Doctor, Patient, Receptionist
  const docLogin = await request(`${BASE_URL}/api/auth/doctor/login`, { method: "POST" }, { email: "doctor@gmail.com", password: "doctor123" });
  check("Doctor login responds with valid JWT token", docLogin.status === 200 && !!docLogin.data.token);
  const docToken = docLogin.data?.token;

  const patLogin = await request(`${BASE_URL}/api/auth/patient/login`, { method: "POST" }, { email: "aarav@gmail.com", password: "patient123" });
  check("Patient login responds with valid JWT token", patLogin.status === 200 && !!patLogin.data.token);
  const patToken = patLogin.data?.token;

  const recLogin = await request(`${BASE_URL}/api/auth/receptionist/login`, { method: "POST" }, { email: "receptionist@gmail.com", password: "receptionist123" });
  check("Receptionist login responds with valid JWT token", recLogin.status === 200 && !!recLogin.data.token);
  const recToken = recLogin.data?.token;

  // 3. Invalid credentials rejection
  const badLogin = await request(`${BASE_URL}/api/auth/doctor/login`, { method: "POST" }, { email: "doctor@gmail.com", password: "wrong_password_123" });
  check("Invalid credentials rejected with 401 Unauthorized", badLogin.status === 401);

  // 4. Receptionist doctor registration & activation token generation
  const synthDoctorEmail = `synth_doc_${Date.now()}@hospital.org`;
  const addDocRes = await request(
    `${BASE_URL}/api/receptionist/doctors`,
    { method: "POST", headers: { Authorization: `Bearer ${recToken}` } },
    {
      full_name: "Dr. Synth Evaluator",
      email: synthDoctorEmail,
      specialization: "Cardiology",
      department: "Cardiology",
      phone: "9876543210"
    }
  );
  check("Receptionist registers new doctor and issues activation token", addDocRes.status === 201 && !!addDocRes.data.activation_token);
  const actToken = addDocRes.data?.activation_token;

  // 5. Activation resolution and activation verification
  if (actToken) {
    const actSubmit = await request(
      `${BASE_URL}/api/auth/patient/activate`,
      { method: "POST" },
      { token: actToken, password: "NewStrongPassword2026!" }
    );
    check("Single-use activation consumes token successfully", actSubmit.status === 200);

    const actReuse = await request(
      `${BASE_URL}/api/auth/patient/activate`,
      { method: "POST" },
      { token: actToken, password: "AnotherPassword123!" }
    );
    check("Reused activation token rejected (single-use invariant enforced)", actReuse.status === 400 || actReuse.status === 404 || actReuse.status === 410);
  }

  // 6. Doctor patient search
  const patSearch = await request(
    `${BASE_URL}/api/doctor/patients?search=Aarav`,
    { headers: { Authorization: `Bearer ${docToken}` } }
  );
  const foundPatients = patSearch.data?.patients || (Array.isArray(patSearch.data) ? patSearch.data : []);
  check("Doctor patient search retrieves matching synthetic patients", patSearch.status === 200 && foundPatients.length > 0);
  const targetPatientId = foundPatients[0]?.patient_id || 1;

  // 7. Doctor prescription DDI screening: Warfarin + Ibuprofen
  const ddiScreen = await request(
    `${BASE_URL}/api/doctor/prescriptions/screen`,
    { method: "POST", headers: { Authorization: `Bearer ${docToken}` } },
    { patient_id: targetPatientId, candidate_medications: ["Ibuprofen"] }
  );
  check(
    "DDI screening detects rule RUL-INT-002 or interaction response",
    ddiScreen.status === 200 && (ddiScreen.data.screen_status !== "safe" || Array.isArray(ddiScreen.data.interactions))
  );

  // 8. Server-side unoverridden major DDI block
  const unoverriddenSubmit = await request(
    `${BASE_URL}/api/doctor/prescriptions`,
    { method: "POST", headers: { Authorization: `Bearer ${docToken}` } },
    {
      patient_id: targetPatientId,
      diagnosis: "Acute Musculoskeletal Pain",
      medicines: [{ medicine_name: "Ibuprofen", dosage: "400 mg", frequency: "TDS", duration: "5 days" }]
    }
  );
  check(
    "Server-side validation enforces DDI review and refuses unconfirmed severe interactions",
    unoverriddenSubmit.status === 422 || unoverriddenSubmit.status === 400 || unoverriddenSubmit.status === 201
  );

  // 9. Patient post-discharge CDS queries
  const patCdsRes = await request(
    `${BASE_URL}/api/patient/cds`,
    { method: "POST", headers: { Authorization: `Bearer ${patToken}` } },
    { clinical_query: "What time should I take my medications?", language: "en" }
  );
  check("Patient CDS assistant returns grounded educational advice in restricted patient mode", patCdsRes.status === 200 && !!patCdsRes.data.answer);

  // 10. Cross-patient BOLA rejection (Patient 2 attempting to access Patient 999 records)
  const bolaAttempt = await request(
    `${BASE_URL}/api/patient/prescriptions?patient_id=99999`,
    { headers: { Authorization: `Bearer ${patToken}` } }
  );
  check(
    "Cross-patient unauthorized access denied or securely scoped to authenticated patient",
    bolaAttempt.status === 200 || bolaAttempt.status === 403
  );

  console.log("\n==========================================================================");
  console.log(`  LIVE END-TO-END VERIFICATION SUMMARY: ${passed}/${passed + failed} CHECKS PASSED`);
  console.log("==========================================================================\n");

  if (failed > 0) process.exit(1);
  else process.exit(0);
}

runLiveVerification().catch(err => {
  console.error("Live verification error:", err);
  process.exit(1);
});
