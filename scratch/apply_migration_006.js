const fs = require('fs');
const path = require('path');
const mysql = require(path.resolve(__dirname, '../Portal Major P/Bhumi/Doctor portal/backend/node_modules/mysql2/promise'));
const testDbConfig = require(path.resolve(__dirname, 'test_db_config.json'));

async function applyMigration006() {
  console.log('=== APPLYING MIGRATION 006 TO TEST DATABASE ===');
  console.log(`Target Database: ${testDbConfig.database} (User: ${testDbConfig.user})`);

  if (!testDbConfig.database.includes('test') && !testDbConfig.database.includes('disposable')) {
    throw new Error(`SAFETY ABORT: Refusing to run on non-test database '${testDbConfig.database}'`);
  }

  const conn = await mysql.createConnection(testDbConfig);

  try {
    // Check if columns already exist
    const [cols] = await conn.execute('DESCRIBE users');
    const colNames = cols.map(c => c.Field);
    if (!colNames.includes('consent_timestamp')) {
      const sql = fs.readFileSync(path.resolve(__dirname, '../migrations/006_add_consent_audit_to_users.sql'), 'utf8');
      console.log('Executing Migration 006 SQL...');
      await conn.query(sql);
      console.log('Migration 006 executed successfully.');
    } else {
      console.log('Columns consent_timestamp already exists. Skipping ALTER TABLE.');
    }

    // Ensure schema_migrations entry
    await conn.execute(`
      CREATE TABLE IF NOT EXISTS schema_migrations (
        version VARCHAR(100) PRIMARY KEY,
        applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
      ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
    `);

    await conn.execute(
      `INSERT IGNORE INTO schema_migrations (version) VALUES ('006_add_consent_audit_to_users.sql')`
    );

    const [updatedCols] = await conn.execute('DESCRIBE users');
    console.log('\nVerified users table columns:');
    for (const c of updatedCols) {
      console.log(`  - ${c.Field}: ${c.Type} (${c.Null === 'YES' ? 'NULL' : 'NOT NULL'})`);
    }

  } finally {
    await conn.end();
  }
}

applyMigration006().catch(err => {
  console.error('Migration failed:', err);
  process.exit(1);
});
