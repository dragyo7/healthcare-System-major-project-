# Knowledge Management Module — Design and Implementation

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
  compare) on `/api/knowledge/grants`, so no web account can grant itself anything. Revocation is immediate:
  grants are read from the database on every request.

## 5. Two-person rule

1. A contributor creates a draft (URL on a trusted publisher, or an uploaded saved HTML page) and submits it.
   Drafts that fail validation cannot be submitted.
2. A reviewer with the matching scope, who is **not the author**, approves or rejects with a note (≥10 characters).
3. A holder of `knowledge.publish` who is **not the author** publishes. Publication requires status `approved`
   and a recorded reviewer, re-validates, and refuses a draft whose text hash changed after review.
   (The reviewer may also publish if granted `knowledge.publish`; the author never can.)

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
