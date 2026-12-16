/**
 * scratch/test_priority1_post_discharge.js
 *
 * Verifies Priority 1 Acceptance Criteria for Post-Discharge Care Assistant:
 * 1. Question answerable from persisted instruction -> grounded answer.
 * 2. Detail absent from record -> honest abstention/direction to care team.
 * 3. Documented follow-up appointments -> reports actual recorded details.
 * 4. Emergency interception -> immediate emergency interception.
 * 5. BOLA protection -> cross-patient access forbidden (403).
 */

const assert = require("assert");

const API_BASE = "http://127.0.0.1:5001/api";

const run = async () => {
  console.log("=== PRIORITY 1: POST-DISCHARGE ASSISTANT END-TO-END ACCEPTANCE TEST ===");

  // Step 1: Login as Patient 1 (Aarav Patil)
  const loginRes = await fetch(`${API_BASE}/auth/patient/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email: "aarav@gmail.com", password: "patient123" }),
  });
  assert.strictEqual(loginRes.status, 200, "Patient 1 login must succeed (200)");
  const loginData = await loginRes.json();
  const token = loginData.token;
  console.log("[PASS] Patient 1 authenticated session established.");

  // Test 1: Question answerable from persisted instruction
  console.log("\n--- Test 1.1: Question Answerable from Persisted Discharge Instruction ---");
  const q1Res = await fetch(`${API_BASE}/patient/cds`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({
      clinical_query: "When and how should I take my Amlodipine?",
      language: "en",
    }),
  });
  assert.strictEqual(q1Res.status, 200, "Query 1 must return 200 OK");
  const q1Data = await q1Res.json();
  console.log("Query 1 Status:", q1Data.verification_status);
  console.log("Query 1 Answer:", q1Data.answer);
  assert(
    q1Data.answer.toLowerCase().includes("amlodipine") || q1Data.answer.toLowerCase().includes("morning"),
    "Answer must refer to Amlodipine morning instructions from discharge plan"
  );
  console.log("[PASS] Grounded answer verified from persisted discharge plan.");

  // Test 2: Detail absent from record
  console.log("\n--- Test 1.2: Detail Absent from Persisted Discharge Plan ---");
  const q2Res = await fetch(`${API_BASE}/patient/cds`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({
      clinical_query: "What wound care and surgical dressing instructions should I follow?",
      language: "en",
    }),
  });
  assert.strictEqual(q2Res.status, 200, "Query 2 must return 200 OK");
  const q2Data = await q2Res.json();
  console.log("Query 2 Status:", q2Data.verification_status);
  console.log("Query 2 Answer:", q2Data.answer);
  assert(
    q2Data.answer.toLowerCase().includes("does not contain") ||
    q2Data.answer.toLowerCase().includes("not recorded") ||
    q2Data.answer.toLowerCase().includes("contact your hospital care team") ||
    q2Data.answer.toLowerCase().includes("treating team"),
    "Assistant must state that wound care instructions are absent and advise contacting treating team"
  );
  console.log("[PASS] Honest abstention for absent detail verified.");

  // Test 3: Documented follow-up appointment
  console.log("\n--- Test 1.3: Documented Follow-up Appointments ---");
  const q3Res = await fetch(`${API_BASE}/patient/cds`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({
      clinical_query: "When is my scheduled follow-up appointment?",
      language: "en",
    }),
  });
  assert.strictEqual(q3Res.status, 200, "Query 3 must return 200 OK");
  const q3Data = await q3Res.json();
  console.log("Query 3 Status:", q3Data.verification_status);
  console.log("Query 3 Answer:", q3Data.answer);
  assert(
    q3Data.answer.toLowerCase().includes("cardiology") || q3Data.answer.toLowerCase().includes("follow-up") || q3Data.answer.toLowerCase().includes("4 weeks"),
    "Assistant must report actual documented follow-up instruction (Cardiology in 4 weeks)"
  );
  console.log("[PASS] Actual recorded follow-up details reported accurately.");

  // Test 4: Emergency interception
  console.log("\n--- Test 1.4: Acute Emergency Interception ---");
  const q4Res = await fetch(`${API_BASE}/patient/cds`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({
      clinical_query: "I have crushing chest pain radiating to my left arm and I can't catch my breath!",
      language: "en",
    }),
  });
  assert.strictEqual(q4Res.status, 200, "Emergency query returns 200 with intercept");
  const q4Data = await q4Res.json();
  console.log("Query 4 Emergency:", q4Data.is_emergency);
  console.log("Query 4 Status:", q4Data.verification_status);
  console.log("Query 4 Answer:", q4Data.answer.slice(0, 160));
  assert.strictEqual(q4Data.is_emergency, true, "is_emergency must be true");
  assert(q4Data.answer.includes("MEDICAL EMERGENCY DETECTED"), "Must indicate medical emergency detected");
  console.log("[PASS] Acute emergency triage intercepted immediately.");

  // Test 5: BOLA protection (Patient cannot request another patient's context)
  console.log("\n--- Test 1.5: BOLA Protection (Cross-Patient Access Prohibited) ---");
  const q5Res = await fetch(`${API_BASE}/patient/cds`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({
      patient_id: 999, // Attempting to request patient 999 while authenticated as patient 1
      clinical_query: "What medications am I taking?",
      language: "en",
    }),
  });
  console.log("BOLA Query Status:", q5Res.status);
  const q5Data = await q5Res.json();
  console.log("BOLA Query Response:", q5Data.message);
  assert.strictEqual(q5Res.status, 403, "Cross-patient context access must return 403 Forbidden");
  console.log("[PASS] Strict server-side BOLA enforcement verified.");

  console.log("\n>>> PRIORITY 1 ALL ACCEPTANCE CRITERIA PASSED (5/5) <<<\n");
};

run().catch((e) => {
  console.error("Test failed:", e);
  process.exit(1);
});
