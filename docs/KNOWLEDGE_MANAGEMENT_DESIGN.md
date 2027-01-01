# Knowledge Management Module — Design and Implementation

> **Update (2026-12-31, DEC-106).** The app no longer uses the 2,204-passage template index described in this document. All retrieval runs on the real passages in `data/corpus_real` (40,490: DailyMed 36,745, MedlinePlus 3,577, CDC 46, Government of India 122). The old index stays on disk only to reproduce earlier measurements.

> Status: **implemented and verified on the test database and a scratch data copy** (2026-12-21, DEC-089).
> Not yet used with real reviewers: no doctor or pharmacist has reviewed real content through it.

## 1. What exists (verified from source)

| Layer | What it is | Where | Serves |
|---|---|---|---|
| RAG | Frozen FAISS + BM25 + RRF + cross-encoder + grounding verifier, 2,204 chunks | `rag_module/` | Questions that name no medicine or known health topic |
| Quote answerer | Finds the medicine/topic named, quotes passages word for word | `cds_module/label_answerer.py` over `data/corpus_real/candidate_chunks.json` | Questions that name a medicine or topic |
| Rules | 8 interaction rules, allergy classes, label pair quotes | `drug_module/`, `data/rules/` | Interaction and allergy alerts |

**CAG and KAG do not exist** in the code or the active docs, and this module does not add them, or any graph
store, to satisfy terminology. The verified RAG + quote answerer remain the foundation. Graph storage for
images and patient-linked data is a future item in `docs/FUTURE_ARCHITECTURE.md` §1.

## 2. Indexing audit (done before building the module)

| Files | Size | Written by | Read by | Verdict |
|---|---|---|---|---|
| `rag_module/data/faiss_index/` (`index_v2.bin`, `meta_v2.pkl`, `bm25_index.pkl`) | 5.5 MB | frozen | **the gateway** (`rag_config.FAISS_INDEX_DIR`) | runtime, frozen |
| `data/faiss_index/` | 5.5 MB | — (git-ignored) | old docs only | byte-identical copy (MD5) of the runtime index; unused |
| `data/indices/production/` | 12 MB | `scripts/build_and_lock_indices.py` | `scratch/run_full_datasource_audit.py` | same index (MD5) plus archive; tooling only |
| `data/faiss_index_candidate/` index + BM25 | 8.9 MB | November experiment | gateway only when `corpus_target=candidate` or `RAG_USE_CANDIDATE_INDEX` (default `baseline`) | opt-in experiment |
| `data/faiss_index_candidate/candidate_chunks.json` | — | November experiment | **the default `CitationProvenanceVerifier`** (orchestrator) | runtime; must stay |
| `data/corpus_real/candidate_index.bin` + `candidate_bm25.pkl` + `candidate_meta.pkl` | ~320 MB | every `build_real_corpus.py` run, including `--sources` | `evaluation/run_answer_facts.py` "real" mode only | evaluation only |
| `data/corpus_real/candidate_chunks.json` + manifest | — | `build_real_corpus.py` | **the quote answerer** | runtime |

So adding a source re-embedded ~40k passages (~320 MB) that the app never reads. The fix is a flag, not a
deletion: `build_real_corpus.py --sources --no-index` rebuilds the passages without the evaluation index;
`--index` still rebuilds it on demand, and the Knowledge dashboard says when it is older than the passages.
Nothing was deleted. The duplicate copies (`data/faiss_index/`, `data/indices/production/`) can be removed
by the owner after checking no external script uses them.

### 2a. Which retrieval actually answers in production (measured 2026-12-21)

`evaluation/route_census.py` ran all 325 questions of the five benchmark sets through `CDSOrchestrator.evaluate`
(doctor mode, default data) and recorded which component produced each response
(`evaluation/results/route_census_2026-12-21.json`):

| Component | Questions | Answered | Abstained |
|---|---|---|---|
| Label/topic quote answerer (`cds_module/label_answerer.py` over `data/corpus_real/candidate_chunks.json`) | 301 | 267 | 34 |
| Earlier steps (emergency triage, injection block, curated pair rules) | 12 | 8 | 4 |
| Frozen RAG pipeline (FAISS + BM25 + RRF + cross-encoder + TinyLlama + verifier) | 12 | 0 | 12 |

