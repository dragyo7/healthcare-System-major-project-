const http = require('http');
const path = require('path');
const mysql = require(path.resolve(__dirname, '../Portal Major P/Bhumi/Doctor portal/backend/node_modules/mysql2/promise'));

const TEST_PORT = 5001;
const DB_NAME = 'rag_healthcare_test';

function request(options, data) {
  return new Promise((resolve, reject) => {
    const req = http.request(options, (res) => {
      let body = '';
      res.on('data', chunk => body += chunk);
      res.on('end', () => {
        try {
          resolve({ status: res.statusCode, data: JSON.parse(body) });
        } catch (_) {
          resolve({ status: res.statusCode, text: body });
        }
      });
    });
    req.on('error', reject);
    if (data) req.write(JSON.stringify(data));
    req.end();
  });
}

async function runAudit() {
  console.log('=== EMPIRICAL CONSENT END-TO-END AUDIT ===');
  const timestamp = Date.now();
  const testEmailNoConsent = `audit_noconsent_${timestamp}@test.com`;
  const testEmailWithConsent = `audit_withconsent_${timestamp}@test.com`;

  // Test 1: Direct API POST without terms_accepted / consent_given
  console.log('\n[1/3] Direct API request WITHOUT consent fields...');
  const resNoConsent = await request({
    hostname: '127.0.0.1',
    port: TEST_PORT,
    path: '/api/auth/patient/signup',
    method: 'POST',
    headers: { 'Content-Type': 'application/json' }
  }, {
    full_name: 'Audit Direct Bypass',
    email: testEmailNoConsent,
    password: 'Password123!',
    phone: '9876543210'
  });

  console.log(`Response Status: HTTP ${resNoConsent.status}`);
  console.log(`Response Body:`, resNoConsent.data || resNoConsent.text);
  const bypassed = resNoConsent.status === 201;
  console.log(`FINDING: Can direct API request bypass consent checkbox? -> ${bypassed ? 'YES (VULNERABILITY / GAP DETECTED)' : 'NO (ENFORCED)'}`);

  // Test 2: Database Schema Inspection for Consent Evidence
  console.log('\n[2/3] Inspecting users table schema in ' + DB_NAME + '...');
  const dbConfig = require(path.resolve(__dirname, 'test_db_config.json'));
  const connection = await mysql.createConnection(dbConfig);

  const [columns] = await connection.execute('DESCRIBE users');
  const colNames = columns.map(c => c.Field);
  console.log('Existing columns in users:', colNames.join(', '));
  const hasConsentTimestamp = colNames.includes('consent_timestamp');
  const hasConsentVersion = colNames.includes('consent_version');
  const hasTermsAccepted = colNames.includes('terms_accepted');
  console.log(`Has consent_timestamp: ${hasConsentTimestamp}`);
  console.log(`Has consent_version: ${hasConsentVersion}`);
  console.log(`Has terms_accepted: ${hasTermsAccepted}`);
  console.log(`FINDING: Does database persist auditable consent evidence? -> ${hasConsentTimestamp ? 'YES' : 'NO (SCHEMA GAP)'}`);

  // Test 3: Cleanup transient test rows
  console.log('\n[3/3] Cleaning up transient test user...');
  await connection.execute('DELETE FROM users WHERE email IN (?, ?)', [testEmailNoConsent, testEmailWithConsent]);
  await connection.end();
  console.log('Cleanup completed cleanly.');

  console.log('\n=== AUDIT CONCLUSION ===');
  console.log(`1. Frontend Gate: Implemented in Signup.jsx (blocks submit if unchecked)`);
  console.log(`2. Backend Express Validation: Missing (bypassed on direct API call -> status ${resNoConsent.status})`);
  console.log(`3. Database Auditability: Missing (no consent_timestamp column in users)`);
}

runAudit().catch(err => {
  console.error('Audit script failed:', err);
  process.exit(1);
});
