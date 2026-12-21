const fs = require('fs');
const path = require('path');

const suites = [
  'tests/integration/test_route_authorization_matrix.js',
  'scratch/test_activation_and_role_mismatch.js',
  'scratch/test_receptionist_endpoints.js',
  'scratch/test_phase3_express_bridge.js',
  'scratch/test_portal_cds_responsibilities.js',
  'scratch/test_prescription_ocr_pipeline.js',
  'scratch/test_patient_and_discharge.js',
  'scratch/test_doctor_portal_e2e.js',
  'scratch/test_full_system_multi_role_e2e.js',
  'tests/test_adversarial_gateway_e2e.js',
  'scratch/test_supabase_security_and_deployment.js',
  'scratch/test_auth_and_tampering_security.js',
  'tests/integration/test_concurrent_prescription_idempotency.js',
  'tests/integration/test_pdf_ownership_and_lock_failure.js',
  'tests/test_jwt_security_configuration.js',
  'tests/test_destructive_guard_rejection.js'
];

suites.forEach((s, idx) => {
  const code = fs.readFileSync(path.resolve(__dirname, '..', s), 'utf8');
  
  // Find direct SQL queries
  const sqlRegex = /(INSERT\s+INTO|UPDATE|DELETE\s+FROM|DROP\s+TABLE|ALTER\s+TABLE|TRUNCATE)\s+[`"']?([a-zA-Z0-9_]+)[`"']?/gi;
  const sqlOps = [];
  let m;
  while ((m = sqlRegex.exec(code)) !== null) {
    sqlOps.push({ statement: m[0], table: m[2] });
  }

  // Find HTTP calls
  const httpCalls = [];
  const httpRegex = /(POST|PUT|DELETE|PATCH)\s+([/a-zA-Z0-9_:-]+)/gi;
  while ((m = httpRegex.exec(code)) !== null) {
    httpCalls.push({ method: m[1], path: m[2] });
  }
  
  // Also look for httpRequest({ ... method: 'POST', path: '...' })
  const methodRegex = /method:\s*['"](POST|PUT|DELETE|PATCH)['"]/gi;
  const pathRegex = /path:\s*['"]([/a-zA-Z0-9_:-?=&]+)['"]/gi;
  
  const usesDirectDb = /mysql\.createConnection|createPool/i.test(code);
  const dbConfigMatches = code.match(/database:\s*['"]([^'"]+)['"]/i);
  const dbTarget = dbConfigMatches ? dbConfigMatches[1] : (usesDirectDb ? 'via testHelper/env' : 'none');

  console.log(`\n[Suite ${idx + 1}] ${s}`);
  console.log(`  Direct DB Connection: ${usesDirectDb} (target: ${dbTarget})`);
  console.log(`  Direct SQL Mutations (${sqlOps.length}):`, sqlOps.map(x => x.statement));
  console.log(`  HTTP Mutation Signals (${httpCalls.length}):`, httpCalls.slice(0, 5));
});
