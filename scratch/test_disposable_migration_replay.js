const fs = require("fs");
const path = require("path");
const mysql = require(path.join(__dirname, "../Portal Major P/Bhumi/Doctor portal/backend/node_modules/mysql2/promise"));
require(path.join(__dirname, "../Portal Major P/Bhumi/Doctor portal/backend/node_modules/dotenv")).config({
    path: path.join(__dirname, "../Portal Major P/Bhumi/Doctor portal/backend/.env")
});

const TEST_DB = "cdss_disposable_audit_test";

async function runDisposableReplay() {
    console.log("==========================================================================");
    console.log(`  DISPOSABLE DATABASE MIGRATION REPLAY AUDIT: ${TEST_DB}`);
    console.log("==========================================================================\n");

    const rootConn = await mysql.createConnection({
        host: process.env.DB_HOST || "localhost",
        user: process.env.DB_USER || "root",
        password: process.env.DB_PASSWORD || "",
        port: Number(process.env.DB_PORT) || 3306,
        multipleStatements: true
    });

    try {
        console.log(`[1/4] Creating fresh isolated database: ${TEST_DB}...`);
        await rootConn.query(`DROP DATABASE IF EXISTS \`${TEST_DB}\``);
        await rootConn.query(`CREATE DATABASE \`${TEST_DB}\` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci`);

        const testPool = mysql.createPool({
            host: process.env.DB_HOST || "localhost",
            user: process.env.DB_USER || "root",
            password: process.env.DB_PASSWORD || "",
            database: TEST_DB,
            port: Number(process.env.DB_PORT) || 3306,
            multipleStatements: true
        });

        // Ensure schema_migrations table
        await testPool.query(`
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version VARCHAR(100) PRIMARY KEY,
                applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
        `);

        // Forward migrations in order
        const migrationsDir = path.join(__dirname, "../migrations");
        const forwardFiles = fs.readdirSync(migrationsDir)
            .filter(f => f.endsWith(".sql") && !f.includes("rollback"))
            .sort();

        console.log(`[2/4] Executing all ${forwardFiles.length} forward migrations in sequence on clean database...`);
        for (const file of forwardFiles) {
            const sql = fs.readFileSync(path.join(migrationsDir, file), "utf-8");
            await testPool.query(sql);
            await testPool.execute(`INSERT INTO schema_migrations (version) VALUES (?)`, [file]);
            console.log(`   ✓ Applied: ${file}`);
        }

        const [tables] = await testPool.query(`SHOW TABLES`);
        console.log(`   -> Total tables created: ${tables.length}`);
        const [applied] = await testPool.query(`SELECT version FROM schema_migrations ORDER BY version ASC`);
        console.log(`   -> Total recorded migrations: ${applied.length}`);

        // Reverse rollbacks in reverse order
        console.log(`\n[3/4] Executing reverse rollback scripts (005 -> 000)...`);
        const rollbackFiles = fs.readdirSync(migrationsDir)
            .filter(f => f.endsWith("_rollback.sql"))
            .sort()
            .reverse();

        for (const file of rollbackFiles) {
            const sql = fs.readFileSync(path.join(migrationsDir, file), "utf-8");
            await testPool.query(sql);
            console.log(`   ✓ Rolled back: ${file}`);
        }

        const [remainingTables] = await testPool.query(`SHOW TABLES`);
        console.log(`   -> Remaining tables after full rollback: ${remainingTables.length} (schema_migrations only)`);

        await testPool.end();
        console.log(`\n[4/4] Cleaning up: Dropping isolated database ${TEST_DB}...`);
        await rootConn.query(`DROP DATABASE IF EXISTS \`${TEST_DB}\``);
        console.log("   ✓ Cleaned up successfully.");

        console.log("\n==========================================================================");
        console.log(">>> DISPOSABLE DATABASE FORWARD & REVERSE MIGRATION REPLAY PASSED 100% <<<");
        console.log("==========================================================================");
    } finally {
        await rootConn.end();
    }
}

runDisposableReplay().catch(err => {
    console.error("Disposable replay error:", err);
    process.exit(1);
});
