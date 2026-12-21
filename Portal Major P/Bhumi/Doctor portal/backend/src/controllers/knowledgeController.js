// Knowledge Management (DEC-089): draft -> submit -> review -> publish, versions, rollback, audit.
// Separation of duties: three different people. The author never approves or publishes their own proposal; a reviewer
// approves only in the scope they were granted and never publishes what they approved; nothing is published without
// an approval. Releases run one at a time under a database lock (DEC-090).
const fs = require("fs");
const path = require("path");
const db = require("../config/db");
const { runAdmin, writeTemp, audit, readPublishers, writePublishers, trustedPublisherFor } = require("../services/knowledgeService");

const PERMISSIONS = ["knowledge.contribute", "knowledge.review", "knowledge.publish", "knowledge.manage_sources", "knowledge.rollback"];
const SCOPE_OF = { source: "clinical", medicine_alias: "pharmaceutical" };
// Clinical knowledge is reviewed by doctors, medicine knowledge by pharmacists.
const SCOPE_ROLE = { clinical: "doctor", pharmaceutical: "pharmacist" };

const fail = async (req, res, status, message, action, proposalId = null) => {
    await audit(req.knowledgeUser, action, "refused", { proposalId, details: { reason: message } }).catch(() => {});
    return res.status(status).json({ message });
};

const parseJson = (v) => (typeof v === "string" ? JSON.parse(v) : v);
const proposalRow = (p) => ({ ...p, payload: parseJson(p.payload), draft_summary: parseJson(p.draft_summary), validation: parseJson(p.validation) });

const getProposal = async (id) => {
    const [rows] = await db.execute(
        `SELECT p.*, a.full_name AS author_name, r.full_name AS reviewer_name, b.full_name AS publisher_name
         FROM knowledge_proposals p JOIN users a ON a.user_id = p.created_by
         LEFT JOIN users r ON r.user_id = p.reviewed_by LEFT JOIN users b ON b.user_id = p.published_by
         WHERE p.proposal_id = ?`, [Number(id) || 0]);
    return rows[0] ? proposalRow(rows[0]) : null;
};

// Moves a proposal from one state to the next only if it is still in the expected state (no race between two users).
const transition = async (id, from, sets, params) => {
    const [r] = await db.execute(
        `UPDATE knowledge_proposals SET ${sets} WHERE proposal_id = ? AND status IN (${from.map(() => "?").join(",")})`,
        [...params, id, ...from]);
    return r.affectedRows === 1;
};

const splitNames = (v) => (Array.isArray(v) ? v : String(v || "").split(";")).map((s) => String(s).trim()).filter(Boolean);

// Fetches (or reads the uploaded page) into data/knowledge_drafts/<id> and validates it. Never touches published files.
const buildDraft = async (id, body) => {
    if (body.kind === "medicine_alias") {
        const validation = await runAdmin(["validate-alias", "--medicine", String(body.medicine || ""), "--aliases", splitNames(body.aliases).join(";")]);
        if (!validation.ok) return { error: validation.error };
        return { payload: { medicine: validation.medicine || body.medicine, aliases: validation.aliases },
            title: `Other names for ${validation.medicine || body.medicine}: ${validation.aliases.join(", ")}`, summary: null, validation };
    }
    const publisher = trustedPublisherFor(body.url);
    let htmlFile = "";
    if (body.html) {
        if (typeof body.html !== "string" || !/^\s*(<!doctype html|<html)/i.test(body.html)) return { error: "the uploaded file is not a saved HTML page" };
        htmlFile = writeTemp("page.html", body.html);
    }
    try {
        const args = ["draft-source", "--id", String(id), "--url", String(body.url), "--topic", String(body.topic || "").trim(),
            "--also", splitNames(body.also_called).join(";"), "--publisher", publisher.publisher, "--license", publisher.license];
        if (htmlFile) args.push("--html", htmlFile);
        const summary = await runAdmin(args);
        if (!summary.ok) return { error: summary.error };
        const validation = await runAdmin(["validate-source", "--id", String(id)]);
        if (!validation.ok) return { error: validation.error };
        return { payload: { url: body.url, topic: summary.topic, also_called: summary.also_called, uploaded_page: Boolean(htmlFile) },
            title: summary.topic, summary, validation };
    } finally {
        if (htmlFile) fs.rmSync(path.dirname(htmlFile), { recursive: true, force: true });
    }
};

