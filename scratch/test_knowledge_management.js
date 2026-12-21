// Knowledge Management permissions and workflow (DEC-089), against the test backend.
// Needs: backend on TEST_EXPRESS_PORT (5001) started with OPERATOR_SECRET and KNOWLEDGE_DATA_ROOT pointing at a COPY
// of the knowledge data (publishing writes there), the test database with migration 014.
//   OPERATOR_SECRET=... node scratch/test_knowledge_management.js
const BASE = `http://127.0.0.1:${process.env.TEST_EXPRESS_PORT || 5001}/api`;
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
    const email = `${name}.${stamp}@example.test`, password = "KnowTest#2026";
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
    const pendingPharm = await call("POST", "/auth/pharmacist/signup", { body: { full_name: "Pending Pharm", email: `pend.${stamp}@example.test`, password: "KnowTest#2026", terms_accepted: true } });
    expect("pharmacist signup gives no token", { status: pendingPharm.data.token === null ? 201 : 500, data: pendingPharm.data }, 201);
    expect("pending pharmacist cannot log in", await call("POST", "/auth/pharmacist/login", { body: { email: `pend.${stamp}@example.test`, password: "KnowTest#2026" } }), 403);
    const patient = await call("POST", "/auth/patient/signup", { body: { full_name: "KM Patient", email: `kmpat.${stamp}@example.test`, password: "KnowTest#2026", confirm_password: "KnowTest#2026", terms_accepted: true } });

    // Access without grants, and from accounts that may not have any
    expect("no token -> 401", await call("GET", "/knowledge/me"), 401);
    expect("patient -> 403", await call("GET", "/knowledge/me", { token: patient.data.token }), 403);
    const meNone = await call("GET", "/knowledge/me", { token: author.token });
    check("staff without grants has no permissions", meNone.status === 200 && meNone.data.permissions.length === 0);
    expect("no grant -> stats 403", await call("GET", "/knowledge/stats", { token: author.token }), 403);
    expect("pharmacist reaches no patient records", await call("GET", "/doctor/patients", { token: pharmacist.token }), 403);
    expect("pharmacist is not a receptionist", await call("GET", "/receptionist/patients", { token: pharmacist.token }), 403);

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
    expect("author cannot approve own", await call("POST", `/knowledge/proposals/${id}/approve`, { token: author.token, body: { note: "Looks right to me, I wrote it." } }), 403);
    expect("pharmacist cannot approve clinical", await call("POST", `/knowledge/proposals/${id}/approve`, { token: pharmacist.token, body: { note: "Checked against the CDC page." } }), 403);
    expect("publish before approval -> 409", await call("POST", "/knowledge/publish", { token: publisher.token, body: { proposal_ids: [id] } }), 409);
    expect("approval needs a note", await call("POST", `/knowledge/proposals/${id}/approve`, { token: reviewer.token, body: { note: "ok" } }), 400);
    expect("reviewer approves", await call("POST", `/knowledge/proposals/${id}/approve`, { token: reviewer.token, body: { note: "Checked wording and dates against the CDC page." } }), 200);
    expect("author cannot publish own", await call("POST", "/knowledge/publish", { token: author.token, body: { proposal_ids: [id] } }), 403);
    expect("reviewer without publish permission -> 403", await call("POST", "/knowledge/publish", { token: reviewer.token, body: { proposal_ids: [id] } }), 403);
    const pub1 = await call("POST", "/knowledge/publish", { token: publisher.token, body: { proposal_ids: [id] } });
    expect("publisher publishes", pub1, 200);
    check("publication rebuilt the passages", pub1.data && pub1.data.rebuilt_passages === true);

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

    // Audit and revocation
    const auditLog = await call("GET", "/knowledge/audit", { token: author.token });
    const actions = new Set(auditLog.data.map((a) => `${a.action}:${a.outcome}`));
    for (const a of ["create_proposal:success", "submit:success", "approve:success", "approve:refused", "publish:success", "publish:refused", "emergency_rollback:success", "grant:success"]) {
        check(`audit has ${a}`, actions.has(a));
    }
    const grants = await call("GET", "/knowledge/grants", { operator: OP });
    const g = grants.data.find((x) => x.user_id === publisher.userId && x.permission === "knowledge.publish" && !x.revoked_at);
    expect("revoke", await call("POST", `/knowledge/grants/${g.grant_id}/revoke`, { operator: OP }), 200);
    expect("revoked permission refused at once", await call("POST", "/knowledge/publish", { token: publisher.token, body: { proposal_ids: [aid] } }), 403);

    console.log(`\n${passed} passed, ${failed} failed`);
    process.exit(failed ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
