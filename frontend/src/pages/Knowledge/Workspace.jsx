import { useEffect, useState } from "react";
import { knowledgeApi } from "../../api/knowledgeApi";
import { useAuth } from "../../contexts/AuthContext";

// Knowledge Management workspace (DEC-089): sources and medicine names go draft -> submitted -> approved -> published.
// Buttons appear only for the permissions the server reports; the server checks them again on every request.
const TABS = ["Overview", "Proposals", "Versions", "Audit", "Trusted publishers"];
const STATUS_STYLE = {
  draft: "bg-slate-100 text-slate-700", submitted: "bg-amber-100 text-amber-800", approved: "bg-sky-100 text-sky-800",
  rejected: "bg-rose-100 text-rose-800", published: "bg-emerald-100 text-emerald-800", withdrawn: "bg-slate-100 text-slate-500",
  rolled_back: "bg-orange-100 text-orange-800",
};
const card = "rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900";
const input = "w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950";
const btn = "rounded-xl px-3 py-2 text-sm font-semibold disabled:opacity-50";
const primary = `${btn} bg-emerald-600 text-white hover:bg-emerald-700`;
const quiet = `${btn} border border-slate-300 dark:border-slate-700`;
const when = (t) => (t ? new Date(typeof t === "number" ? t * 1000 : t).toLocaleString() : "-");

