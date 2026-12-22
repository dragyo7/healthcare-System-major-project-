// Knowledge Management permissions and workflow (DEC-089), against the test backend.
// Needs: backend on TEST_EXPRESS_PORT (5001) started with OPERATOR_SECRET and KNOWLEDGE_DATA_ROOT pointing at a COPY
// of the knowledge data (publishing writes there), the test database with migration 014.
//   OPERATOR_SECRET=... node scratch/test_knowledge_management.js
const fs = require("fs");
const path = require("path");
const { execFile } = require("child_process");
const execFileP = require("util").promisify(execFile);
const BASE = `http://127.0.0.1:${process.env.TEST_EXPRESS_PORT || 5001}/api`;
const ROOT = path.resolve(__dirname, "..");
const BACKEND = path.join(ROOT, "Portal Major P/Bhumi/Doctor portal/backend/src");
// The data copy the test backend publishes to. Tests that write to it directly run only when it is set and is not the
// repository's own data folder.
const DATA_ROOT = process.env.KNOWLEDGE_DATA_ROOT && path.resolve(process.env.KNOWLEDGE_DATA_ROOT);
const SCRATCH_DATA = DATA_ROOT && !DATA_ROOT.startsWith(path.join(ROOT, "data")) ? DATA_ROOT : null;
const OP = process.env.OPERATOR_SECRET;
const stamp = Date.now();
// A topic, page and alias new to every run, so a second run against the same data copy still adds content
const NAME = "Kt" + stamp.toString(36).replace(/[0-9]/g, (d) => "abcdefghij"[d]);
let passed = 0, failed = 0;

const call = async (method, path, { token, body, operator } = {}) => {
    const headers = { "Content-Type": "application/json" };
    if (token) headers.Authorization = `Bearer ${token}`;
    if (operator) headers["x-operator-secret"] = operator;
    const res = await fetch(BASE + path, { method, headers, body: body ? JSON.stringify(body) : undefined });
    let data = null;
    try { data = await res.json(); } catch (_) {}
    return { status: res.status, data };
};
const check = (name, ok, extra = "") => {
    if (ok) { passed++; console.log(`  PASS ${name}`); } else { failed++; console.log(`  FAIL ${name} ${extra}`); }
};
const expect = (name, r, status) => check(name, r.status === status, `(got ${r.status}: ${JSON.stringify(r.data).slice(0, 200)})`);

const PAGE = `<!DOCTYPE html><html><head><meta property="og:title" content="${NAME} Fever"><meta name="cdc:last_updated" content="2026-01-01"></head>
<body><main><h2>Clinical features</h2><p>${NAME} fever causes a high temperature and a spotted rash on the legs.</p>
<h2>Treatment</h2><p>${NAME} fever is treated with rest and fluids under medical supervision.</p></main></body></html>`;

const staff = async (kind, name) => {
    const email = `${name}.${stamp}@example.test`, password = "KnowTest#2026-phrase";
    const body = { full_name: `${name} ${stamp}`, email, password, terms_accepted: true };
    const s = await call("POST", `/auth/${kind}/signup`, { body });
    const userId = (s.data[kind] || s.data.user || s.data.doctor || {}).user_id;
    const a = await call("PATCH", `/auth/staff/${userId}/approval`, { operator: OP, body: { status: "approved" } });
    if (a.status !== 200) throw new Error(`approval failed for ${kind}: ${a.status} ${JSON.stringify(a.data)}`);
    const l = await call("POST", `/auth/${kind}/login`, { body: { email, password } });
    if (!l.data || !l.data.token) throw new Error(`login failed for ${kind}: ${l.status} ${JSON.stringify(l.data)}`);
    return { token: l.data.token, userId };
};
const grant = (user_id, permission, extra = {}) => call("POST", "/knowledge/grants", { operator: OP, body: { user_id, permission, ...extra } });

