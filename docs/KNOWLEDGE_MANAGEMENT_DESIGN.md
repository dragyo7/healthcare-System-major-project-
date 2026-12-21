# Knowledge Management Module — Architecture and Implementation Plan

> Status: **design, not implemented** (2026-12-21). Written after the application-wide verification
> (DEC-088). Implementation starts only after the open decisions in §11 are answered.

## 1. What exists today (verified from source, not from older docs)

| Layer | What it is | Where | Serves |
|---|---|---|---|
| RAG | Frozen FAISS + BM25 + RRF + cross-encoder + grounding verifier, 2,204 chunks | `rag_module/` | Questions that name no medicine or known health topic |
| Quote answerer | Finds the medicine/topic named, quotes passages word for word | `cds_module/label_answerer.py` over `data/corpus_real/candidate_chunks.json` | Questions that name a medicine or topic |
| Rules | 8 interaction rules, allergy classes, label pair quotes | `drug_module/`, `data/rules/` | Interaction and allergy alerts |

**CAG and KAG do not exist** in the code or the active docs (the only matches were "WCAG"). A graph is
a future storage idea in `docs/FUTURE_ARCHITECTURE.md` §1. This module does not add either.

Current, CLI-only ingestion (DEC-086):

1. `scripts/add_knowledge_source.py URL[@saved.html] --topic … --also … --publisher … --license …`
   writes `data/knowledge_sources/<topic>.json`: page text verbatim, split at headings, with URL,
   retrieval date, page date and `text_sha256`.
2. `scripts/build_real_corpus.py --sources` keeps the drug labels as they are, rebuilds the health-topic and
   source passages, runs `check()` (every passage must be found in its source; hashes must match; no
   duplicate IDs), writes `candidate_chunks.json` + manifest, then calls `build_index()`.
3. `scripts/corpus_drug_names.txt` lines `Name = other name` become aliases through `name_aliases()`.
4. The gateway loads the answerer once, on first use (`CDSOrchestrator.label_answerer`).

Two facts found while designing this, which shape the plan:

- **`build_index()` output is not used at runtime.** It re-embeds all ~40k passages into
  `data/corpus_real/candidate_index.bin` (+ BM25 + meta, ~320 MB). The gateway's candidate pipeline reads a
  different, older index in `data/faiss_index_candidate/`, and only when `corpus_target=candidate`
  (default `baseline`). The answerer reads `candidate_chunks.json` directly. Publishing a source therefore
  needs no re-embedding.
- **`check()` is fast enough to run on every publication**: 16.5 s for 40,368 passages on this machine with
  the cached labels (2026-12-21, CHECK PASSED). Publishing can run in the request, behind a lock.
- **Publication is not picked up until the gateway restarts**, because the answerer is cached.

## 2. Principles

1. **Unreviewed knowledge is never served.** Drafts live in `data/knowledge_drafts/`, which nothing at
   runtime reads. Only publication writes to `data/knowledge_sources/` or `corpus_drug_names.txt`, and
   publication requires an approval by someone other than the author.
2. **One ingestion path.** The backend calls the existing scripts; it does not parse pages, split passages
   or check hashes itself. Script changes are limited to the flags in §5.
3. **Provenance is never rewritten.** Text stays verbatim; `text_sha256` is checked at build time; publisher,
   licence, URL, page date and retrieval date travel with every passage.
4. **No unrelated rebuilds.** Adding a source or alias touches only source/topic passages or the name map;
   drug labels, interaction evidence and the frozen RAG index are untouched.
5. **Patient data is separate.** New tables hold no patient data; knowledge routes cannot read EHR tables.

## 3. Roles

Assumption (decision §11-1): roles are **grants on existing staff accounts**, not new login types. Login,
JWT and the existing RBAC stay unchanged; knowledge routes additionally check a grant row.

| Role | Can | Cannot |
|---|---|---|
| Contributor | Create, edit, submit, withdraw own drafts; run previews | Approve, publish |
| Clinical Reviewer | Approve or reject submitted drafts with a note | Review own drafts; publish |
| Knowledge Administrator | Publish approved items, roll back versions, re-run the corpus check | Approve |
| System Administrator | Grant and revoke the roles above; view audit | Grant roles to themself |

The first System Administrator is created by a CLI script run on the server (`scripts/grant_knowledge_role.js`),
so there is no web path to self-escalation. Every grant and revoke is audited.

## 4. Data model (migration `014_create_knowledge_management.sql` + rollback)

- `knowledge_role_grants(user_id, role, granted_by, granted_at)` — unique `(user_id, role)`.
- `knowledge_proposals(id, kind ENUM('source','alias'), title, payload JSON, draft_path, status
  ENUM('draft','submitted','approved','rejected','published','withdrawn','superseded'), created_by,
  reviewed_by, review_note, published_version, created_at, updated_at)`.