How the quote answerer retrieves: it finds medicine/topic names in the question (dictionary match against the
corpus names and `corpus_drug_names.txt`), picks label sections by intent patterns, takes that entity's passages
in those sections from `candidate_chunks.json`, and orders them with the **cross-encoder** (shared with the
frozen pipeline). It uses **no vector search and no BM25**. The embedding model is loaded only for its
vocabulary list (to tell ordinary words from unknown medicine names).

So on these benchmarks the FAISS/BM25/RRF hybrid retriever never produced an answer: it was reached only by 11
off-topic questions (capital of France, weather, poems) and one medicine missing from the corpus (gliclazide),
and abstained each time. It stays loaded and frozen as the fallback (its 2,204-chunk index in `rag_module/data/faiss_index/` is loaded at
startup). The citation provenance verifier reads passage JSON, not an index. The 320 MB evaluation index is
unused at runtime.
Nothing was removed. Limit: this is the benchmark question mix, not real traffic.

## 3. Principles

1. **Unreviewed knowledge is never served.** Drafts live in `data/knowledge_drafts/<id>/`; nothing at
   runtime reads that folder. Only a release writes `data/knowledge_sources/`, `corpus_drug_names.txt` and the
   passages.
2. **One ingestion path.** The backend runs `scripts/knowledge_admin.py`, which calls the existing
   `add_knowledge_source.py` and `build_real_corpus.py` functions. The CLI keeps working unchanged
   (`test_knowledge_lifecycle.py`).
3. **Provenance is never rewritten.** Text stays verbatim; `text_sha256` is checked at build; publisher, licence,
   URL, page date and retrieval date travel with every passage.
4. **No unrelated rebuilds.** Sources rebuild only topic/source passages; alias-only releases rebuild nothing;
   drug labels, interaction evidence and the frozen RAG index are untouched.
5. **Patient data is separate.** The four new tables hold no patient data; knowledge routes read no EHR table.

## 4. Permissions (granular, on existing staff accounts)

Five permissions, held in `knowledge_permission_grants`, separate from clinical and patient permissions:

| Permission | Allows |
|---|---|
| `knowledge.contribute` | create, re-fetch, submit, withdraw own proposals; preview |
| `knowledge.review` | approve or reject others' proposals within the granted **review scope**; preview |
| `knowledge.publish` | publish approved proposals |
| `knowledge.manage_sources` | add or remove trusted publishers |
| `knowledge.rollback` | restore an earlier version (planned or emergency) |

- **No permission is implied by a role.** A doctor or pharmacist has none until one is granted.
- **Review scope** must match the account type and needs a recorded qualification:
  `clinical` (doctor accounts: diseases, symptoms, guidelines, treatment workflows → `source` proposals) and
  `pharmaceutical` (pharmacist accounts: medicine names, dosage references, interactions → `medicine_alias`
  proposals).
- **Pharmacist account type.** Pharmacists did not exist, so `users.role` gains `pharmacist`
  (signup → `pending_approval`, approved like other staff). It has no EHR access: every EHR route checks its
  own role. This is the only new account type.
- **Grants are issued and revoked only through the operator secret** (`x-operator-secret`, constant-time
  compare) on `/api/knowledge/grants`, and only inside a time-boxed operator window (§12), so no web account can
  grant itself anything and the secret is not a standing administrator. Revocation is immediate: grants are read
  from the database on every request.
- **Pharmacist isolation (verified):** the knowledge suite calls every route in `doctorRoutes.js`,
  `patientRoutes.js` and `receptionistRoutes.js` (47) with a pharmacist token and gets 401/403 on all; staff
  approval, receptionist provisioning and grants are refused too. Gap found then, closed by removing both routes (DEC-115):
  `/chat` and `/rag/query` accepted any valid JWT (`authenticateAnyUser`), so a pharmacist, or a revoked
  account until its 1-day token expires, can ask general knowledge questions there (no patient data).

## 5. Separation of duties (three people)

1. A **contributor** creates a draft (URL on a trusted publisher, or an uploaded saved HTML page) and submits it.
   Drafts that fail validation cannot be submitted; a second submission is refused (409).
2. A **clinical or pharmaceutical reviewer** with the matching scope, who is **not the contributor**, approves or
   rejects with a note (≥10 characters).
3. An **independent publisher** (`knowledge.publish`), who is **neither the contributor nor the reviewer of that
   proposal**, publishes. Publication requires status `approved` and a recorded reviewer, re-validates inside the
   release lock, and refuses a draft whose text hash changed after review.

