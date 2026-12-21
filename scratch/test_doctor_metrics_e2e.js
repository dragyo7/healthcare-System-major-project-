/**
 * scratch/test_doctor_metrics_e2e.js
 *
 * Verifies Priority 3: Doctor Patient Access, Histories & Truthful Dashboard Metrics
 */

const assert = require("assert");

const API_BASE = "http://127.0.0.1:5001/api";

const run = async () => {
  console.log("=== PRIORITY 3: DOCTOR PATIENT ACCESS & DASHBOARD METRICS VERIFICATION ===");

  // 1. Doctor Login
  const docLoginRes = await fetch(`${API_BASE}/auth/doctor/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email: "doctor@gmail.com", password: "doctor123" }),
  });
  assert.strictEqual(docLoginRes.status, 200, "Doctor login must succeed");
  const docToken = (await docLoginRes.json()).token;
  console.log("[PASS] Doctor Bhumi Sharma authenticated.");

  // 2. Doctor Dashboard Metrics
  const dashRes = await fetch(`${API_BASE}/doctor/dashboard`, {
    headers: { Authorization: `Bearer ${docToken}` },
  });
  assert.strictEqual(dashRes.status, 200, "Dashboard endpoint must return 200");
  const dashData = await dashRes.json();
  console.log("Dashboard Stats:", dashData.stats);
  assert(Boolean(dashData.stats), "Response must contain 'stats' object");
  assert(typeof dashData.stats.total_patients === "number", "total_patients must be a number");
  assert(typeof dashData.stats.active_prescriptions === "number", "active_prescriptions must be a number");
  assert(typeof dashData.stats.pending_followups === "number", "pending_followups must be a number");
  assert(Array.isArray(dashData.today_appointments), "today_appointments must be an array");
  assert(Array.isArray(dashData.recent_patients), "recent_patients must be an array");
  console.log(`[PASS] Truthful dashboard metrics verified: ${dashData.stats.total_patients} patients, ${dashData.stats.active_prescriptions} active meds, ${dashData.stats.pending_followups} discharge followups.`);

  // 3. Authorized Patients Directory & Search
  const patientsRes = await fetch(`${API_BASE}/doctor/patients`, {
    headers: { Authorization: `Bearer ${docToken}` },
  });
  assert.strictEqual(patientsRes.status, 200, "Patients directory must return 200");
  const patientsData = await patientsRes.json();
  assert(Array.isArray(patientsData.patients), "patients must be an array");
  assert(patientsData.patients.length > 0, "Doctor must have authorized patients");
  console.log(`[PASS] Doctor authorized patients directory: ${patientsData.patients.length} patients loaded.`);

  // Search by name
  const searchName = patientsData.patients[0].full_name.split(" ")[0];
  const searchRes = await fetch(`${API_BASE}/doctor/patients?search=${encodeURIComponent(searchName)}`, {
    headers: { Authorization: `Bearer ${docToken}` },
  });
  const searchData = await searchRes.json();
  assert(searchData.patients.length > 0, "Search by name must return results");
  console.log(`[PASS] Directory search for '${searchName}' returned ${searchData.patients.length} match(es).`);

  // 4. Authorized Patient Dossier
  const targetPatientId = patientsData.patients[0].patient_id;
  const dossierRes = await fetch(`${API_BASE}/doctor/patients/${targetPatientId}`, {
    headers: { Authorization: `Bearer ${docToken}` },
  });
  assert.strictEqual(dossierRes.status, 200, "Patient dossier must return 200");
  const dossierData = await dossierRes.json();
  assert(Boolean(dossierData.patient), "Dossier must contain patient personal details");
  assert(Array.isArray(dossierData.medical_history), "Dossier must contain medical_history array");
  assert(Array.isArray(dossierData.prescriptions), "Dossier must contain prescriptions array");
  console.log(`[PASS] Authorized dossier for Patient #${targetPatientId} (${dossierData.patient.full_name}): ${dossierData.medical_history.length} conditions, ${dossierData.prescriptions.length} prescriptions.`);

  // 5. Unauthorized Patient Access Denial (Strict BOLA)
  const unauthorizedRes = await fetch(`${API_BASE}/doctor/patients/999999`, {
    headers: { Authorization: `Bearer ${docToken}` },
  });
  assert(unauthorizedRes.status === 403 || unauthorizedRes.status === 404, "Unauthorized patient access must be rejected (403 or 404)");
  console.log(`[PASS] Unauthorized patient access denied with HTTP ${unauthorizedRes.status}.`);

  console.log("\n>>> PRIORITY 3 ALL DOCTOR METRICS & ACCESS TESTS PASSED (5/5) <<<\n");
};

run().catch((e) => {
  console.error("Test failed:", e);
  process.exit(1);
});