- `knowledge_versions(version, published_by, published_at, proposal_ids JSON, inputs_sha256,
  chunks_total, snapshot_path, rolled_back_from NULL)`.
- `knowledge_audit_log(id, actor_user_id, action, proposal_id NULL, version NULL, details JSON, at)` —
  insert-only from the application; no update or delete route exists.

## 5. Changes to the existing scripts (small, reused, not duplicated)

- `add_knowledge_source.py`: `--out DIR` (default unchanged) so drafts can be written to
  `data/knowledge_drafts/<proposal_id>/`.
- `build_real_corpus.py`: `--no-index` with `--sources`, skipping `build_index()` (see §1).
- `label_answerer`: reload when `candidate_chunks.json` or `corpus_drug_names.txt` changes (modification
  time), so publication takes effect without a restart and without a new unauthenticated gateway endpoint.
- New `scripts/knowledge_admin.py` (thin wrapper, JSON in/out), importing the functions above:
  `validate DRAFT` (required fields, hash, duplicate URL/topic/name against the corpus and other sources),
  `preview DRAFT "question"` (answers the question from that draft alone, with the existing answerer),
  `publish …`, `rollback VERSION`, `stats`.

## 6. Workflow

```
Contributor: register URL or upload saved HTML ──► draft (fetched by add_knowledge_source.py --out)
            ──► validate ──► edit metadata ──► submit
Reviewer (≠ author): read verbatim text + provenance + validation + preview ──► approve | reject (note)
Knowledge Admin: publish approved items ──► snapshot inputs ──► copy into data/knowledge_sources
            ──► build_real_corpus.py --sources --no-index (check() must pass)
            ──► on failure: restore snapshot, nothing changes ──► on success: record version
Gateway: answerer reloads on the next question
```

- Aliases ("Crocin = paracetamol", local disease names): appended to `corpus_drug_names.txt` /
  `also_called`. Validation rejects a name already owned by another medicine or topic.
- Editing a published source = a new proposal that supersedes it; the old file is kept in the snapshot.
- One publish at a time (DB lock row). Publishing is the only step that changes served knowledge.

## 7. Versions and rollback

Snapshot only the **inputs** (`data/knowledge_sources/`, `corpus_drug_names.txt`) per version: kilobytes,
not the 125 MB chunk file. Rollback restores a snapshot and re-runs `--sources --no-index`; drug labels are
untouched, so the rebuild is deterministic for the published part. Rollback creates a new version that
records `rolled_back_from`; history is never deleted.

## 8. API (Express, under `/api/knowledge`, staff JWT + grant check, all audited)

`GET /stats` · `GET /proposals` · `POST /proposals` · `GET /proposals/:id` · `PATCH /proposals/:id` ·
`POST /proposals/:id/{validate,preview,submit,withdraw,approve,reject}` · `POST /publish` ·
`GET /versions` · `POST /versions/:v/rollback` · `GET /audit` · `GET|POST|DELETE /roles`.

Express runs `knowledge_admin.py` with `child_process.execFile` (argument array, no shell), a timeout, and
JSON output; the Python side never receives SQL or credentials.

## 9. Frontend

New role-guarded route group `/knowledge` in the existing app: Dashboard (passages, topics, sources, labels,
last publication, pending reviews, per-source status), Proposals (list, create, detail with verbatim text,
provenance, validation result, preview box, review actions), Versions (history, rollback), Audit, Roles.

## 10. Security and safety

- URL registration accepts `https` only and an allowlist of publisher domains held in config, which blocks
  requests to internal addresses (SSRF). Uploads: saved HTML only, size-limited, magic-checked; PDFs are
  later (extraction feasibility not established).
- Licence must be recorded; publication of a source marked "All rights reserved" is refused unless a
  permission note is attached (NFI, ICMR and NCDC cases in `docs/INDIAN_SOURCE_RESEARCH.md`).
- The answer frame already labels such text "From the official source, word for word" with the citation.

## 11. Open decisions (need the owner)

1. Role model: grants on existing staff accounts (recommended) vs new admin account types.
2. Who may be a Clinical Reviewer: doctor accounts only (recommended), or any granted staff.
3. Whether the Knowledge Administrator may also be the reviewer of the same item (recommended: no).

## 12. Phasing

- **MVP**: §3–§9 for `source` and `alias` proposals; dashboard from the manifest; preview; publish;
  rollback; audit; tests (Python: validate/publish/rollback on a temp copy, as `test_knowledge_lifecycle.py`;
  Node: route permissions and four-eyes rule against the test DB; browser run).
- **Later**: new medicines (fetch their DailyMed label through `find_labels`, then rebuild pair quotes),
  PDF uploads, scheduled re-fetch with change detection, coverage analytics, graph storage, images.