`knowledge_proposals` records each identity and time separately: `created_by`/`created_at`, `submitted_at`,
`reviewed_by`/`reviewed_at`, `published_by`/`published_at` (reviewer and publisher are foreign keys to `users`).

Every step, including each refusal, is written to `knowledge_audit_log`.

## 6. Releases, rollback and emergency correction

- One release at a time (lock file). A release builds in `data/knowledge_staging/v<N>`, runs the full corpus
  `check()`, snapshots the inputs to `data/knowledge_versions/<N>/`, then swaps files into place with
  `os.replace`, restoring the previous files if any step fails. A failed release leaves the served knowledge
  byte-identical and records no version. The first release also saves the pre-module state as version 0.
- The gateway reloads the answerer when the passages, manifest or names file change (modification time):
  no restart.
- **Planned rollback** (`knowledge.rollback`, reason ≥10 characters): restores the inputs of version V,
  re-checks, publishes as a new version. History is kept.
- **Emergency correction** (same permission, `emergency: true`, reason ≥20 characters): the same mechanics,
  recorded as `emergency_rollback` and shown separately in versions and audit. It does not need a reviewer,
  because it removes content rather than adding it. Content removed this way returns to `rolled_back` and
  must be reviewed and published again.

### 6a. Integrity under failure and concurrency (DEC-090)

| Case | Behaviour | Evidence |
|---|---|---|
| Two publishers at once (also the same proposal twice) | A MySQL named lock (`GET_LOCK('cdss_knowledge_release', 0)`) lets one release run; the others get 409. Proposal status is re-checked inside the lock. The lock is released if the server dies (connection ends). | knowledge suite: 3 parallel publishes → 200, 409, 409; versions consecutive |
| Release fails the corpus check, or any error before or during the swap | Files restored, snapshot removed, no version recorded; the published knowledge is served throughout. | `test_draft_publish_fail_and_rollback` |
| Process killed half way through the file swap | `STAGING/.swap-journal.json` lists the moves. The next release (backend always passes `--recover-stale`, as it holds the DB lock) or `knowledge_admin.py recover` puts the published files back, removes the half-made snapshot and the stale lock. A plain CLI run refuses until then. | `test_release_killed_half_way_is_undone` |
| Server stops after the files changed but before the database row | Each snapshot has `release.json` (action, proposals, performer, digest). The next release records the missing version and updates proposal statuses first (`reconcile`, audited). | suite: "unrecorded release recorded from release.json" |
| Published files changed outside the module (hand edit, `build_real_corpus.py`) | The live inputs digest no longer matches the latest recorded version: publish and rollback are refused (409) until an administrator resolves it (roll the files back, or record the change). | suite: "files changed outside the module block releases" |
| Gateway sees a half-written or broken file | It keeps serving the previously loaded knowledge and logs the error; it does not reload on every question. | `test_gateway_reloads_published_files` |
| Rollback to a version holding proposals removed since (emergency correction, later rollback) | Refused (409), listing the proposal ids: removed content returns only as a new proposal with a new review. A rollback only removes. | suite: "rollback cannot bring back content an emergency correction removed" |
| Rollback correctness | The new version's inputs digest equals the target version's. | suite |

Operational rule: do not run `knowledge_admin.py publish/rollback` by hand while the backend serves the
module; use `recover` only when no release can be running.

## 7. Source provenance and licensing

- `data/knowledge_trusted_publishers.json` lists domains with publisher name and licence (seeded with
  `cdc.gov`, public domain). URLs must be `https`, with no credentials or port, on a listed domain or its
  subdomain (this also blocks requests to internal addresses). Publisher and licence come from the list, not
  the contributor.
- Validation refuses a licence that is not reusable (public domain, Creative Commons, open government
  licence, or a recorded permission), a duplicate URL, a topic that is a medicine name, and name collisions.
- Uploads: saved HTML only (≤1.5 MB, must start with `<!doctype html` or `<html`). PDFs are not accepted yet.

## 8. API (`/api/knowledge`, staff JWT + database grant check)

`GET /me` · `GET /stats` · `GET|POST /proposals` · `GET /proposals/:id` ·
`POST /proposals/:id/{redraft,submit,withdraw,preview,approve,reject}` · `POST /publish` · `GET /versions` ·
`POST /versions/:v/rollback` · `GET /audit` · `GET|POST /trusted-publishers` ·
`DELETE /trusted-publishers/:domain` · operator only: `GET|POST /grants`, `POST /grants/:id/revoke`.

