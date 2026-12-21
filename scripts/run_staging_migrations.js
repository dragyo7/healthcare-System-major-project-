/**
 * scripts/run_staging_migrations.js
 *
 * Explicit, fail-closed migration runner for an isolated synthetic staging database
 * using dedicated migration credentials (separate from the least-privilege runtime DB user).
 *
 * SAFETY INVARIANTS:
 * 1. Requires ALLOW_STAGING_MIGRATIONS=true.
 * 2. Strictly refuses 'rag_healthcare' and any database containing 'prod'.
 * 3. Target DB_NAME must end with '_staging'.
 * 4. Uses MIGRATION_DB_USER / MIGRATION_DB_PASSWORD (never falls back to silent defaults).
 * 5. Tracks applied migrations with SHA-256 checksums and MySQL advisory lock.
 */

const fs = require("fs");
const path = require("path");
const crypto = require("crypto");
const mysql = require(path.join(__dirname, "../Portal Major P/Bhumi/Doctor portal/backend/node_modules/mysql2/promise"));

function validateStagingTarget(targetDb) {
    if (process.env.ALLOW_STAGING_MIGRATIONS !== "true") {
        throw new Error("STAGING MIGRATION REFUSAL: Set ALLOW_STAGING_MIGRATIONS=true explicitly.");
    }
    if (!targetDb || typeof targetDb !== "string" || !targetDb.trim()) {
        throw new Error("STAGING MIGRATION REFUSAL: DB_NAME is required.");
    }
    const normalized = targetDb.trim().toLowerCase();
    if (normalized === "rag_healthcare" || normalized.includes("prod")) {
        throw new Error(`STAGING MIGRATION REFUSAL: Refusing protected database '${targetDb}'.`);
    }
    if (!normalized.endsWith("_staging")) {
        throw new Error(`STAGING MIGRATION REFUSAL: Target database '${targetDb}' must end with '_staging'.`);
    }
    return normalized;
}

async function main() {
    const isStatus = process.argv.includes("--status");
    const targetDb = validateStagingTarget(process.env.DB_NAME);
    const dbUser = (process.env.MIGRATION_DB_USER || "").trim();
    const dbPassword = process.env.MIGRATION_DB_PASSWORD;

    if (!dbUser || dbPassword === undefined) {
        throw new Error("STAGING MIGRATION REFUSAL: MIGRATION_DB_USER and MIGRATION_DB_PASSWORD are required (separate from runtime app user).");
    }

    const migrationsDir = path.resolve(__dirname, "../migrations");
    const files = fs.readdirSync(migrationsDir)
        .filter((f) => /^\d{3}_[a-z0-9_]+\.sql$/i.test(f) && !f.toLowerCase().includes("rollback"))
        .sort();

    const pool = mysql.createPool({
        host: process.env.DB_HOST || "127.0.0.1",
        port: Number(process.env.DB_PORT) || 3306,
        user: dbUser,
        password: dbPassword,
        database: targetDb,
        multipleStatements: true,
        // mysql2 >= 3.26 fetches MySQL's RSA key only on opt-in; safe over loopback (no network path), remote needs TLS
        allowPublicKeyRetrieval: ["localhost", "127.0.0.1", "::1"].includes(process.env.DB_HOST || "127.0.0.1")
    });

    let connection;
    let lockAcquired = false;
    try {
        connection = await pool.getConnection();
        const [lockRes] = await connection.query("SELECT GET_LOCK('cdss_staging_migration_lock', 10) AS lock_acquired");
        if (!lockRes[0] || lockRes[0].lock_acquired !== 1) {
            throw new Error("Unable to acquire cdss_staging_migration_lock.");
        }
        lockAcquired = true;

        await connection.query(`
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version VARCHAR(100) PRIMARY KEY,
                checksum VARCHAR(64) NULL,
                applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
        `);

        const [appliedRows] = await connection.query("SELECT version, checksum FROM schema_migrations");
        const appliedMap = new Map(appliedRows.map((r) => [r.version, r.checksum]));

        if (isStatus) {
            for (const file of files) {
                const state = appliedMap.has(file) ? "APPLIED" : "PENDING";
                console.log(`[${state}] ${file}`);
            }
            return;
        }

        for (const file of files) {
            const content = fs.readFileSync(path.join(migrationsDir, file), "utf8");
            const checksum = crypto.createHash("sha256").update(content, "utf8").digest("hex");

            if (appliedMap.has(file)) {
                const prev = appliedMap.get(file);
                if (prev && prev !== checksum) {
                    throw new Error(`Checksum mismatch on already-applied staging migration '${file}'.`);
                }
                console.log(`[SKIP] ${file}`);
                continue;
            }

            console.log(`[APPLY] ${file}`);
            await connection.query(content);
            await connection.execute(
                "INSERT INTO schema_migrations (version, checksum, applied_at) VALUES (?, ?, CURRENT_TIMESTAMP)",
                [file, checksum]
            );
        }

        console.log(`Staging migrations complete for '${targetDb}' (${files.length} files checked).`);
    } finally {
        if (lockAcquired && connection) {
            try { await connection.query("SELECT RELEASE_LOCK('cdss_staging_migration_lock')"); } catch (_) {}
        }
        if (connection) connection.release();
        await pool.end();
    }
}

if (require.main === module) {
    main().catch((err) => {
        console.error("Staging migration failed:", err.message);
        process.exit(1);
    });
}

module.exports = { validateStagingTarget };