(async () => {
    if (!OP) throw new Error("set OPERATOR_SECRET to the backend's value");
    console.log("Knowledge Management permissions and workflow");
    const author = await staff("doctor", "kmauthor");
    const reviewer = await staff("doctor", "kmreviewer");
    const pharmacist = await staff("pharmacist", "kmpharm");
    const publisher = await staff("doctor", "kmpublisher");
    const pendingPharm = await call("POST", "/auth/pharmacist/signup", { body: { full_name: "Pending Pharm", email: `pend.${stamp}@example.test`, password: "KnowTest#2026-phrase", terms_accepted: true } });
    expect("pharmacist signup gives no token", { status: pendingPharm.data.token === null ? 201 : 500, data: pendingPharm.data }, 201);
    expect("pending pharmacist cannot log in", await call("POST", "/auth/pharmacist/login", { body: { email: `pend.${stamp}@example.test`, password: "KnowTest#2026-phrase" } }), 403);
    const patient = await call("POST", "/auth/patient/signup", { body: { full_name: "KM Patient", email: `kmpat.${stamp}@example.test`, password: "KnowTest#2026-phrase", confirm_password: "KnowTest#2026", terms_accepted: true } });

    // Access without grants, and from accounts that may not have any
    expect("no token -> 401", await call("GET", "/knowledge/me"), 401);
    expect("patient -> 403", await call("GET", "/knowledge/me", { token: patient.data.token }), 403);
    const meNone = await call("GET", "/knowledge/me", { token: author.token });
    check("staff without grants has no permissions", meNone.status === 200 && meNone.data.permissions.length === 0);
    expect("no grant -> stats 403", await call("GET", "/knowledge/stats", { token: author.token }), 403);
    // Every doctor, patient and receptionist route, read from the route files, refuses a pharmacist
    const ehrRoutes = [];
    for (const [file, base] of [["doctorRoutes.js", "/doctor"], ["patientRoutes.js", "/patient"], ["receptionistRoutes.js", "/receptionist"]]) {
        const text = fs.readFileSync(path.join(BACKEND, "routes", file), "utf8");
        for (const m of text.matchAll(/router\.(get|post|put|patch|delete)\(\s*"([^"]+)"/g)) ehrRoutes.push([m[1].toUpperCase(), base + m[2].replace(/:[A-Za-z]+/g, "1")]);
    }
    const leaks = [];
    for (const [method, route] of ehrRoutes) {
        const r = await call(method, route, { token: pharmacist.token, body: method === "GET" ? undefined : {} });
        if (r.status !== 401 && r.status !== 403) leaks.push(`${method} ${route} -> ${r.status}`);
    }
    check(`pharmacist refused on all ${ehrRoutes.length} EHR routes`, ehrRoutes.length >= 30 && !leaks.length, leaks.join("; "));
    expect("pharmacist cannot approve staff accounts", await call("PATCH", `/auth/staff/${author.userId}/approval`, { token: pharmacist.token, body: { status: "revoked" } }), 403);
    expect("pharmacist cannot provision a receptionist", await call("POST", "/auth/receptionist/provision", { token: pharmacist.token, body: {} }), 403);
    expect("pharmacist cannot grant knowledge permissions", await call("POST", "/knowledge/grants", { token: pharmacist.token, body: { user_id: pharmacist.userId, permission: "knowledge.publish" } }), 403);

    // Grants: operator only, qualification and scope enforced
    expect("grant without operator secret -> 403", await call("POST", "/knowledge/grants", { token: author.token, body: { user_id: author.userId, permission: "knowledge.contribute" } }), 403);
    expect("clinical review to a pharmacist -> 400", await grant(pharmacist.userId, "knowledge.review", { review_scope: "clinical", qualification: "B.Pharm" }), 400);
    expect("review without qualification -> 400", await grant(reviewer.userId, "knowledge.review", { review_scope: "clinical" }), 400);
    expect("grant to a patient -> 400", await grant(patient.data.user ? patient.data.user.user_id : 0, "knowledge.contribute"), 400);
    for (const [u, p, extra] of [[author, "knowledge.contribute"], [author, "knowledge.review", { review_scope: "clinical", qualification: "MBBS, test reg 1" }],
        [author, "knowledge.publish"], [reviewer, "knowledge.review", { review_scope: "clinical", qualification: "MD, test reg 2" }],
        [pharmacist, "knowledge.review", { review_scope: "pharmaceutical", qualification: "B.Pharm, test reg 3" }],
        [publisher, "knowledge.publish"], [publisher, "knowledge.rollback"], [publisher, "knowledge.manage_sources"]]) {
        expect(`grant ${p}`, await grant(u.userId, p, extra || {}), 201);
    }

    // Draft -> submit -> review
    expect("untrusted URL refused", await call("POST", "/knowledge/proposals", { token: author.token, body: { kind: "source", url: "https://example.org/x", topic: `${NAME} Fever`, html: PAGE } }), 400);
    expect("http URL refused", await call("POST", "/knowledge/proposals", { token: author.token, body: { kind: "source", url: "http://www.cdc.gov/x", topic: `${NAME} Fever`, html: PAGE } }), 400);
    expect("reviewer cannot create (no contribute)", await call("POST", "/knowledge/proposals", { token: reviewer.token, body: { kind: "source", url: `https://www.cdc.gov/${NAME.toLowerCase()}`, topic: `${NAME} Fever`, html: PAGE } }), 403);
    const src = await call("POST", "/knowledge/proposals", { token: author.token, body: { kind: "source", url: `https://www.cdc.gov/${NAME.toLowerCase()}/index.html`, topic: `${NAME} Fever`, also_called: NAME, html: PAGE } });
    expect("source draft created", src, 201);
    check("draft validates, licence from the trusted publisher", src.data.validation && src.data.validation.valid && src.data.draft_summary.license.startsWith("Public domain"), JSON.stringify(src.data.validation));
    const id = src.data.proposal_id;
    expect("approve before submit -> 409", await call("POST", `/knowledge/proposals/${id}/approve`, { token: reviewer.token, body: { note: "Checked against the CDC page." } }), 409);
    expect("someone else cannot submit", await call("POST", `/knowledge/proposals/${id}/submit`, { token: publisher.token }), 403);
    expect("author submits", await call("POST", `/knowledge/proposals/${id}/submit`, { token: author.token }), 200);
    expect("repeated submission -> 409", await call("POST", `/knowledge/proposals/${id}/submit`, { token: author.token }), 409);
    expect("author cannot approve own", await call("POST", `/knowledge/proposals/${id}/approve`, { token: author.token, body: { note: "Looks right to me, I wrote it." } }), 403);
    expect("pharmacist cannot approve clinical", await call("POST", `/knowledge/proposals/${id}/approve`, { token: pharmacist.token, body: { note: "Checked against the CDC page." } }), 403);
    expect("publish before approval -> 409", await call("POST", "/knowledge/publish", { token: publisher.token, body: { proposal_ids: [id] } }), 409);
    expect("approval needs a note", await call("POST", `/knowledge/proposals/${id}/approve`, { token: reviewer.token, body: { note: "ok" } }), 400);
    expect("reviewer approves", await call("POST", `/knowledge/proposals/${id}/approve`, { token: reviewer.token, body: { note: "Checked wording and dates against the CDC page." } }), 200);
    expect("author cannot publish own", await call("POST", "/knowledge/publish", { token: author.token, body: { proposal_ids: [id] } }), 403);
    expect("reviewer without publish permission -> 403", await call("POST", "/knowledge/publish", { token: reviewer.token, body: { proposal_ids: [id] } }), 403);
    expect("grant the reviewer publish too", await grant(reviewer.userId, "knowledge.publish"), 201);
    expect("the reviewer who approved cannot publish it", await call("POST", "/knowledge/publish", { token: reviewer.token, body: { proposal_ids: [id] } }), 403);
    const pub1 = await call("POST", "/knowledge/publish", { token: publisher.token, body: { proposal_ids: [id] } });
    expect("publisher publishes", pub1, 200);
    check("publication rebuilt the passages", pub1.data && pub1.data.rebuilt_passages === true);
    const done = (await call("GET", `/knowledge/proposals/${id}`, { token: author.token })).data;
    check("contributor, reviewer and publisher recorded separately with their own times",
        done.created_by === author.userId && done.reviewed_by === reviewer.userId && done.published_by === publisher.userId
        && done.created_at && done.submitted_at && done.reviewed_at && done.published_at, JSON.stringify(done).slice(0, 300));

    // Medicine other names: pharmaceutical scope
    const alias = await call("POST", "/knowledge/proposals", { token: author.token, body: { kind: "medicine_alias", medicine: "Acetaminophen", aliases: `${NAME}amol` } });
    expect("alias draft created", alias, 201);
    const aid = alias.data.proposal_id;
    const known = await call("POST", "/knowledge/proposals", { token: author.token, body: { kind: "medicine_alias", medicine: "Acetaminophen", aliases: "paracetamol" } });
    check("a name already known fails validation", known.status === 201 && known.data.validation.valid === false);
    expect("an invalid draft cannot be submitted", await call("POST", `/knowledge/proposals/${known.data.proposal_id}/submit`, { token: author.token }), 422);
    expect("author submits alias", await call("POST", `/knowledge/proposals/${aid}/submit`, { token: author.token }), 200);
    expect("doctor cannot approve pharmaceutical", await call("POST", `/knowledge/proposals/${aid}/approve`, { token: reviewer.token, body: { note: "Brand name checked in CIMS." } }), 403);
    expect("pharmacist approves alias", await call("POST", `/knowledge/proposals/${aid}/approve`, { token: pharmacist.token, body: { note: "Brand of paracetamol, checked in the CDSCO list." } }), 200);
    const pub2 = await call("POST", "/knowledge/publish", { token: publisher.token, body: { proposal_ids: [aid] } });
    expect("alias published", pub2, 200);
    check("alias-only release does not rebuild passages", pub2.data && pub2.data.rebuilt_passages === false);

    // Rollback and emergency correction
    const v = pub2.data.version;
    expect("rollback without permission -> 403", await call("POST", `/knowledge/versions/${v - 1}/rollback`, { token: author.token, body: { reason: "Wrong brand name added" } }), 403);
    expect("emergency rollback needs a full reason", await call("POST", `/knowledge/versions/${v - 1}/rollback`, { token: publisher.token, body: { reason: "wrong", emergency: true } }), 400);
    const rb = await call("POST", `/knowledge/versions/${v - 1}/rollback`, { token: publisher.token, body: { reason: "Brand name maps to the wrong product in this clinic", emergency: true } });
    expect("emergency rollback", rb, 200);
    const [s1, s2] = await Promise.all([call("GET", `/knowledge/proposals/${id}`, { token: author.token }), call("GET", `/knowledge/proposals/${aid}`, { token: author.token })]);
    check("source still published, alias rolled back", s1.data.status === "published" && s2.data.status === "rolled_back", `${s1.data.status} ${s2.data.status}`);
    const versions = await call("GET", "/knowledge/versions", { token: author.token });
    check("versions recorded with emergency flag", versions.data[0].action === "emergency_rollback" && versions.data.some((x) => x.action === "baseline"));
    check("rollback restored exactly the target's inputs", versions.data[0].inputs_sha256 === versions.data.find((x) => x.version === v - 1).inputs_sha256);
    const back = await call("POST", `/knowledge/versions/${v}/rollback`, { token: publisher.token, body: { reason: "Undo the emergency correction" } });
    check("rollback cannot bring back content an emergency correction removed", back.status === 409 && back.data.message.includes(String(aid)), JSON.stringify(back.data));

    // Concurrency: three publications at once (two of the same proposal); one release runs, the others are refused
    const approved = async (suffix) => {
        const n = `${NAME}${suffix}`;
        const page = PAGE.split(NAME).join(n);
        const c = await call("POST", "/knowledge/proposals", { token: author.token, body: { kind: "source", url: `https://www.cdc.gov/${n.toLowerCase()}/index.html`, topic: `${n} Fever`, html: page } });
        await call("POST", `/knowledge/proposals/${c.data.proposal_id}/submit`, { token: author.token });
        await call("POST", `/knowledge/proposals/${c.data.proposal_id}/approve`, { token: reviewer.token, body: { note: "Checked wording against the page." } });
        return c.data.proposal_id;
    };
    const [b, c, w] = [await approved("b"), await approved("c"), await approved("w")];
    const before = (await call("GET", "/knowledge/versions", { token: author.token })).data[0].version;
    const race = await Promise.all([b, b, c].map((x) => call("POST", "/knowledge/publish", { token: publisher.token, body: { proposal_ids: [x] } })));
    const codes = race.map((r) => r.status).sort();
    check("concurrent publications: exactly one runs, the others get 409", codes.join(",") === "200,409,409", codes.join(","));
    for (const x of [b, c]) {
        const st = (await call("GET", `/knowledge/proposals/${x}`, { token: author.token })).data.status;
        if (st === "approved") expect(`publish ${x} after the race`, await call("POST", "/knowledge/publish", { token: publisher.token, body: { proposal_ids: [x] } }), 200);
    }
    expect("an already published proposal is not published again", await call("POST", "/knowledge/publish", { token: publisher.token, body: { proposal_ids: [b] } }), 409);
    const after = (await call("GET", "/knowledge/versions", { token: author.token })).data.map((x) => x.version);
    check("versions are consecutive, none duplicated", after[0] === before + 2 && new Set(after).size === after.length, after.slice(0, 4).join(","));
    expect("author withdraws an approved proposal", await call("POST", `/knowledge/proposals/${w}/withdraw`, { token: author.token }), 200);
    expect("withdrawn content cannot be published", await call("POST", "/knowledge/publish", { token: publisher.token, body: { proposal_ids: [w] } }), 409);

    if (SCRATCH_DATA) {
        // The server stops after a release finished on disk but before it was recorded: the next release records it
        const e = await approved("e");
        const ep = (await call("GET", `/knowledge/proposals/${e}`, { token: author.token })).data;
        const next = after[0] + 1;
        const changes = path.join(SCRATCH_DATA, `changes-${stamp}.json`);
        fs.writeFileSync(changes, JSON.stringify([{ proposal_id: String(e), kind: "source", ...ep.payload }]));
        // async, so the HTTP client keeps noticing closed keep-alive sockets while Python runs
        const py = await execFileP(process.env.PYTHON_BIN || "python", [path.join(ROOT, "scripts/knowledge_admin.py"), "publish", "--version", String(next),
            "--changes", changes, "--performed-by", String(publisher.userId)], { cwd: ROOT, env: { ...process.env, KNOWLEDGE_DATA_ROOT: SCRATCH_DATA }, encoding: "utf8" }).catch((e) => e);
        fs.rmSync(changes, { force: true });
        check("release finished on disk only", JSON.parse(py.stdout.trim().split("\n").pop()).ok === true, py.stdout + py.stderr);
        expect("next release records it first, then refuses the already published proposal", await call("POST", "/knowledge/publish", { token: publisher.token, body: { proposal_ids: [e] } }), 409);
        const rec = (await call("GET", "/knowledge/versions", { token: author.token })).data[0];
        const eNow = (await call("GET", `/knowledge/proposals/${e}`, { token: author.token })).data;
        check("unrecorded release recorded from release.json", rec.version === next && rec.proposal_ids.includes(e) && eNow.status === "published" && eNow.published_by === publisher.userId,
            `${rec.version} ${JSON.stringify(rec.proposal_ids)} ${eNow.status}`);

        // A published file changed outside the module blocks releases until resolved
        const names = path.join(SCRATCH_DATA, "corpus_drug_names.txt");
        const original = fs.readFileSync(names);
        fs.appendFileSync(names, "\nAcetaminophen = Outsidecliname\n");
        const blocked = await call("POST", `/knowledge/versions/${v - 1}/rollback`, { token: publisher.token, body: { reason: "Should be blocked by the outside change" } });
        fs.writeFileSync(names, original);
        check("files changed outside the module block releases", blocked.status === 409 && blocked.data.message.includes("outside"), JSON.stringify(blocked.data));
    } else {
        console.log("  SKIP disk-level checks: KNOWLEDGE_DATA_ROOT (a scratch copy) is not set for this run");
    }
    expect("wrong operator secret refused", await call("GET", "/knowledge/grants", { operator: "x".repeat(64) }), 403);

    // Audit and revocation
    const auditLog = await call("GET", "/knowledge/audit", { token: author.token });
    const actions = new Set(auditLog.data.map((a) => `${a.action}:${a.outcome}`));
    for (const a of ["create_proposal:success", "submit:success", "approve:success", "approve:refused", "publish:success", "publish:refused", "emergency_rollback:success", "grant:success", "rollback:refused"]) {
        check(`audit has ${a}`, actions.has(a));
    }
    check("refused operator attempt audited", auditLog.data.some((a) => a.actor_label.startsWith("operator@") && a.outcome === "refused"));
    const grants = await call("GET", "/knowledge/grants", { operator: OP });
    const g = grants.data.find((x) => x.user_id === publisher.userId && x.permission === "knowledge.publish" && !x.revoked_at);
    expect("revoke", await call("POST", `/knowledge/grants/${g.grant_id}/revoke`, { operator: OP }), 200);
    expect("revoked permission refused at once", await call("POST", "/knowledge/publish", { token: publisher.token, body: { proposal_ids: [aid] } }), 403);

    console.log(`\n${passed} passed, ${failed} failed`);
    process.exit(failed ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