const checkDraftRequest = (body) => {
    if (body.kind === "medicine_alias") return body.medicine && splitNames(body.aliases).length ? null : "medicine and other names are required";
    if (body.kind !== "source") return "kind must be source or medicine_alias";
    if (!body.url || !String(body.topic || "").trim()) return "url and topic are required";
    if (!trustedPublisherFor(body.url)) return "the URL must be https on a trusted publisher's domain (see trusted publishers)";
    return null;
};

const me = async (req, res) => res.json({ ...req.knowledgeUser });

const stats = async (req, res) => {
    const corpus = await runAdmin(["stats"], 60 * 1000);
    if (!corpus.ok) return res.status(500).json({ message: corpus.error });
    const [counts] = await db.execute("SELECT status, COUNT(*) AS n FROM knowledge_proposals GROUP BY status");
    const [published] = await db.execute(
        `SELECT title, kind, published_version, proposal_id FROM knowledge_proposals
         WHERE status = 'published' ORDER BY published_version DESC`);
    const [latest] = await db.execute("SELECT * FROM knowledge_versions ORDER BY version DESC LIMIT 1");
    const viaModule = new Map(published.filter((p) => p.kind === "source").map((p) => [p.title.toLowerCase(), p]));
    const sources = corpus.sources.map((s) => {
        const p = viaModule.get(s.topic.toLowerCase());
        return { ...s, published_through: p ? `version ${p.published_version} (proposal ${p.proposal_id})` : "command line (before the module, or outside it)" };
    });
    res.json({ corpus: { ...corpus, sources }, proposals: Object.fromEntries(counts.map((c) => [c.status, c.n])), latest_version: latest[0] || null });
};

const listProposals = async (req, res) => {
    const [rows] = await db.execute(
        `SELECT p.proposal_id, p.kind, p.review_scope, p.title, p.status, p.created_by, a.full_name AS author_name,
                r.full_name AS reviewer_name, p.published_version, p.created_at, p.updated_at,
                JSON_EXTRACT(p.validation, '$.valid') AS valid
         FROM knowledge_proposals p JOIN users a ON a.user_id = p.created_by LEFT JOIN users r ON r.user_id = p.reviewed_by
         ORDER BY p.updated_at DESC, p.proposal_id DESC LIMIT 200`);
    res.json(rows);
};

const getOne = async (req, res) => {
    const p = await getProposal(req.params.id);
    if (!p) return res.status(404).json({ message: "Proposal not found" });
    let draft = null;
    if (p.kind === "source" && p.status !== "withdrawn") {
        const shown = await runAdmin(["show", "--id", String(p.proposal_id)], 60 * 1000);
        draft = shown.ok ? shown : null;
    }
    res.json({ ...p, draft });
};

const create = async (req, res) => {
    const problem = checkDraftRequest(req.body);
    if (problem) return fail(req, res, 400, problem, "create_proposal");
    const kind = req.body.kind;
    const [r] = await db.execute(
        `INSERT INTO knowledge_proposals (kind, review_scope, title, payload, created_by) VALUES (?, ?, ?, ?, ?)`,
        [kind, SCOPE_OF[kind], String(req.body.topic || req.body.medicine).slice(0, 255), JSON.stringify(req.body.kind === "source"
            ? { url: req.body.url, topic: req.body.topic } : { medicine: req.body.medicine }), req.knowledgeUser.user_id]);
    const id = r.insertId;
    const built = await buildDraft(id, req.body);
    if (built.error) {
        await db.execute("UPDATE knowledge_proposals SET status = 'withdrawn', validation = ? WHERE proposal_id = ?",
            [JSON.stringify({ valid: false, errors: [built.error], warnings: [] }), id]);
        await audit(req.knowledgeUser, "create_proposal", "failed", { proposalId: id, details: { error: built.error } });
        return res.status(422).json({ message: built.error, proposal_id: id });
    }
    await db.execute("UPDATE knowledge_proposals SET title = ?, payload = ?, draft_summary = ?, validation = ? WHERE proposal_id = ?",
        [built.title.slice(0, 255), JSON.stringify(built.payload), built.summary ? JSON.stringify(built.summary) : null, JSON.stringify(built.validation), id]);
    await audit(req.knowledgeUser, "create_proposal", "success", { proposalId: id, details: { kind, title: built.title, valid: built.validation.valid } });
    res.status(201).json(await getProposal(id));
};