Express runs `knowledge_admin.py` with `execFile` (argument array, no shell) and a timeout; Python receives no
SQL or credentials. `KNOWLEDGE_DATA_ROOT` points the backend, the CLI and the answerer at a copy of the data
folder, for tests.

## 9. Frontend

`/knowledge` for doctor, pharmacist and receptionist accounts (sidebar "Knowledge Base"; pharmacists land
there). Tabs: Overview (counts, sources with the version that published them, evaluation-index age), Proposals
(create, verbatim draft text with provenance, validation, preview, submit/withdraw/approve/reject/publish),
Versions (restore, emergency checkbox), Audit, Trusted publishers. Buttons follow the permissions the server
reports; the server checks again.

## 10. Verified (2026-12-21)

- `cds_module/test_knowledge_admin.py`: draft not served, validation, licence refusal, publish, edited-draft
  refusal, forced check failure leaves everything unchanged, rollback restores the original bytes.
- `scratch/test_knowledge_management.js` (60 checks, in `tests/run_all_tests.js`): pending pharmacist cannot
  sign in, 401/403 paths, pharmacist blocked from EHR routes, untrusted/http URLs refused, self-review and
  self-publish refused, cross-scope review refused, emergency reason rule, statuses after rollback, audit rows,
  immediate revocation.
- Browser (production build, test DB, scratch data copy): doctor drafts and previews → draft not answered by
  the assistant → second doctor approves → receptionist publishes → assistant quotes it with no restart →
  emergency rollback → assistant abstains → audit shows every step; pharmacist sign-in at phone width.

Re-verified after DEC-090: `cds_module/test_knowledge_admin.py` 3 passed; knowledge suite 81 checks
(adds reviewer≠publisher, separate identities and times, repeated submission, 47-route pharmacist sweep,
concurrency, rollback reintroduction guard, reconcile, outside-change guard, operator refusal audit).
Not automated: the expired or over-long operator window (checked by reading the code, `operatorWindowProblem`).

## 11. Backlog (retained, not done here)

- Android: session lost when the app process is killed; signup and password-reset testing; signed release
  build; HTTPS deployment.
- Email delivery for activation and password reset.
- Staff approval screen (approval is still operator secret or receptionist API); a screen for knowledge grants.
- Doctor schedules vs the fixed Mon–Sat 09:00–17:00 booking rule.
- Wider CI coverage; scheduled and off-site backups; load testing.
- Clinical and pharmacist validation of the content and of this workflow with real reviewers.
- New medicines through the module (fetch the DailyMed label, rebuild pair quotes), PDF sources, scheduled
  re-fetch with change detection, coverage analytics.

## 12. Operator secret: initial grants, rotation and recovery

The operator secret is break-glass, not a standing administrator.

- **Generate:** `node -e "console.log(require('crypto').randomBytes(32).toString('hex'))"` (64 characters; under
  32 is refused for grants). Never commit it; keep it only in the backend's environment (`.env` on the server).
- **Open a window:** set `OPERATOR_SECRET` and `OPERATOR_SECRET_EXPIRES_AT` (ISO time, in the future, at most
  7 days ahead), restart the backend. Outside the window every grant call is refused.
- **Initial grants (bootstrap):** two people present. Approve the staff accounts, then grant: contributors,
  reviewers with scope and qualification (registration number), and publishers who are not reviewers. Check
  `GET /api/knowledge/grants` and the audit tab.
- **Close:** remove both variables (or let the time pass) and restart. Grants stay; only new grants need the
  secret.
- **Rotate:** new value, restart; the old value stops working at once. Rotate after any suspected exposure and
  after staff with access leave.
- **Audit:** every operator call, allowed or refused, is in `knowledge_audit_log` as `operator@<ip>`; refusals
  record the reason (wrong secret, window expired, not configured) and user agent.
- **Recovery** (all publishers or reviewers gone, or a grant made in error): open a window, revoke or grant,
  close it. Revocation applies on the next request.
- **Limits:** the same secret also approves staff accounts and provisions receptionists (pre-existing,
  `authController`); those calls are now constant-time but are not time-boxed. Time-boxing them, or replacing
  the secret with an admin role, is backlog. Make `knowledge_audit_log` append-only with database privileges
  (grant the app user INSERT and SELECT only on it) when deploying.

