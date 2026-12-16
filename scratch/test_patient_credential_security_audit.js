const assert = require('assert');

const API_BASE = 'http://127.0.0.1:5001/api';

async function run() {
  console.log('========================================================================');
  console.log('  INDEPENDENT AUDIT: PATIENT CREDENTIAL SECURITY & ACTIVATION REMOVAL');
  console.log('========================================================================\n');

  // Step 1: Login as Receptionist
  console.log('[1/7] Authenticating as receptionist...');
  const recLoginRes = await fetch(`${API_BASE}/auth/receptionist/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email: 'receptionist@gmail.com', password: 'receptionist123' })
  });
  const recLoginData = await recLoginRes.json();
  assert.strictEqual(recLoginRes.status, 200, 'Receptionist login must succeed');
  const token = recLoginData.token;
  console.log('  -> Receptionist authenticated successfully. Token acquired.\n');

  // Step 2: Attempt patient registration WITHOUT password
  console.log('[2/7] Testing registration without password...');
  const testEmail = `sec_audit_${Date.now()}@example.com`;
  const noPassRes = await fetch(`${API_BASE}/receptionist/patients`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`
    },
    body: JSON.stringify({
      full_name: 'Security Test Patient',
      email: testEmail,
      phone: '+91 98765 43210',
      date_of_birth: '1995-05-15',
      gender: 'Male',
      blood_group: 'O+'
    })
  });
  const noPassData = await noPassRes.json();
  assert.strictEqual(noPassRes.status, 400, 'Registration without password must be rejected');
  assert.strictEqual(noPassData.field, 'password', 'Must specify password field in rejection');
  console.log('  -> Successfully rejected missing password: HTTP 400 with field="password".\n');

  // Step 3: Attempt patient registration with WEAK password (< 8 chars)
  console.log('[3/7] Testing registration with weak password (< 8 chars)...');
  const weakPassRes = await fetch(`${API_BASE}/receptionist/patients`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`
    },
    body: JSON.stringify({
      full_name: 'Security Test Patient',
      email: testEmail,
      phone: '+91 98765 43210',
      password: 'short'
    })
  });
  const weakPassData = await weakPassRes.json();
  assert.strictEqual(weakPassRes.status, 400, 'Registration with short password must be rejected');
  console.log('  -> Successfully rejected short password: HTTP 400.\n');

  // Step 4: Register patient with UNIQUE secure password
  console.log('[4/7] Registering patient with unique secure password...');
  const uniquePassword = `P@ss_${Date.now()}_Secure!`;
  const validRegRes = await fetch(`${API_BASE}/receptionist/patients`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`
    },
    body: JSON.stringify({
      full_name: 'Vikram Malhotra',
      email: testEmail,
      phone: '+91 98765 43210',
      date_of_birth: '1990-08-20',
      gender: 'Male',
      blood_group: 'B+',
      address: '42 MG Road, Pune',
      password: uniquePassword
    })
  });
  const validRegData = await validRegRes.json();
  assert.strictEqual(validRegRes.status, 201, 'Registration with valid password must succeed with HTTP 201');
  assert.strictEqual(validRegData.activation_token, undefined, 'Must NOT contain activation_token');
  assert.strictEqual(validRegData.activation_url, undefined, 'Must NOT contain activation_url');
  console.log('  -> Patient registered successfully (HTTP 201). Zero activation tokens or URLs produced.\n');

  // Step 5: Duplicate registration prevention
  console.log('[5/7] Testing duplicate email registration...');
  const dupRes = await fetch(`${API_BASE}/receptionist/patients`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`
    },
    body: JSON.stringify({
      full_name: 'Duplicate Patient',
      email: testEmail,
      phone: '+91 98765 43210',
      password: uniquePassword
    })
  });
  assert.strictEqual(dupRes.status, 409, 'Duplicate registration must be rejected with HTTP 409 Conflict');
  console.log('  -> Duplicate registration rejected with HTTP 409.\n');

  // Step 6: Immediate login with UNIQUE password
  console.log('[6/7] Logging in immediately with unique password...');
  const patLoginRes = await fetch(`${API_BASE}/auth/patient/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email: testEmail, password: uniquePassword })
  });
  const patLoginData = await patLoginRes.json();
  assert.strictEqual(patLoginRes.status, 200, 'Immediate login with unique password must succeed');
  assert.ok(patLoginData.token, 'Must return valid JWT token');
  assert.strictEqual(patLoginData.patient.role, 'patient', 'Role must strictly be patient');
  console.log('  -> Immediate login successful (HTTP 200). Patient session established.\n');

  // Step 7: Verify OLD DEFAULT PASSWORD "patient123" is REJECTED
  console.log('[7/7] Verifying that legacy default "patient123" is REJECTED...');
  const failLoginRes = await fetch(`${API_BASE}/auth/patient/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email: testEmail, password: 'patient123' })
  });
  assert.strictEqual(failLoginRes.status, 401, 'Legacy default password must fail with HTTP 401');
  console.log('  -> Legacy default password "patient123" rejected with HTTP 401 Unauthorized.\n');

  console.log('========================================================================');
  console.log('  ALL 7 PATIENT CREDENTIAL SECURITY CHECKS PASSED (100%)');
  console.log('========================================================================');
}

run().catch(err => {
  console.error('\nFAIL:', err);
  process.exit(1);
});
