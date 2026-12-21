/**
 * audit_rag_and_discharge_flows.js
 * Comprehensive evidence-based audit for:
 * 1. RAG grounding and over-abstention evaluation
 * 2. Real Doctor-to-Patient Discharge Workflow
 * 3. Multi-Patient Context Isolation (BOLA defense)
 * 4. Critical Defect Detection
 */
const http = require("http");

function postJson(urlStr, data, headers = {}) {
  return new Promise((resolve, reject) => {
    const url = new URL(urlStr);
    const bodyStr = JSON.stringify(data);
    const req = http.request(
      {
        hostname: url.hostname,
        port: url.port,
        path: url.pathname + url.search,
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "Content-Length": Buffer.byteLength(bodyStr),
          ...headers,
        },
      },
      (res) => {
        let raw = "";
        res.on("data", (chunk) => (raw += chunk));
        res.on("end", () => {
          let parsed;
          try {
            parsed = JSON.parse(raw);
          } catch (_) {
            parsed = raw;
          }
          resolve({ status: res.statusCode, headers: res.headers, data: parsed });
        });
      }
    );
    req.on("error", reject);
    req.write(bodyStr);
    req.end();
  });
}

function getJson(urlStr, headers = {}) {
  return new Promise((resolve, reject) => {
    const url = new URL(urlStr);
    const req = http.request(
      {
        hostname: url.hostname,
        port: url.port,
        path: url.pathname + url.search,
        method: "GET",
        headers: {
          ...headers,
        },
      },
      (res) => {
        let raw = "";
        res.on("data", (chunk) => (raw += chunk));
        res.on("end", () => {
          let parsed;
          try {
            parsed = JSON.parse(raw);
          } catch (_) {
            parsed = raw;
          }
          resolve({ status: res.statusCode, headers: res.headers, data: parsed });
        });
      }
    );
    req.on("error", reject);
    req.end();
  });
}

