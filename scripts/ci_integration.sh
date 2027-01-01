#!/usr/bin/env bash
# Builds rag_healthcare_test from empty and runs the integration suites that need MySQL but not the CDS gateway,
# corpus or models (DEC-100). CI runs it against a MySQL service; it also runs locally against a throwaway server.
#   DB_HOST, DB_PORT: an empty MySQL 8 server.  DB_ROOT_PASSWORD: its root password.  JWT_SECRET: any test value.
# Overwrites scratch/test_db_config.json (a fresh random password for cdss_test_user).
set -euo pipefail
cd "$(dirname "$0")/.."
export TEST_EXPRESS_PORT="${TEST_EXPRESS_PORT:-5001}" DB_NAME=rag_healthcare_test ALLOW_DESTRUCTIVE_DATABASE_TESTS=true
# No gateway in CI. Point the backend at a closed port so a local run behaves the same even if 8000 is up.
export CDS_SERVICE_URL=http://127.0.0.1:9

DB_USER=root DB_PASSWORD="$DB_ROOT_PASSWORD" node scratch/provision_and_verify_test_db.js
node scripts/seed_disposable_test_db.js
DB_USER=cdss_test_user DB_PASSWORD="$(node -p "require('./scratch/test_db_config.json').password")" node scripts/run_migrations.js

node scripts/start_test_backend.js > ci_backend.log 2>&1 &
BACKEND=$!
trap 'kill $BACKEND 2>/dev/null || true' EXIT
for _ in $(seq 60); do curl -sf "http://127.0.0.1:$TEST_EXPRESS_PORT/health" >/dev/null && break; sleep 1; done
curl -sf "http://127.0.0.1:$TEST_EXPRESS_PORT/health" >/dev/null || { cat ci_backend.log; exit 1; }

export DB_USER=cdss_test_user
failed=0
# Not here: test_concurrent_prescription_idempotency.js. Creating a prescription runs the gateway's safety screen,
# which fails closed (503) without it. It runs in tests/run_all_tests.js with the gateway.
for suite in \
  tests/integration/test_route_authorization_matrix.js \
  scratch/test_activation_and_role_mismatch.js \
  scratch/test_auth_and_tampering_security.js \
  tests/integration/test_staff_approval_queue.js \
  tests/integration/test_doctor_schedule_hours.js \
  tests/unit/test_migration_checksum.js \
  tests/integration/test_password_policy_and_lockout.js \
  tests/test_jwt_security_configuration.js \
  tests/test_destructive_guard_rejection.js \
  tests/test_prescription_line_reading.js; do
  if node "$suite" > ci_suite.log 2>&1; then echo "PASS $suite"; else echo "FAIL $suite"; tail -30 ci_suite.log; failed=1; fi
done
rm -f ci_suite.log
exit $failed
