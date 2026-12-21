/**
 * scratch/test_safety_preflight.js
 *
 * Centralized, fail-closed database safety preflight and fixture cleanup manager.
 * 
 * Invariants enforced:
 * 1. Opt-in requirement: ALLOW_DESTRUCTIVE_DATABASE_TESTS === "true".
 * 2. Primary database immunity: 'rag_healthcare' or anything with 'prod' is strictly forbidden.
 * 3. Exact database identity match: Direct SQL SELECT DATABASE() must match expected test DB.
 * 4. Gateway synchronization: The running Express gateway (/api/health) must report the EXACT same database_name.
 * 5. Tracked Fixtures: Captures created fixture IDs and guarantees targeted cleanup in a finally block.
 *    Broad DELETE operations (by date, time, 1=1) are strictly prohibited.
 */

const http = require("http");
const mysql = require("../Portal Major P/Bhumi/Doctor portal/backend/node_modules/mysql2/promise");
const { verifyDestructiveTestSafety, probeGatewaySafety } = require("../tests/safety/databaseSafetyGuard");

class FixtureTracker {
  constructor(pool) {
    this.pool = pool;
    this.fixtures = []; // Array of { table, idColumn, idValue }
  }

  track(table, idColumn, idValue) {
    if (idValue !== undefined && idValue !== null) {
      this.fixtures.push({ table, idColumn, idValue });
    }
  }

  async cleanupAll() {
    if (!this.pool || this.fixtures.length === 0) return;
    // Clean up in reverse creation order (child records first)
    const reversed = [...this.fixtures].reverse();
    const errors = [];
    for (const fix of reversed) {
      try {
        await this.pool.execute(
          `DELETE FROM \`${fix.table}\` WHERE \`${fix.idColumn}\` = ?`,
          [fix.idValue]
        );
      } catch (err) {
        console.error(`[SAFETY CLEANUP ERROR] Failed to delete from ${fix.table} (${fix.idColumn}=${fix.idValue}):`, err.message);
        errors.push(err);
      }
    }
    this.fixtures = [];
    if (errors.length > 0) {
      throw new Error(`Fixture cleanup failed for ${errors.length} record(s): ${errors.map(e => e.message).join("; ")}`);
    }
  }
}

async function initSafetyGuard({
  expectedDbName = "rag_healthcare_test",
  expectedPort = 5001,
  dbConfig = null,
  requireGateway = true
} = {}) {
  // 1. Check explicit opt-in
  if (process.env.ALLOW_DESTRUCTIVE_DATABASE_TESTS !== "true") {
    // If not set, check if test runner opted in or throw error
    throw new Error(
      "SAFETY PREFLIGHT VIOLATION: Mutating test execution requires explicit environment variable ALLOW_DESTRUCTIVE_DATABASE_TESTS=true."
    );
  }

  // 2. Verify target DB name safety rules
  verifyDestructiveTestSafety(expectedDbName);

  // 3. Probe Express Gateway database identity
  if (requireGateway) {
    await probeGatewaySafety(expectedPort, expectedDbName, "127.0.0.1", { allowInactive: false });
  }

  // 4. Verify Direct SQL Connection matches expectedDbName
  let pool = null;
  if (dbConfig) {
    if (dbConfig.database !== expectedDbName) {
      throw new Error(
        `SAFETY PREFLIGHT VIOLATION: dbConfig.database ('${dbConfig.database}') does not match expectedDbName ('${expectedDbName}').`
      );
    }
    pool = mysql.createPool(dbConfig);
    const [rows] = await pool.execute("SELECT DATABASE() AS current_db");
    const activeDb = rows[0]?.current_db;
    if (activeDb !== expectedDbName) {
      await pool.end();
      throw new Error(
        `SAFETY PREFLIGHT VIOLATION: Direct MySQL connection is attached to '${activeDb}', but test requires '${expectedDbName}'!`
      );
    }
  }

  const tracker = pool ? new FixtureTracker(pool) : null;

  return {
    pool,
    tracker,
    cleanup: async () => {
      if (tracker) await tracker.cleanupAll();
      if (pool) await pool.end();
    }
  };
}

module.exports = {
  initSafetyGuard,
  FixtureTracker
};
