/**
 * scratch/test_receptionist_direct_signup_e2e.js
 *
 * Verifies Priority 2: Direct Active Patient Provisioning (Zero Activation Tokens)
 */

const assert = require("assert");

const API_BASE = "http://127.0.0.1:5001/api";

const run = async () => {
  console.log("=== PRIORITY 2: RECEPTIONIST DIRECT REGISTRATION & LOGIN (ZERO ACTIVATION) ===");

  // 1. Receptionist Login
  const recLoginRes = await fetch(`${API_BASE}/auth/receptionist/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email: "receptionist@gmail.com", password: "receptionist123" }),
  });
  assert.strictEqual(recLoginRes.status, 200, "Receptionist login must succeed");
  const recToken = (await recLoginRes.json()).token;
  console.log("[PASS] Receptionist authenticated.");

  // 2. Register Walk-In Patient
  const uniqueEmail = `rohan.test.${Date.now()}@example.com`;
  const regRes = await fetch(`${API_BASE}/receptionist/patients`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${recToken}`,
    },
    body: JSON.stringify({
      full_name: "Rohan Deshmukh",
      email: uniqueEmail,
      phone: "9876543210",
      date_of_birth: "1994-06-15",
      gender: "Male",
      blood_group: "B+",
      address: "Pune, Maharashtra",
      emergency_contact: "Sunita Deshmukh (9876543211)",
      allergies: "No known drug allergies",
    }),
  });
  assert.strictEqual(regRes.status, 201, "Patient registration must return 201 Created");
  const regData = await regRes.json();

  console.log("Registration Message:", regData.message);
  console.log("Account Status:", regData.patient.account_status);
  console.log("Has activation_token:", Boolean(regData.activation_token));
  console.log("Has activation_url:", Boolean(regData.activation_url));

  assert.strictEqual(regData.activation_token, undefined, "Must NOT contain activation_token");
  assert.strictEqual(regData.activation_url, undefined, "Must NOT contain activation_url");
  assert.strictEqual(regData.patient.account_status, "active", "Account status must be 'active'");
  console.log("[PASS] Patient registered directly without activation token/URL.");

  // 3. New Patient Immediate Login (using initial password 'patient123')
  const newPatLoginRes = await fetch(`${API_BASE}/auth/patient/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      email: uniqueEmail,
      password: "patient123",
    }),
  });
  assert.strictEqual(newPatLoginRes.status, 200, "New patient must log in immediately with initial credentials");
  const newPatLoginData = await newPatLoginRes.json();
  assert(Boolean(newPatLoginData.token), "Must receive valid JWT token");
  console.log(`[PASS] New patient (${uniqueEmail}) successfully logged in immediately without manual activation.`);

  // 4. New Patient can access their own profile
  const profileRes = await fetch(`${API_BASE}/patient/profile`, {
    headers: { Authorization: `Bearer ${newPatLoginData.token}` },
  });
  assert.strictEqual(profileRes.status, 200, "Patient profile must return 200");
  const profileData = await profileRes.json();
  assert.strictEqual(profileData.user.full_name, "Rohan Deshmukh");
  console.log(`[PASS] Patient profile loaded: ${profileData.user.full_name}, Blood Group: ${profileData.patient.blood_group}.`);

  console.log("\n>>> PRIORITY 2 RECEPTIONIST INTAKE & DIRECT LOGIN PASSED (4/4) <<<\n");
};

run().catch((e) => {
  console.error("Test failed:", e);
  process.exit(1);
});