const authorOnly = async (req, res, action) => {
    const p = await getProposal(req.params.id);
    if (!p) { res.status(404).json({ message: "Proposal not found" }); return null; }
    if (p.created_by !== req.knowledgeUser.user_id) { await fail(req, res, 403, "Only the author can do this", action, p.proposal_id); return null; }
    return p;
};

const redraft = async (req, res) => {
    const p = await authorOnly(req, res, "redraft");
    if (!p) return;
    if (!["draft", "rejected"].includes(p.status)) return fail(req, res, 409, `A ${p.status} proposal cannot be changed`, "redraft", p.proposal_id);
    const body = { ...req.body, kind: p.kind };
    const problem = checkDraftRequest(body);
    if (problem) return fail(req, res, 400, problem, "redraft", p.proposal_id);
    const built = await buildDraft(p.proposal_id, body);
    if (built.error) {
        await audit(req.knowledgeUser, "redraft", "failed", { proposalId: p.proposal_id, details: { error: built.error } });
        return res.status(422).json({ message: built.error });
    }
    const ok = await transition(p.proposal_id, ["draft", "rejected"],
        "status = 'draft', title = ?, payload = ?, draft_summary = ?, validation = ?, submitted_at = NULL, reviewed_by = NULL, review_note = NULL, reviewed_at = NULL",
        [built.title.slice(0, 255), JSON.stringify(built.payload), built.summary ? JSON.stringify(built.summary) : null, JSON.stringify(built.validation)]);
    if (!ok) return fail(req, res, 409, "The proposal changed meanwhile", "redraft", p.proposal_id);
    await audit(req.knowledgeUser, "redraft", "success", { proposalId: p.proposal_id, details: { valid: built.validation.valid } });
    res.json(await getProposal(p.proposal_id));
};

const revalidate = async (p) => (p.kind === "source"
    ? runAdmin(["validate-source", "--id", String(p.proposal_id)])
    : runAdmin(["validate-alias", "--medicine", p.payload.medicine, "--aliases", p.payload.aliases.join(";")]));

const submit = async (req, res) => {
    const p = await authorOnly(req, res, "submit");
    if (!p) return;
    const validation = await revalidate(p);
    if (!validation.ok || !validation.valid) {
        await db.execute("UPDATE knowledge_proposals SET validation = ? WHERE proposal_id = ?", [JSON.stringify(validation), p.proposal_id]);
        return fail(req, res, 422, `Validation failed: ${(validation.errors || [validation.error]).join("; ")}`, "submit", p.proposal_id);
    }
    if (!await transition(p.proposal_id, ["draft"], "status = 'submitted', submitted_at = CURRENT_TIMESTAMP, validation = ?", [JSON.stringify(validation)])) {
        return fail(req, res, 409, `A ${p.status} proposal cannot be submitted`, "submit", p.proposal_id);
    }
    await audit(req.knowledgeUser, "submit", "success", { proposalId: p.proposal_id });
    res.json(await getProposal(p.proposal_id));
};

const withdraw = async (req, res) => {
    const p = await authorOnly(req, res, "withdraw");
    if (!p) return;
    if (!await transition(p.proposal_id, ["draft", "submitted", "approved", "rejected"], "status = 'withdrawn'", [])) {
        return fail(req, res, 409, `A ${p.status} proposal cannot be withdrawn`, "withdraw", p.proposal_id);
    }
    await audit(req.knowledgeUser, "withdraw", "success", { proposalId: p.proposal_id });
    res.json(await getProposal(p.proposal_id));
};

const preview = async (req, res) => {
    const p = await getProposal(req.params.id);
    if (!p) return res.status(404).json({ message: "Proposal not found" });
    if (p.kind !== "source") return res.status(400).json({ message: "Only sources can be previewed" });
    const question = String(req.body.question || "").trim();
    if (question.length < 3 || question.length > 500) return res.status(400).json({ message: "Ask a question of 3 to 500 characters" });
    const out = await runAdmin(["preview", "--id", String(p.proposal_id), "--question", question], 3 * 60 * 1000);
    await audit(req.knowledgeUser, "preview", out.ok ? "success" : "failed", { proposalId: p.proposal_id, details: { question } });
    if (!out.ok) return res.status(500).json({ message: out.error });
    res.json(out);
};

