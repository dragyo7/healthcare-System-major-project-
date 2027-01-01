/**
 * Back up rag_healthcare, prove the backup restores, then apply migrations 014-017 to it.
 *
 *   node scripts/upgrade_primary_db.js
 *
 * Run by the owner. run_migrations.js refuses the primary database on purpose, so this names the four files it may apply.
 * The login comes from the backend's .env (or DB_* already set) and is never printed.
 * Nothing is changed unless the backup restored with the same row count in every table.
 */
const fs = require("fs");
const path = require("path");
const crypto = require("crypto");
const { spawnSync } = require("child_process");

const root = path.resolve(__dirname, "..");
const backend = path.join(root, "Portal Major P/Bhumi/Doctor portal/backend");
const mysql = require(path.join(backend, "node_modules/mysql2/promise"));
if (process.env.DB_PASSWORD === undefined) {
    require(path.join(backend, "node_modules/dotenv")).config({ path: path.join(backend, ".env"), quiet: true });
}

const DB = "rag_healthcare";
const FILES = [
    "014_create_knowledge_management.sql",
    "015_add_prescription_override_reason.sql",
    "016_add_patient_pregnancy_and_kidney_function.sql",
    "017_add_medicine_stopped_on.sql"
];
const LAST_BEFORE = "013_add_supabase_identity_links.sql";

const stop = (why) => { throw new Error(why); };

const rowCounts = async (c) => {
    const [tables] = await c.query(
        "SELECT table_name AS t FROM information_schema.tables WHERE table_schema = ? AND table_type = 'BASE TABLE'", [DB]);
    const counts = {};
    for (const { t } of tables) counts[t] = (await c.query("SELECT COUNT(*) AS n FROM ??", [t]))[0][0].n;
    return counts;
};

const backupTool = (...args) => {
    const r = spawnSync("python", [path.join(root, "scripts/db_backup.py"), ...args], {
        cwd: root, encoding: "utf8", env: { ...process.env, MYSQL_PWD: process.env.DB_PASSWORD }
    });
    process.stdout.write(r.stdout || "");
    if (r.status !== 0) stop(`backup step failed, nothing was changed:\n${r.stderr || r.error || ""}`);
    return r.stdout;
};

(async () => {
    const host = process.env.DB_HOST || "localhost";
    if (!["localhost", "127.0.0.1", "::1"].includes(host)) stop("the database is not on this computer; refusing");
    if (process.env.DB_NAME && process.env.DB_NAME !== DB) stop(`DB_NAME is '${process.env.DB_NAME}', expected '${DB}'`);
    const c = await mysql.createConnection({
        host, port: Number(process.env.DB_PORT) || 3306, user: process.env.DB_USER, password: process.env.DB_PASSWORD,
        database: DB, multipleStatements: true, allowPublicKeyRetrieval: true
    });
    try {
        const applied = new Set((await c.query("SELECT version FROM schema_migrations"))[0].map(r => r.version));
        if (!applied.has(LAST_BEFORE)) stop(`migration ${LAST_BEFORE} is not recorded, so this database is not at the expected state`);
        const pending = FILES.filter(f => !applied.has(f));
        console.log(`to apply: ${pending.join(", ") || "nothing, already up to date"}`);
        if (!pending.length) return;

        const before = await rowCounts(c);
        const dump = backupTool("backup", "--db", DB).match(/^backup: (.+\.sql) \(/m)?.[1] || stop("no backup file reported");
        backupTool("verify", dump);

        const [[{ hasChecksum }]] = await c.query(
            "SELECT COUNT(*) AS hasChecksum FROM information_schema.columns WHERE table_schema = ? AND table_name = 'schema_migrations' AND column_name = 'checksum'", [DB]);
        for (const file of pending) {
            const sql = fs.readFileSync(path.join(root, "migrations", file), "utf8");
            await c.query(sql);
            const checksum = crypto.createHash("sha256").update(sql, "utf8").digest("hex");
            await (hasChecksum
                ? c.query("INSERT INTO schema_migrations (version, checksum) VALUES (?, ?)", [file, checksum])
                : c.query("INSERT INTO schema_migrations (version) VALUES (?)", [file]));
            console.log(`applied: ${file}`);
        }

        const after = await rowCounts(c);
        const changed = Object.keys(before).filter(t => t !== "schema_migrations" && before[t] !== after[t]);
        if (changed.length) stop(`row counts changed in ${changed.join(", ")}; the backup is ${dump}`);
        console.log(`DONE: ${pending.length} migrations applied, rows unchanged in all ${Object.keys(before).length - 1} existing tables. Backup: ${dump}`);
    } finally {
        await c.end();
    }
})().catch((e) => { console.error(`STOPPED: ${e.message}`); process.exit(1); });