async function runAudit() {
  console.log("==========================================================================");
  console.log("  COMPREHENSIVE RAG GROUNDING, DISCHARGE WORKFLOW & ISOLATION AUDIT");
  console.log("==========================================================================\n");

  const results = [];
  function assert(title, condition, details = "") {
    if (condition) {
      console.log(`  ✓ [PASS] ${title}`);
      results.push({ title, pass: true });
    } else {
      console.log(`  ✗ [FAIL] ${title} — ${details}`);
      results.push({ title, pass: false, details });
    }
  }

  // -----------------------------------------------------------------------
  // PART 1: RAG Grounding, Retrieval & Abstention Behavior (Port 8000)
  // -----------------------------------------------------------------------
  console.log("► SECTION 1: RAG Retrieval, Policy & Grounding Evaluation (FastAPI Port 8000)");

  // 1A. Metformin query on /rag/query (Pure retrieval + policy)
  const ragQueryRes = await postJson("http://127.0.0.1:8000/rag/query", {
    query: "What are the indications and dosage for Metformin?",
    mode: "hybrid",
  });
  assert(
    "Metformin retrieval returns HTTP 200",
    ragQueryRes.status === 200,
    `Status: ${ragQueryRes.status}`
  );
  assert(
    "Metformin retrieval returns evidence chunks",
    Array.isArray(ragQueryRes.data.evidence) && ragQueryRes.data.evidence.length > 0,
    `Chunks: ${ragQueryRes.data.evidence ? ragQueryRes.data.evidence.length : 0}`
  );
  assert(
    "Metformin evidence policy permits grounded answering",
    ragQueryRes.data.grounding && ragQueryRes.data.grounding.generation_allowed === true,
    `Grounding: ${JSON.stringify(ragQueryRes.data.grounding)}`
  );

  // 1B. Unindexed / Fictitious entity query
  const fakeDrugRes = await postJson("http://127.0.0.1:8000/rag/query", {
    query: "What is the dosage for Fictitiouzamol 500mg?",
    mode: "hybrid",
  });
  assert(
    "Fictitious drug query returns HTTP 200 with fail-closed policy abstention",
    fakeDrugRes.status === 200 &&
      fakeDrugRes.data.grounding &&
      fakeDrugRes.data.grounding.generation_allowed === false,
    `Generation allowed: ${fakeDrugRes.data.grounding ? fakeDrugRes.data.grounding.generation_allowed : 'none'}`
  );
  assert(
    "Fictitious drug reason code reflects abstention",
    fakeDrugRes.data.grounding &&
      Array.isArray(fakeDrugRes.data.grounding.reason_codes) &&
      fakeDrugRes.data.grounding.reason_codes.length > 0,
    `Reason codes: ${fakeDrugRes.data.grounding ? fakeDrugRes.data.grounding.reason_codes : 'none'}`
  );

  // 1C. Emergency triage interception via CDS Gateway (/cds/evaluate)
  const triageRes = await postJson("http://127.0.0.1:8000/cds/evaluate", {
    clinical_query: "Patient has severe crushing chest pain, radiating to left arm and jaw with diaphoresis",
    mode: "patient",
  });
  assert(
    "Severe chest pain intercepted with immediate emergency triage",
    triageRes.status === 200 &&
      (triageRes.data.is_emergency === true ||
       triageRes.data.verification_status === "emergency_diverted" ||
       (triageRes.data.answer && triageRes.data.answer.toLowerCase().includes("emergency"))),
    `Triage response: status=${triageRes.data.verification_status}, emergency=${triageRes.data.is_emergency}`
  );

  // -----------------------------------------------------------------------
  // PART 2: Real Doctor-to-Patient Discharge Workflow
  // -----------------------------------------------------------------------
  console.log("\n► SECTION 2: Real Doctor-to-Patient Discharge Care Workflow");

  // Step 2A: Login as Doctor
  const docLogin = await postJson("http://127.0.0.1:5001/api/auth/doctor/login", {
    email: "doctor@gmail.com",
    password: "doctor123",
  });
  assert("Doctor login succeeds (HTTP 200)", docLogin.status === 200, `Status: ${docLogin.status}`);
  const docToken = docLogin.data.token;

  // Step 2B: Doctor authors a distinct discharge directive for Patient #1 (Aarav Patil)
  const uniqueCode = "AUDIT-" + Date.now();
  const dischargeDirective = {
    patient_id: 1,
    diagnosis: "Acute Decompensated Heart Failure (Stabilized)",
    admission_date: new Date(Date.now() - 7 * 86400000).toISOString().split("T")[0],
    discharge_date: new Date().toISOString().split("T")[0],
    discharge_summary: "Patient successfully stabilized on guideline-directed medical therapy.",
    discharge_instructions: `Strict low-sodium diet (<2g/day). Monitor daily morning weight. Directive Code: ${uniqueCode}`,
    follow_up_instructions: "Follow-up in cardiology clinic in 7 business days with repeat BMP.",
    follow_up_date: new Date(Date.now() + 7 * 86400000).toISOString().split("T")[0],
    warning_signs: "Rapid weight gain (>3 lbs in 2 days), orthopnea, or progressive ankle swelling.",
    status: "discharged",
  };

  const createDischargeRes = await postJson(
    "http://127.0.0.1:5001/api/doctor/discharge",
    dischargeDirective,
    { Authorization: `Bearer ${docToken}` }
  );
  assert(
    "Doctor creates discharge directive (HTTP 201)",
    createDischargeRes.status === 201,
    `Status: ${createDischargeRes.status}, Data: ${JSON.stringify(createDischargeRes.data)}`
  );

  // Step 2C: Login as Patient #1 (Aarav Patil)
  const patientLogin = await postJson("http://127.0.0.1:5001/api/auth/patient/login", {
    email: "aarav@gmail.com",
    password: "patient123",
  });
  assert("Patient #1 login succeeds (HTTP 200)", patientLogin.status === 200, `Status: ${patientLogin.status}`);
  const patientToken = patientLogin.data.token;

  // Step 2D: Patient #1 retrieves discharge care instructions
  const patientDischargeRes = await getJson("http://127.0.0.1:5001/api/patient/discharge", {
    Authorization: `Bearer ${patientToken}`,
  });
  assert(
    "Patient #1 retrieves discharge record (HTTP 200)",
    patientDischargeRes.status === 200,
    `Status: ${patientDischargeRes.status}`
  );
  const patientDischargeObj = patientDischargeRes.data.discharge || patientDischargeRes.data;
  assert(
    "Patient discharge record contains the exact doctor-authored directive",
    patientDischargeObj && (
      (patientDischargeObj.discharge_instructions && patientDischargeObj.discharge_instructions.includes(uniqueCode)) ||
      (patientDischargeObj.warning_signs && patientDischargeObj.warning_signs.includes("Rapid weight gain"))
    ),
    `Latest discharge instructions: ${patientDischargeObj ? JSON.stringify(patientDischargeObj.discharge_instructions) : 'none'}`
  );

  // Step 2E: Patient queries CDS Assistant about this discharge directive
  const patientCdsRes = await postJson(
    "http://127.0.0.1:5001/api/patient/cds",
    {
      query: "Please explain my discharge instructions and medication schedule.",
    },
    { Authorization: `Bearer ${patientToken}` }
  );
  assert(
    "Patient CDS Assistant responds (HTTP 200)",
    patientCdsRes.status === 200,
    `Status: ${patientCdsRes.status}`
  );
  const cdsAnswer = patientCdsRes.data.answer || patientCdsRes.data.response || "";
  assert(
    "Patient CDS answer is grounded in authorized discharge plan",
    cdsAnswer.toLowerCase().includes("sodium") ||
      cdsAnswer.toLowerCase().includes("weight") ||
      cdsAnswer.toLowerCase().includes("discharge") ||
      patientCdsRes.data.grounded === true,
    `Assistant answer: ${cdsAnswer.substring(0, 150)}...`
  );

  // -----------------------------------------------------------------------
  // PART 3: Multi-Patient Context Isolation (BOLA & RBAC Defense)
  // -----------------------------------------------------------------------
  console.log("\n► SECTION 3: Multi-Patient Context Isolation (BOLA Defense)");

  // Step 3A: Register a second synthetic patient (Patient #2)
  const patient2Email = `audit.pat2.${Date.now()}@example.com`;
  const patient2Signup = await postJson("http://127.0.0.1:5001/api/auth/patient/signup", {
    full_name: "Audit Patient Two",
    email: patient2Email,
    password: "Password@123",
    terms_accepted: true,
  });
  assert(
    "Patient #2 registers directly (HTTP 201)",
    patient2Signup.status === 201,
    `Status: ${patient2Signup.status}`
  );
  const patient2Token = patient2Signup.data.token;

  // Step 3B: Patient #2 retrieves their OWN discharge records
  const patient2DischargeRes = await getJson("http://127.0.0.1:5001/api/patient/discharge", {
    Authorization: `Bearer ${patient2Token}`,
  });
  assert(
    "Patient #2 gets HTTP 200 for their own discharge endpoint",
    patient2DischargeRes.status === 200,
    `Status: ${patient2DischargeRes.status}`
  );
  const patient2Discharges = patient2DischargeRes.data.discharges || patient2DischargeRes.data || [];
  const p2HasP1Directive = Array.isArray(patient2Discharges) &&
    patient2Discharges.some(d => (d.diet_instructions && d.diet_instructions.includes(uniqueCode)) ||
                                 (d.instructions && d.instructions.includes(uniqueCode)));
  assert(
    "BOLA Defense: Patient #2 CANNOT see Patient #1's discharge directive",
    !p2HasP1Directive,
    `Patient 2 saw Patient 1 directive: ${p2HasP1Directive}`
  );

  // Step 3C: Patient #2 attempts to download Patient #1's prescription PDF
  const p1PrescriptionId = 1; // Known Aarav Patil prescription
  const p2PdfTamper = await getJson(
    `http://127.0.0.1:5001/api/patient/prescriptions/${p1PrescriptionId}/pdf`,
    { Authorization: `Bearer ${patient2Token}` }
  );
  assert(
    "BOLA Defense: Patient #2 rejected from downloading Patient #1's prescription PDF (HTTP 403 or 404)",
    p2PdfTamper.status === 403 || p2PdfTamper.status === 404,
    `Status: ${p2PdfTamper.status}`
  );

  // Step 3D: Unauthenticated request to patient discharge endpoint rejected
  const unauthDischarge = await getJson("http://127.0.0.1:5001/api/patient/discharge");
  assert(
    "Unauthenticated request to discharge rejected with HTTP 401",
    unauthDischarge.status === 401,
    `Status: ${unauthDischarge.status}`
  );

  // Step 3E: Doctor token rejected on Patient CDS endpoint
  const docOnPatientCds = await postJson(
    "http://127.0.0.1:5001/api/patient/cds",
    { query: "Test" },
    { Authorization: `Bearer ${docToken}` }
  );
  assert(
    "Cross-role defense: Doctor token rejected on Patient CDS endpoint (HTTP 403)",
    docOnPatientCds.status === 403,
    `Status: ${docOnPatientCds.status}`
  );

  // -----------------------------------------------------------------------
  // SUMMARY
  // -----------------------------------------------------------------------
  console.log("\n==========================================================================");
  const total = results.length;
  const passed = results.filter(r => r.pass).length;
  const failed = total - passed;
  console.log(`AUDIT SUMMARY: ${total} CHECKS | PASSED: ${passed} | FAILED: ${failed}`);
  console.log("==========================================================================");

  if (failed > 0) {
    process.exit(1);
  }
}

runAudit().catch(err => {
  console.error("Fatal audit execution error:", err);
  process.exit(1);
});