const review = (decision) => async (req, res) => {
    const action = decision === "approved" ? "approve" : "reject";
    const p = await getProposal(req.params.id);
    if (!p) return res.status(404).json({ message: "Proposal not found" });
    const u = req.knowledgeUser;
    if (p.created_by === u.user_id) return fail(req, res, 403, "You cannot review your own proposal", action, p.proposal_id);
    if (!u.reviewScopes.includes(p.review_scope) || SCOPE_ROLE[p.review_scope] !== u.role) {
        return fail(req, res, 403, `Reviewing ${p.review_scope} knowledge needs a ${SCOPE_ROLE[p.review_scope]} account with that review scope`, action, p.proposal_id);
    }
    const note = String(req.body.note || "").trim();
    if (note.length < 10) return fail(req, res, 400, "Record what you checked (at least 10 characters)", action, p.proposal_id);
    if (!await transition(p.proposal_id, ["submitted"], "status = ?, reviewed_by = ?, review_note = ?, reviewed_at = CURRENT_TIMESTAMP",
        [decision, u.user_id, note])) {
        return fail(req, res, 409, `A ${p.status} proposal cannot be reviewed`, action, p.proposal_id);
    }
    await audit(u, action, "success", { proposalId: p.proposal_id, details: { note } });
    res.json(await getProposal(p.proposal_id));
};

// Proposals live in each version: a publish adds its proposals, a rollback returns to the target's set.
const liveProposals = (versions, upTo) => {
    const live = new Map();
    for (const v of versions) {
        if (v.version > upTo) break;
        const ids = parseJson(v.proposal_ids) || [];
        live.set(v.version, v.action === "publish" ? [...(live.get(v.version - 1) || []), ...ids]
            : v.action === "baseline" ? [] : [...(live.get(v.rolled_back_to) || [])]);
    }
    return live.get(upTo) || [];
};

const nextVersion = async (actor) => {
    const [rows] = await db.execute("SELECT MAX(version) AS v FROM knowledge_versions");
    if (rows[0].v !== null) return rows[0].v + 1;
    const s = await runAdmin(["stats"], 60 * 1000);  // what was published before the module: version 0, restorable
    if (!s.ok) throw new Error(s.error);
    await db.execute(`INSERT INTO knowledge_versions (version, action, performed_by, reason, proposal_ids, inputs_sha256, total_chunks)
                      VALUES (0, 'baseline', ?, 'published before the knowledge module', '[]', ?, ?)`, [actor.user_id, s.inputs_sha256, s.total_chunks]);
    return 1;
};

const syncStatuses = async (live) => {
    await db.execute("UPDATE knowledge_proposals SET status = 'rolled_back' WHERE status IN ('published', 'rolled_back')");
    if (live.length) {
        await db.execute(`UPDATE knowledge_proposals SET status = 'published' WHERE proposal_id IN (${live.map(() => "?").join(",")})`, live);
    }
};

// One release at a time across every backend process: a MySQL named lock, released when the connection ends, so a
// crashed server never leaves it held. Inside it the Python lock file can only be stale, so it is recovered.
const RELEASE_LOCK = "cdss_knowledge_release";
const withReleaseLock = async (req, res, action, fn) => {
    const conn = await db.getConnection();
    try {
        const [[row]] = await conn.query("SELECT GET_LOCK(?, 0) AS got", [RELEASE_LOCK]);
        if (row.got !== 1) return fail(req, res, 409, "Another publication or rollback is running; try again when it finishes", action);
        try {
            const problem = await reconcile(req.knowledgeUser);
            if (problem) return fail(req, res, 409, problem, action);
            return await fn();
        } finally {
            await conn.query("SELECT RELEASE_LOCK(?)", [RELEASE_LOCK]);
        }
    } finally {
        conn.release();
    }
};

