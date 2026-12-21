// Knowledge Management (DEC-089): runs scripts/knowledge_admin.py and keeps the audit log and trusted publishers.
// The Python side does all fetching, checking and publishing with the existing corpus tools; nothing is duplicated here.
const { execFile } = require("child_process");
const fs = require("fs");
const os = require("os");
const path = require("path");
const db = require("../config/db");

const REPO_ROOT = path.resolve(__dirname, "../../../../../..");
const SCRIPT = path.join(REPO_ROOT, "scripts", "knowledge_admin.py");
const DATA_ROOT = process.env.KNOWLEDGE_DATA_ROOT || path.join(REPO_ROOT, "data");
const PUBLISHERS_FILE = path.join(DATA_ROOT, "knowledge_trusted_publishers.json");

// Arguments go as an array (no shell). Long timeout: publishing checks all 40,000 passages.
const runAdmin = (args, timeoutMs = 10 * 60 * 1000) => new Promise((resolve) => {
    execFile(process.env.PYTHON_BIN || "python", [SCRIPT, ...args], {
        cwd: REPO_ROOT, timeout: timeoutMs, maxBuffer: 64 * 1024 * 1024, windowsHide: true,
        env: { ...process.env, PYTHONIOENCODING: "utf-8" }
    }, (error, stdout, stderr) => {
        const line = String(stdout || "").trim().split("\n").pop();
        try {
            resolve(JSON.parse(line));
        } catch (_) {
            console.error("knowledge_admin.py failed:", (stderr || "").slice(-2000));
            resolve({ ok: false, error: error && error.killed ? "timed out" : "the knowledge tool failed; see the server log" });
        }
    });
});

const writeTemp = (name, content) => {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), "cdss-knowledge-"));
    const file = path.join(dir, name);
    fs.writeFileSync(file, content, "utf8");
    return file;
};

const audit = async (actor, action, outcome, { proposalId = null, version = null, details = null } = {}) => {
    await db.execute(
        `INSERT INTO knowledge_audit_log (actor_user_id, actor_label, action, proposal_id, version, outcome, details)
         VALUES (?, ?, ?, ?, ?, ?, ?)`,
        [actor.user_id || null, actor.label, action, proposalId, version, outcome, details ? JSON.stringify(details) : null]
    );
};

const readPublishers = () => {
    try {
        return JSON.parse(fs.readFileSync(PUBLISHERS_FILE, "utf8"));
    } catch (_) {
        return [];
    }
};

const writePublishers = (list) => {
    const tmp = `${PUBLISHERS_FILE}.tmp`;
    fs.writeFileSync(tmp, JSON.stringify(list, null, 1) + "\n", "utf8");
    fs.renameSync(tmp, PUBLISHERS_FILE);
};

// The publisher whose domain serves this https URL, or null. Pages are only fetched from these hosts.
const trustedPublisherFor = (url) => {
    let host;
    try {
        const parsed = new URL(url);
        if (parsed.protocol !== "https:" || parsed.username || parsed.password || parsed.port) return null;
        host = parsed.hostname.toLowerCase();
    } catch (_) {
        return null;
    }
    return readPublishers().find((p) => host === p.domain || host.endsWith(`.${p.domain}`)) || null;
};

module.exports = { runAdmin, writeTemp, audit, readPublishers, writePublishers, trustedPublisherFor };
