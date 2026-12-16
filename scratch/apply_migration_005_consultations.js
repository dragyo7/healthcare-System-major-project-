/**
 * Migration 005: Appointment Consultation Metadata
 * Adds consultation tracking fields to appointments table on rag_healthcare_test
 */
const path = require("path");
const fs = require("fs");
const mysql = require(path.resolve(__dirname, "../Portal Major P/Bhumi/Doctor portal/backend/node_modules/mysql2/promise"));

async function applyMigration() {
  const testConfig = JSON.parse(fs.readFileSync(path.resolve(__dirname, "test_db_config.json"), "utf8"));
  const conn = await mysql.createConnection(testConfig);

  console.log("► Applying Migration 005: Appointment Consultation Tracking on rag_healthcare_test...");

  const [cols] = await conn.execute("DESCRIBE appointments");
  const colNames = cols.map(c => c.Field);

  if (!colNames.includes("consultation_status")) {
    await conn.execute(`
      ALTER TABLE appointments
      ADD COLUMN consultation_status ENUM('not_started', 'in_progress', 'completed') DEFAULT 'not_started',
      ADD COLUMN consultation_room_id VARCHAR(128) NULL,
      ADD COLUMN consultation_started_at DATETIME NULL,
      ADD COLUMN consultation_ended_at DATETIME NULL
    `);
    console.log("  ✓ Added consultation columns to appointments table.");
  } else {
    console.log("  ✓ Consultation columns already exist.");
  }

  await conn.end();
  console.log("✓ Migration 005 applied successfully!\n");
}

applyMigration().catch(err => {
  console.error("Migration 005 failed:", err);
  process.exit(1);
});