// A release can finish on disk and the server stop before it is recorded. Each release leaves release.json in its
// saved version, so such a release is recorded here before anything else happens. Then the published files must
// match the latest recorded version; if they were changed outside the module, nothing is published or rolled back.
const reconcile = async (actor) => {
    const s = await runAdmin(["stats"], 60 * 1000);
    if (!s.ok) return `Cannot read the published knowledge: ${s.error}`;
    const [rows] = await db.execute("SELECT * FROM knowledge_versions ORDER BY version ASC");
    const known = new Set(rows.map((r) => r.version));
    const missing = Object.values(s.releases || {}).filter((m) => !known.has(m.version)).sort((a, b) => a.version - b.version);
    for (const m of missing) {
        await db.execute(`INSERT INTO knowledge_versions (version, action, performed_by, reason, proposal_ids, rolled_back_to, inputs_sha256, total_chunks)
                          VALUES (?, ?, ?, ?, ?, ?, ?, ?)`, [m.version, m.action, m.performed_by ?? null, m.reason || null,
            JSON.stringify(m.proposal_ids || []), m.rolled_back_to ?? null, m.inputs_sha256, m.total_chunks]);
        rows.push({ ...m, proposal_ids: m.proposal_ids || [] });
        if (m.action === "publish" && m.proposal_ids.length) {
            await db.execute(`UPDATE knowledge_proposals SET status = 'published', published_by = ?, published_at = CURRENT_TIMESTAMP, published_version = ?
                              WHERE status = 'approved' AND proposal_id IN (${m.proposal_ids.map(() => "?").join(",")})`,
            [m.performed_by ?? null, m.version, ...m.proposal_ids]);
        } else if (m.action !== "publish" && m.action !== "baseline") {
            await syncStatuses(liveProposals(rows.sort((a, b) => a.version - b.version), m.version));
        }
        await audit(actor, "reconcile", "success", { version: m.version, details: { recorded_from_disk: m.action } });
    }
    const latest = rows.sort((a, b) => a.version - b.version)[rows.length - 1];
    if (latest && latest.inputs_sha256 !== s.inputs_sha256) {
        return `The published knowledge files differ from version ${latest.version} (changed outside the Knowledge module). `
            + "Nothing will be published or rolled back until an administrator resolves it (docs/KNOWLEDGE_MANAGEMENT_DESIGN.md §6).";
    }
    return null;
};

const publish = async (req, res) => {
    const ids = [...new Set((req.body.proposal_ids || []).map(Number).filter(Boolean))];
    if (!ids.length) return fail(req, res, 400, "Choose approved proposals to publish", "publish");
    const u = req.knowledgeUser;
    const proposals = [];
    for (const id of ids) {
        const p = await getProposal(id);
        if (!p) return fail(req, res, 404, `Proposal ${id} not found`, "publish", id);
        if (p.status !== "approved" || !p.reviewed_by) return fail(req, res, 409, `Proposal ${id} is ${p.status}: only approved proposals are published`, "publish", id);
        if (p.created_by === u.user_id) return fail(req, res, 403, `You wrote proposal ${id}: someone else must publish it`, "publish", id);
        if (p.reviewed_by === u.user_id) return fail(req, res, 403, `You reviewed proposal ${id}: an independent publisher must publish it`, "publish", id);
        proposals.push(p);
    }
    return withReleaseLock(req, res, "publish", async () => {
        for (const p of proposals) {  // checked again inside the lock: another publisher may have just published it
            const now = await getProposal(p.proposal_id);
            if (now.status !== "approved") return fail(req, res, 409, `Proposal ${p.proposal_id} is ${now.status}: only approved proposals are published`, "publish", p.proposal_id);
            const validation = await revalidate(now);
            if (!validation.ok || !validation.valid) return fail(req, res, 422, `Proposal ${p.proposal_id} no longer validates: ${(validation.errors || [validation.error]).join("; ")}`, "publish", p.proposal_id);
        }
        const version = await nextVersion(u);
        const changes = writeTemp("changes.json", JSON.stringify(proposals.map((p) => ({ proposal_id: String(p.proposal_id), kind: p.kind, ...p.payload }))));
        const out = await runAdmin(["publish", "--version", String(version), "--changes", changes, "--performed-by", String(u.user_id), "--recover-stale"]);
        fs.rmSync(path.dirname(changes), { recursive: true, force: true });
        if (!out.ok) {
            await audit(u, "publish", "failed", { version, details: { proposal_ids: ids, error: out.error } });
            return res.status(422).json({ message: `Nothing was published: ${out.error}` });
        }
        await db.execute(`INSERT INTO knowledge_versions (version, action, performed_by, proposal_ids, inputs_sha256, total_chunks)
                          VALUES (?, 'publish', ?, ?, ?, ?)`, [version, u.user_id, JSON.stringify(ids), out.inputs_sha256, out.total_chunks]);
        await db.execute(`UPDATE knowledge_proposals SET status = 'published', published_by = ?, published_at = CURRENT_TIMESTAMP, published_version = ?
                          WHERE proposal_id IN (${ids.map(() => "?").join(",")}) AND status = 'approved'`, [u.user_id, version, ...ids]);
        await audit(u, "publish", "success", { version, details: { proposal_ids: ids, total_chunks: out.total_chunks, rebuilt_passages: out.rebuilt_passages } });
        return res.json({ version, ...out });
    });
};