function Status({ value }) {
  return <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${STATUS_STYLE[value] || ""}`}>{value.replace("_", " ")}</span>;
}

function Messages({ list, tone }) {
  if (!list || !list.length) return null;
  const colour = tone === "error" ? "border-rose-200 bg-rose-50 text-rose-800" : "border-amber-200 bg-amber-50 text-amber-800";
  return <ul className={`rounded-xl border p-3 text-sm ${colour}`}>{list.map((m) => <li key={m}>• {m}</li>)}</ul>;
}

export default function KnowledgeWorkspace() {
  const { user } = useAuth();
  const [me, setMe] = useState(null);
  const [tab, setTab] = useState("Overview");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState("");

  useEffect(() => {
    knowledgeApi.me().then(setMe).catch((e) => setError(e.message));
  }, []);

  const can = (p) => Boolean(me && me.permissions.includes(`knowledge.${p}`));
  const run = async (label, fn, done) => {
    setBusy(label);
    setError("");
    if (done) setNotice("");  // loading the page again after an action keeps that action's message
    try {
      const out = await fn();
      if (done) setNotice(typeof done === "function" ? done(out) : done);
      return out;
    } catch (e) {
      setError(e.message);
      return null;
    } finally {
      setBusy("");
    }
  };

  if (!me) return <div className="p-6 text-sm">{error || "Loading..."}</div>;
  if (!me.permissions.length) {
    return (
      <div className={`${card} m-4 max-w-2xl`}>
        <h1 className="text-lg font-bold">Knowledge Base</h1>
        <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">
          Your account ({user?.email}) has no knowledge permissions. An administrator grants them one by one
          (contribute, review, publish, manage sources, rollback); reviewing also needs a recorded qualification.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-4 p-4 lg:p-6">
      <div>
        <h1 className="text-xl font-bold">Knowledge Base</h1>
        <p className="text-xs text-slate-500">Your permissions: {me.permissions.map((p) => p.replace("knowledge.", "")).join(", ")}
          {me.reviewScopes.length ? ` (review: ${me.reviewScopes.join(", ")})` : ""}</p>
      </div>
      <div className="flex flex-wrap gap-2" role="tablist">
        {TABS.map((t) => (
          <button key={t} role="tab" aria-selected={tab === t} onClick={() => setTab(t)}
            className={`${btn} ${tab === t ? "bg-emerald-600 text-white" : "border border-slate-300 dark:border-slate-700"}`}>{t}</button>
        ))}
      </div>
      {busy && <p className="text-sm text-slate-500" role="status">{busy}...</p>}
      {error && <p className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800" role="alert">{error}</p>}
      {notice && <p className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">{notice}</p>}
      {tab === "Overview" && <Overview run={run} />}
      {tab === "Proposals" && <Proposals me={me} can={can} run={run} busy={busy} />}
      {tab === "Versions" && <Versions can={can} run={run} busy={busy} />}
      {tab === "Audit" && <Audit run={run} />}
      {tab === "Trusted publishers" && <Publishers can={can} run={run} />}
    </div>
  );
}

function Overview({ run }) {
  const [s, setS] = useState(null);
  useEffect(() => { run("Loading statistics", () => knowledgeApi.stats()).then((x) => x && setS(x)); }, []);
  if (!s) return null;
  const c = s.corpus;
  const tiles = [["Passages served", c.total_chunks], ["Medicines", c.medicines], ["Drug labels", c.labels],
    ["Brand names", c.brand_names], ["Local medicine names", c.local_names], ["Reviewed source pages", c.sources.length],
    ["Awaiting review", s.proposals.submitted || 0], ["Approved, not published", s.proposals.approved || 0]];
  const stale = c.evaluation_index_built_at && c.published_at && c.evaluation_index_built_at < c.published_at;
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {tiles.map(([k, v]) => <div key={k} className={card}><div className="text-xs text-slate-500">{k}</div><div className="text-2xl font-bold">{v}</div></div>)}
      </div>
      <div className={`${card} text-sm space-y-1`}>
        <div>Corpus {c.corpus_version}; passages last published {when(c.published_at)}.</div>
        <div>Current release: {s.latest_version ? `version ${s.latest_version.version} (${s.latest_version.action}, ${when(s.latest_version.created_at)})` : "none through this module yet"}.</div>
        <div>Evaluation index (read by evaluation scripts only, not by the assistant): {c.evaluation_index_built_at ? `built ${when(c.evaluation_index_built_at)}${stale ? ", older than the passages: rebuild with build_real_corpus.py --index before an evaluation" : ""}` : "not built"}.</div>
        {c.missing_medicines.length > 0 && <details><summary className="cursor-pointer">{c.missing_medicines.length} listed medicines have no DailyMed label in the corpus</summary><p className="mt-1 text-xs">{c.missing_medicines.join(", ")}</p></details>}
      </div>
      <div className={`${card} overflow-x-auto`}>
        <h2 className="mb-2 font-semibold">Reviewed sources</h2>
        <table className="w-full text-left text-sm">
          <thead className="text-xs text-slate-500"><tr><th className="py-1 pr-3">Topic</th><th className="pr-3">Publisher</th><th className="pr-3">Licence</th><th className="pr-3">Page updated</th><th className="pr-3">Retrieved</th><th>Published through</th></tr></thead>
          <tbody>{c.sources.map((x) => (
            <tr key={x.url} className="border-t border-slate-100 dark:border-slate-800">
              <td className="py-1 pr-3"><a className="text-emerald-700 underline" href={x.url} target="_blank" rel="noreferrer">{x.topic}</a></td>
              <td className="pr-3">{x.publisher}</td><td className="pr-3">{x.license}</td><td className="pr-3">{x.page_updated || "-"}</td>
              <td className="pr-3">{x.retrieved}</td><td>{x.published_through}</td>
            </tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}

function NewProposal({ run, onCreated }) {
  const [kind, setKind] = useState("source");
  const [f, setF] = useState({ url: "", topic: "", also_called: "", medicine: "", aliases: "", html: "" });
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const readFile = (e) => {
    const file = e.target.files[0];
    if (!file) return setF({ ...f, html: "" });
    if (file.size > 1500000) return alert("Saved pages up to 1.5 MB are accepted");
    file.text().then((html) => setF((g) => ({ ...g, html })));
  };
  const submit = async (e) => {
    e.preventDefault();
    const body = kind === "source" ? { kind, url: f.url, topic: f.topic, also_called: f.also_called, html: f.html || undefined }
      : { kind, medicine: f.medicine, aliases: f.aliases };
    const out = await run(kind === "source" ? "Fetching the page and checking it" : "Checking the names", () => knowledgeApi.create(body), "Draft created. It is not served until it is reviewed and published.");
    if (out) onCreated(out.proposal_id);
  };
  return (
    <form onSubmit={submit} className={`${card} space-y-3`}>
      <h2 className="font-semibold">New proposal</h2>
      <select className={input} value={kind} onChange={(e) => setKind(e.target.value)} aria-label="Proposal type">
        <option value="source">Source page (disease, symptoms, guideline) - reviewed by a doctor</option>
        <option value="medicine_alias">Other names of a medicine - reviewed by a pharmacist</option>
      </select>
      {kind === "source" ? (<>
        <input className={input} placeholder="https:// page on a trusted publisher's site" value={f.url} onChange={set("url")} required aria-label="Source URL" />
        <input className={input} placeholder="Topic, e.g. Typhoid Fever" value={f.topic} onChange={set("topic")} required aria-label="Topic" />
        <input className={input} placeholder="Other names, separated by ;" value={f.also_called} onChange={set("also_called")} aria-label="Other names" />
        <label className="block text-xs text-slate-500">Saved page (optional, for sites that refuse automated fetching): <input type="file" accept=".html,.htm,text/html" onChange={readFile} aria-label="Saved HTML page" /></label>
        <p className="text-xs text-slate-500">Publisher and licence come from the trusted publisher list. Text is kept word for word.</p>
      </>) : (<>
        <input className={input} placeholder="Medicine in the corpus, e.g. Acetaminophen" value={f.medicine} onChange={set("medicine")} required aria-label="Medicine" />
        <input className={input} placeholder="Other names, separated by ; e.g. Crocin; Dolo" value={f.aliases} onChange={set("aliases")} required aria-label="Medicine other names" />
      </>)}
      <button className={primary} type="submit">Create draft</button>
    </form>
  );
}

function Proposals({ me, can, run, busy }) {
  const [list, setList] = useState([]);
  const [open, setOpen] = useState(null);
  const load = () => run("Loading proposals", () => knowledgeApi.proposals()).then((x) => x && setList(x));
  useEffect(() => { load(); }, []);
  return (
    <div className="grid gap-4 xl:grid-cols-2">
      <div className="space-y-4">
        {can("contribute") && <NewProposal run={run} onCreated={(id) => { load(); setOpen(id); }} />}
        <div className={`${card} overflow-x-auto`}>
          <table className="w-full text-left text-sm">
            <thead className="text-xs text-slate-500"><tr><th className="py-1 pr-2">#</th><th className="pr-2">Proposal</th><th className="pr-2">Review</th><th className="pr-2">Author</th><th>Status</th></tr></thead>
            <tbody>{list.map((p) => (
              <tr key={p.proposal_id} onClick={() => setOpen(p.proposal_id)}
                className={`cursor-pointer border-t border-slate-100 dark:border-slate-800 ${open === p.proposal_id ? "bg-emerald-50 dark:bg-emerald-950/30" : ""}`}>
                <td className="py-1 pr-2">{p.proposal_id}</td><td className="pr-2">{p.title}</td><td className="pr-2">{p.review_scope}</td>
                <td className="pr-2">{p.author_name}</td><td><Status value={p.status} /></td>
              </tr>))}</tbody>
          </table>
          {!list.length && <p className="text-sm text-slate-500">No proposals yet.</p>}
        </div>
      </div>
      {open && <Proposal key={open} id={open} me={me} can={can} run={run} busy={busy} onChange={load} />}
    </div>
  );
}

function Proposal({ id, me, can, run, busy, onChange }) {
  const [p, setP] = useState(null);
  const [note, setNote] = useState("");
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState(null);
  const load = () => run("Loading proposal", () => knowledgeApi.proposal(id)).then((x) => x && setP(x));
  useEffect(() => { load(); }, [id]);
  if (!p) return null;
  const mine = p.created_by === me.user_id;
  const reviewedByMe = p.reviewed_by === me.user_id;
  const act = async (label, fn, done) => { if (await run(label, fn, done)) { load(); onChange(); } };
  const scopeOk = me.reviewScopes.includes(p.review_scope);
  const v = p.validation || {};
  return (
    <div className={`${card} space-y-3`}>
      <div className="flex items-start justify-between gap-2">
        <div><h2 className="font-semibold">#{p.proposal_id} {p.title}</h2>
          <p className="text-xs text-slate-500">{p.kind === "source" ? "Source page" : "Medicine names"}, {p.review_scope} review.
            {` Contributed by ${p.author_name}, ${when(p.created_at)}.`}
            {p.submitted_at && ` Submitted ${when(p.submitted_at)}.`}
            {p.reviewer_name && ` Reviewed by ${p.reviewer_name}, ${when(p.reviewed_at)}.`}
            {p.published_version !== null && p.published_version !== undefined && ` Published in version ${p.published_version} by ${p.publisher_name}, ${when(p.published_at)}.`}</p></div>
        <Status value={p.status} />
      </div>
      {p.review_note && <p className="rounded-xl bg-slate-50 p-2 text-sm dark:bg-slate-800">Review note: {p.review_note}</p>}
      <Messages list={v.errors} tone="error" />
      <Messages list={v.warnings} />
      {p.kind === "medicine_alias" && <p className="text-sm">Adds <b>{p.payload.aliases.join(", ")}</b> as other names of <b>{p.payload.medicine}</b>.</p>}
      {p.draft && (
        <div className="space-y-2">
          <p className="text-xs text-slate-500">{p.draft.publisher} · {p.draft.license}{p.draft.also_called.length ? ` · also called ${p.draft.also_called.join(", ")}` : ""}</p>
          {p.draft.pages.map((pg) => (
            <div key={pg.url} className="rounded-xl border border-slate-200 p-2 dark:border-slate-700">
              <a className="text-sm text-emerald-700 underline break-all" href={pg.url} target="_blank" rel="noreferrer">{pg.url}</a>
              <p className="text-xs text-slate-500">Page updated {pg.last_updated || "not stated"} · retrieved {pg.retrieved} · text SHA-256 {pg.text_sha256.slice(0, 12)}…</p>
              <div className="mt-2 max-h-72 space-y-2 overflow-y-auto text-sm">
                {pg.sections.map((s, i) => <div key={i}><div className="text-xs font-semibold text-slate-500">{s.section}: {s.heading}</div><p className="whitespace-pre-line">{s.text}</p></div>)}
              </div>
            </div>))}
        </div>)}
      {p.kind === "source" && (can("contribute") || can("review")) && p.status !== "withdrawn" && (
        <div className="space-y-2">
          <div className="flex gap-2">
            <input className={input} value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="Test a question against this draft only" aria-label="Preview question" />
            <button className={quiet} disabled={!!busy || question.trim().length < 3} onClick={async () => setAnswer(await run("Answering from this draft", () => knowledgeApi.preview(id, question)))}>Preview</button>
          </div>
          {answer && <pre className="whitespace-pre-wrap rounded-xl bg-slate-50 p-2 text-xs dark:bg-slate-800">{answer.answer}</pre>}
        </div>)}
      <div className="flex flex-wrap gap-2">
        {mine && p.status === "draft" && <button className={primary} disabled={!!busy || !v.valid} onClick={() => act("Submitting", () => knowledgeApi.submit(id), "Submitted for review.")}>Submit for review</button>}
        {mine && ["draft", "submitted", "approved", "rejected"].includes(p.status) && <button className={quiet} disabled={!!busy} onClick={() => act("Withdrawing", () => knowledgeApi.withdraw(id), "Withdrawn.")}>Withdraw</button>}
        {can("publish") && !mine && reviewedByMe && p.status === "approved" && <p className="text-xs text-slate-500">You approved this proposal, so an independent publisher must publish it.</p>}
        {can("publish") && !mine && !reviewedByMe && p.status === "approved" && <button className={primary} disabled={!!busy} onClick={() => act("Publishing: checking every passage", () => knowledgeApi.publish([id]), (o) => `Published as version ${o.version}: ${o.total_chunks} passages served.`)}>Publish</button>}
      </div>
      {can("review") && p.status === "submitted" && (mine ? <p className="text-xs text-slate-500">You wrote this proposal, so someone else must review it.</p>
        : !scopeOk ? <p className="text-xs text-slate-500">This needs a {p.review_scope} reviewer.</p> : (
          <div className="space-y-2 border-t border-slate-200 pt-3 dark:border-slate-700">
            <textarea className={input} rows={2} value={note} onChange={(e) => setNote(e.target.value)} placeholder="What you checked: accuracy, evidence, dates, licence" aria-label="Review note" />
            <div className="flex gap-2">
              <button className={primary} disabled={!!busy || note.trim().length < 10} onClick={() => act("Approving", () => knowledgeApi.approve(id, note), "Approved. A knowledge administrator can now publish it.")}>Approve</button>
              <button className={quiet} disabled={!!busy || note.trim().length < 10} onClick={() => act("Rejecting", () => knowledgeApi.reject(id, note), "Rejected.")}>Reject</button>
            </div>
          </div>))}
    </div>
  );
}

function Versions({ can, run, busy }) {
  const [list, setList] = useState([]);
  const [target, setTarget] = useState(null);
  const [reason, setReason] = useState("");
  const [emergency, setEmergency] = useState(false);
  const load = () => run("Loading versions", () => knowledgeApi.versions()).then((x) => x && setList(x));
  useEffect(() => { load(); }, []);
  const current = list.length ? list[0].version : null;
  const doRollback = async () => {
    const out = await run("Restoring and checking the earlier release", () => knowledgeApi.rollback(target, reason, emergency), (o) => `Version ${o.version} restores version ${target}.`);
    if (out) { setTarget(null); setReason(""); setEmergency(false); load(); }
  };
  return (
    <div className="space-y-4">
      <div className={`${card} overflow-x-auto`}>
        <table className="w-full text-left text-sm">
          <thead className="text-xs text-slate-500"><tr><th className="py-1 pr-2">Version</th><th className="pr-2">Action</th><th className="pr-2">By</th><th className="pr-2">When</th><th className="pr-2">Passages</th><th className="pr-2">Details</th><th /></tr></thead>
          <tbody>{list.map((v) => (
            <tr key={v.version} className="border-t border-slate-100 dark:border-slate-800">
              <td className="py-1 pr-2 font-semibold">{v.version}{v.version === current ? " (current)" : ""}</td>
              <td className="pr-2">{v.action.replace("_", " ")}</td><td className="pr-2">{v.performed_by_name || "-"}</td><td className="pr-2">{when(v.created_at)}</td>
              <td className="pr-2">{v.total_chunks}</td>
              <td className="pr-2 text-xs">{v.rolled_back_to !== null ? `to version ${v.rolled_back_to}: ${v.reason}` : v.proposal_ids && v.proposal_ids.length ? `proposals ${v.proposal_ids.join(", ")}` : v.reason || ""}</td>
              <td>{can("rollback") && v.version !== current && <button className={quiet} onClick={() => setTarget(v.version)}>Restore</button>}</td>
            </tr>))}</tbody>
        </table>
        {!list.length && <p className="text-sm text-slate-500">No releases through this module yet. The first one also saves what was published before it as version 0.</p>}
      </div>
      {target !== null && (
        <div className={`${card} space-y-2`}>
          <h2 className="font-semibold">Restore version {target}</h2>
          <p className="text-xs text-slate-500">The inputs of version {target} are restored, every passage is checked, and the result is published as a new version. History is kept.
            An emergency correction removes harmful content at once; restoring it later needs a new review.</p>
          <textarea className={input} rows={2} value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Reason (recorded in the audit log)" aria-label="Rollback reason" />
          <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={emergency} onChange={(e) => setEmergency(e.target.checked)} /> Emergency correction (reason of at least 20 characters)</label>
          <div className="flex gap-2">
            <button className={primary} disabled={!!busy || reason.trim().length < (emergency ? 20 : 10)} onClick={doRollback}>Restore</button>
            <button className={quiet} onClick={() => setTarget(null)}>Cancel</button>
          </div>
        </div>)}
    </div>
  );
}

function Audit({ run }) {
  const [rows, setRows] = useState([]);
  useEffect(() => { run("Loading the audit log", () => knowledgeApi.audit()).then((x) => x && setRows(x)); }, []);
  return (
    <div className={`${card} overflow-x-auto`}>
      <table className="w-full text-left text-sm">
        <thead className="text-xs text-slate-500"><tr><th className="py-1 pr-2">When</th><th className="pr-2">Who</th><th className="pr-2">Action</th><th className="pr-2">Outcome</th><th className="pr-2">Proposal / version</th><th>Details</th></tr></thead>
        <tbody>{rows.map((r) => (
          <tr key={r.audit_id} className="border-t border-slate-100 align-top dark:border-slate-800">
            <td className="py-1 pr-2 whitespace-nowrap">{when(r.created_at)}</td><td className="pr-2">{r.actor_label}</td><td className="pr-2">{r.action}</td>
            <td className={`pr-2 ${r.outcome === "success" ? "text-emerald-700" : "text-rose-700"}`}>{r.outcome}</td>
            <td className="pr-2">{r.proposal_id ?? ""}{r.version !== null ? ` v${r.version}` : ""}</td>
            <td className="text-xs break-all">{r.details ? JSON.stringify(r.details) : ""}</td>
          </tr>))}</tbody>
      </table>
    </div>
  );
}

function Publishers({ can, run }) {
  const [list, setList] = useState([]);
  const [f, setF] = useState({ domain: "", publisher: "", license: "" });
  useEffect(() => { run("Loading publishers", () => knowledgeApi.publishers()).then((x) => x && setList(x)); }, []);
  const add = async (e) => {
    e.preventDefault();
    const out = await run("Adding", () => knowledgeApi.addPublisher(f), "Added. Pages from this domain can now be proposed.");
    if (out) { setList(out); setF({ domain: "", publisher: "", license: "" }); }
  };
  return (
    <div className="space-y-4">
      <div className={card}>
        <p className="mb-2 text-xs text-slate-500">Pages are fetched only from these domains, over https. The licence recorded here travels with every passage.</p>
        <ul className="space-y-2 text-sm">{list.map((p) => (
          <li key={p.domain} className="flex items-start justify-between gap-2 border-t border-slate-100 pt-2 dark:border-slate-800">
            <span><b>{p.domain}</b>: {p.publisher}. {p.license}. <span className="text-xs text-slate-500">Added by {p.added_by}</span></span>
            {can("manage_sources") && <button className={quiet} onClick={() => run("Removing", () => knowledgeApi.removePublisher(p.domain), "Removed.").then((x) => x && setList(x))}>Remove</button>}
          </li>))}</ul>
      </div>
      {can("manage_sources") && (
        <form onSubmit={add} className={`${card} space-y-2`}>
          <h2 className="font-semibold">Add a trusted publisher</h2>
          <input className={input} placeholder="Domain, e.g. who.int" value={f.domain} onChange={(e) => setF({ ...f, domain: e.target.value })} required aria-label="Domain" />
          <input className={input} placeholder="Publisher" value={f.publisher} onChange={(e) => setF({ ...f, publisher: e.target.value })} required aria-label="Publisher" />
          <input className={input} placeholder="Licence, e.g. CC BY-NC-SA 3.0 IGO" value={f.license} onChange={(e) => setF({ ...f, license: e.target.value })} required aria-label="Licence" />
          <button className={primary} type="submit">Add</button>
        </form>)}
    </div>
  );
}