const listVersions = async (req, res) => {
    const [rows] = await db.execute(
        `SELECT v.*, u.full_name AS performed_by_name FROM knowledge_versions v LEFT JOIN users u ON u.user_id = v.performed_by
         ORDER BY v.version DESC`);
    res.json(rows.map((r) => ({ ...r, proposal_ids: parseJson(r.proposal_ids) })));
};

// Planned rollback and emergency correction use the same release mechanics; an emergency one is flagged and needs
// a fuller reason. Either way the earlier inputs are restored, checked and swapped in as a new version.
const rollback = async (req, res) => {
    const u = req.knowledgeUser;
    const target = Number(req.params.version);
    const emergency = req.body.emergency === true;
    const reason = String(req.body.reason || "").trim();
    const action = emergency ? "emergency_rollback" : "rollback";
    if (reason.length < (emergency ? 20 : 10)) return fail(req, res, 400, `Give the reason (at least ${emergency ? 20 : 10} characters)`, action);
    return withReleaseLock(req, res, action, async () => {
        const [versions] = await db.execute("SELECT * FROM knowledge_versions ORDER BY version ASC");
        const current = versions.length ? versions[versions.length - 1].version : null;
        if (!versions.some((v) => v.version === target) || target === current) {
            return fail(req, res, 400, "Choose an earlier version", action);
        }
        // A rollback only removes. Restoring a version that holds proposals no longer published (removed by a later
        // rollback or emergency correction) would bring them back without a review, so it is refused.
        const live = new Set(liveProposals(versions, current));
        const returning = liveProposals(versions, target).filter((id) => !live.has(id));
        if (returning.length) {
            return fail(req, res, 409, `Version ${target} contains proposals ${returning.join(", ")}, which were removed since. `
                + "Removed content returns only as a new proposal with a new review.", action);
        }
        const version = current + 1;
        const args = ["rollback", "--to", String(target), "--version", String(version), "--reason", reason, "--performed-by", String(u.user_id), "--recover-stale"];
        const out = await runAdmin(emergency ? [...args, "--emergency"] : args);
        if (!out.ok) {
            await audit(u, action, "failed", { version, details: { to: target, reason, error: out.error } });
            return res.status(422).json({ message: `Nothing changed: ${out.error}` });
        }
        await db.execute(`INSERT INTO knowledge_versions (version, action, performed_by, reason, rolled_back_to, proposal_ids, inputs_sha256, total_chunks)
                          VALUES (?, ?, ?, ?, ?, '[]', ?, ?)`, [version, action, u.user_id, reason, target, out.inputs_sha256, out.total_chunks]);
        await syncStatuses(liveProposals(versions.concat([{ version, action, rolled_back_to: target }]), version));
        await audit(u, action, "success", { version, details: { to: target, reason } });
        return res.json({ version, ...out });
    });
};

const listAudit = async (req, res) => {
    const [rows] = await db.execute("SELECT * FROM knowledge_audit_log ORDER BY audit_id DESC LIMIT 300");
    res.json(rows.map((r) => ({ ...r, details: parseJson(r.details) })));
};

const listPublishers = async (req, res) => res.json(readPublishers());

const addPublisher = async (req, res) => {
    const domain = String(req.body.domain || "").trim().toLowerCase();
    const publisher = String(req.body.publisher || "").trim();
    const license = String(req.body.license || "").trim();
    if (!/^([a-z0-9-]+\.)+[a-z]{2,}$/.test(domain) || !publisher || !license) {
        return fail(req, res, 400, "domain (e.g. who.int), publisher and licence are required", "add_trusted_publisher");
    }
    const list = readPublishers().filter((p) => p.domain !== domain);
    list.push({ domain, publisher, license, added_by: req.knowledgeUser.label, added_at: new Date().toISOString() });
    writePublishers(list);
    await audit(req.knowledgeUser, "add_trusted_publisher", "success", { details: { domain, publisher, license } });
    res.status(201).json(list);
};

const removePublisher = async (req, res) => {
    const domain = String(req.params.domain || "").toLowerCase();
    const list = readPublishers();
    if (!list.some((p) => p.domain === domain)) return res.status(404).json({ message: "Not a trusted publisher" });
    writePublishers(list.filter((p) => p.domain !== domain));
    await audit(req.knowledgeUser, "remove_trusted_publisher", "success", { details: { domain } });
    res.json(readPublishers());
};

const listGrants = async (req, res) => {
    const [rows] = await db.execute(
        `SELECT g.*, u.full_name, u.email, u.role FROM knowledge_permission_grants g JOIN users u ON u.user_id = g.user_id
         ORDER BY g.grant_id DESC`);
    res.json(rows);
};

const addGrant = async (req, res) => {
    const userId = Number(req.body.user_id);
    const permission = req.body.permission;
    const scope = req.body.review_scope || null;
    const qualification = String(req.body.qualification || "").trim() || null;
    if (!PERMISSIONS.includes(permission)) return fail(req, res, 400, `permission must be one of ${PERMISSIONS.join(", ")}`, "grant");
    const [users] = await db.execute("SELECT user_id, role, staff_status, account_status FROM users WHERE user_id = ?", [userId]);
    const user = users[0];
    if (!user || !["doctor", "pharmacist", "receptionist"].includes(user.role) || user.staff_status !== "approved" || user.account_status === "disabled") {
        return fail(req, res, 400, "Permissions go to approved staff accounts only", "grant");
    }
    if (permission === "knowledge.review") {
        if (!SCOPE_ROLE[scope]) return fail(req, res, 400, "review_scope must be clinical or pharmaceutical", "grant");
        if (SCOPE_ROLE[scope] !== user.role) return fail(req, res, 400, `${scope} review is granted to ${SCOPE_ROLE[scope]} accounts only`, "grant");
        if (!qualification) return fail(req, res, 400, "Record the reviewer's qualification and registration", "grant");
    } else if (scope) {
        return fail(req, res, 400, "review_scope applies to knowledge.review only", "grant");
    }
    const [dup] = await db.execute(
        `SELECT grant_id FROM knowledge_permission_grants WHERE user_id = ? AND permission = ? AND revoked_at IS NULL
         AND (review_scope <=> ?)`, [userId, permission, scope]);
    if (dup.length) return res.status(409).json({ message: "Already granted", grant_id: dup[0].grant_id });
    const [r] = await db.execute(
        `INSERT INTO knowledge_permission_grants (user_id, permission, review_scope, qualification, granted_by) VALUES (?, ?, ?, ?, ?)`,
        [userId, permission, scope, qualification, req.knowledgeUser.label]);
    await audit(req.knowledgeUser, "grant", "success", { details: { grant_id: r.insertId, user_id: userId, permission, review_scope: scope, qualification } });
    res.status(201).json({ grant_id: r.insertId });
};

const revokeGrant = async (req, res) => {
    const [r] = await db.execute(
        "UPDATE knowledge_permission_grants SET revoked_at = CURRENT_TIMESTAMP, revoked_by = ? WHERE grant_id = ? AND revoked_at IS NULL",
        [req.knowledgeUser.label, Number(req.params.grantId) || 0]);
    if (!r.affectedRows) return res.status(404).json({ message: "No active grant with that id" });
    await audit(req.knowledgeUser, "revoke", "success", { details: { grant_id: Number(req.params.grantId) } });
    res.json({ revoked: true });
};

module.exports = {
    PERMISSIONS, me, stats, listProposals, getOne, create, redraft, submit, withdraw, preview,
    approve: review("approved"), reject: review("rejected"), publish, listVersions, rollback, listAudit,
    listPublishers, addPublisher, removePublisher, listGrants, addGrant, revokeGrant, liveProposals
};
