# Gap Analysis — 2026-12-22

End-to-end check of errors and gaps in the software and the project, after PR #1 merged (`7ac42f5`).
Every finding below was checked against the code or a command run on 2026-12-22. "Fixed" items are in DEC-093 and DEC-094.

## 1. How it was checked

| Check | Result |
|---|---|
| `python -m pytest cds_module/ multilingual_module/tests/ rag_module/tests/ -q` | 386 passed, 2 skipped |
| `node tests/run_all_tests.js` (test DB, backend 5001, after the mysql2 upgrade) | 17/17 suites passed |
| `npm audit --omit=dev` frontend / backend | 0 / 1 high (mysql2) → 0 after the fix |
| `pip-audit` on `requirements.txt` pins, and on the installed environment | see §3, item 6 |
| `npx eslint src` (frontend) | 41 problems (29 errors, 12 warnings), see §3, item 13 |
| Claims in FINAL_GOAL.md traced to their scripts and git history | see §2, item 1 |
| Gaps in `docs/HOSPITAL_READINESS_AUDIT.md` re-checked against current code | see §3 |
| Browser: API timeout with a proxy that never answers; emulator: WebView storage wipe | see §2 |

## 2. Errors found and fixed

| # | Error | Fix | Evidence |
|---|---|---|---|
| 1 | FINAL_GOAL.md reported **"98.4% Hit@5, MRR 0.94"** retrieval. It first appeared in a documentation table (`b805e7f`); the cited script runs one query and computes neither metric. No data produces it. | Marked "not measured" with a TODO for a gold-labelled retrieval set. Do not cite it in the paper. | DEC-094 |
| 2 | FINAL_GOAL.md cites `scratch/profile_prescription_safety_paths.js` for the 12.59 ms latency; the script was deleted. | Marked "measured once, cannot be re-run, TODO re-measure". | DEC-094 |
| 3 | Backend `mysql2` 3.24.4: GHSA-f763-mv98-7rv9 (high). Exploitable only under `NO_BACKSLASH_ESCAPES`, which this project does not set. | ^3.27.0. Its new default refuses to fetch MySQL's RSA key without TLS, which broke start-up; opt-in for loopback hosts only. | 17/17 suites; DEC-094 |
| 4 | Android could lose the session (DEC-088): WebView localStorage is transient on Android (Capacitor storage guide). | Session keys also kept in native Preferences, restored at start, cleared at sign-out. | Emulator flow 18 with a control; DEC-094 |
| 5 | Timeout messages said "60 seconds" / ">60s" for a 90-second wait. | Message uses the real wait. | `tests/unit/test_api_timeout.mjs` (in CI); DEC-093 |
| 6 | Release APK could not be signed (no signing config). | Signs when the git-ignored `keystore.properties` exists. | DEC-093 |
| 7 | Stale numbers: "14 integration suites", "DEC-001 through DEC-013". | Updated. | — |

## 3. Open gaps, with the solution for each

Ordered by risk. "Owner" means it needs your decision, credentials or people, not code alone.

| # | Gap | Why it matters | Solution | Owner? |
|---|---|---|---|---|
| 1 | **No clinical validation.** Interaction rules, severities and advice are "not clinician reviewed"; the pharmacist sheet (`docs/clinical_review/`) has 0 of 8 rules and 0 of 73 pairs decided. | Blocks any clinical use. | Get the sheet back from a pharmacist; mark each rule reviewed; re-run `evaluation/run_answer_facts.py`. | Yes |
| 2 | **No measured retrieval quality.** Only answer-level checks exist (`evaluation/results/answer_facts_*`), written by the developer. | The paper needs a real number. | Build ≥100 gold-labelled questions (answerable, unanswerable, multilingual) with gold chunk ids; one script that writes recall@k / MRR to a dated JSON; ideally questions written by a clinician. | Partly |
| 3 | **Regulatory status not assessed.** Clinical decision software may be a medical device under CDSCO (India). | Legal blocker for deployment. | Write an intended-use statement; check the CDSCO medical device software classification; keep it "decision support, clinician confirms". | Yes |
| 4 | **Migration 014 not on `rag_healthcare`.** It only adds (one role value, four tables); rollback refuses while pharmacists exist. | Knowledge management and the pharmacist role do not work on the primary DB. | Back up (`scripts/db_backup.py backup`), then apply `migrations/014_create_knowledge_management.sql` with your DB credentials. The runner refuses the primary DB by design. | Yes |
| 5 | **No HTTPS backend; no release key.** | Release APK cannot reach a backend; cannot be installed as a release. | Deploy Express behind TLS (reverse proxy with a certificate); build with `VITE_API_BASE_URL=https://…`; create the key with the `keytool` command in `docs/ANDROID_WEB_INTEGRATION.md`. | Yes |
| 6 | **`requirements.txt` does not match the tested environment.** 54 of 79 pins differ from the installed versions the tests ran on (e.g. fastapi 0.115.0 pinned vs 0.138.2 installed, numpy 1.26.4 vs 2.4.6, torch 2.11.0 vs 2.6.0). Pinned versions carry advisories (starlette 0.37.2: 8; urllib3 2.6.3: 5; python-multipart 0.0.9). The installed environment carries fewer (jinja2 3.1.5, urllib3 2.7.0, python-multipart 0.0.22, torch 2.6.0). CI installs only pytest and pydantic, so a fresh install is never tested. | A fresh install gets an untested, more vulnerable stack. | Create a project virtual environment, pin it to the tested versions with the patched releases of jinja2/urllib3/python-multipart/starlette, re-run all suites and the frozen-RAG benchmark, then regenerate `requirements.txt`. Upgrading torch touches the frozen embeddings/reranker: needs a before/after benchmark. | Yes (changes your Python environment) |
| 7 | **Translations not reviewed** (400 strings × 3 languages). | Patients act on these messages. | `docs/translation_review/ui_translation_review.xlsx` to a native speaker per language. | Yes |
| 8 | **Booking hours vs doctor schedules.** Booking accepts only Mon–Sat 09:00–17:00; doctors can save "available" slots on any day/time (no start < end check either). | Sunday/evening slots look bookable but are refused. | Decide: (a) bookings follow each doctor's schedule, or (b) schedules marked available must sit inside clinic hours (other activities free). Add a start < end check either way. | Decision |
| 9 | ~~**Staff approval has no screen.**~~ **Fixed (DEC-095):** receptionist "Staff Approvals" page. The fix also found that the theme never defined `primary`, so 174 `bg-primary`/`text-primary` uses rendered transparent. Fixed in the same change. | — | — | — |
| 10 | **Override justification is merged into prescription notes the patient sees.** | Clinician reasoning exposed to the patient. | Decide whether it is patient-visible; if not, store it in a separate column shown to clinicians only. | Decision |
| 11 | **Security hardening.** Password policy 8 characters only; rate limiting on auth routes only; no account lockout; no external penetration test. | Brute force and abuse outside auth. | Min 12 characters with a breached-password check; lockout after N failures with audit; rate limit CDS and upload routes; an external test before deployment. | Partly |
| 12 | **Operations.** Backups not scheduled, not off-site, not encrypted; logs console only; no alerting, metrics or load test; one Windows machine. | Data loss and silent outages. | Windows Task Scheduler for `db_backup.py backup` + `verify`, encrypted copy off-site; log to file with rotation; uptime check on `/health`; a load test (e.g. k6) on dashboard and CDS. | Partly |
| 13 | **ESLint: 29 errors.** 19 `set-state-in-effect`, 5 empty `catch {}`, 4 fast-refresh exports, 1 useless assignment; 12 missing-dependency warnings. | Style rules of the newer React hooks plugin; no runtime failure found from them. Empty catches hide errors. | Fix the empty catches (log or comment why ignored); leave the rest or turn the rule to "warn" until those components are touched. | No |
| 14 | **60 of 74 Node test files are not in the runner** (mostly `scratch/` history). | Unknown which still pass; dead weight. | Run each once; move passing, still-relevant ones into `tests/` and the runner; delete the rest in one reviewed commit. | No |
| 15 | **CI runs a small subset** (2 Python files, 2 Node unit tests, frontend build). | Regressions in the full suites are caught only locally. | CI job with a MySQL service container and a small synthetic data fixture; or a scheduled self-hosted run. | Partly |
| 16 | **Corpus is US-label only** (DailyMed/MedlinePlus); Indian-only medicines are refused. | Coverage for Indian practice. | Licensing decisions in `docs/INDIAN_SOURCE_RESEARCH.md` (NFI needs written IPC permission); add via the knowledge workflow. | Yes |
| 17 | **Teleconsultation blocked** (needs LiveKit URL/key/secret). | Feature unusable. | Configure LiveKit (cloud or self-hosted) or hide the feature. | Yes |
| 18 | **Password reset / activation delivery** needs `OUT_OF_BAND_DELIVERY_WEBHOOK_URL` in production (links are not shown outside dev, correctly). | Patients cannot reset passwords in production. | Point the webhook at an email/SMS provider. | Yes |
| 19 | **Fresh clone lacks the data** (FAISS index, most of `data/corpus_real`). | Not reproducible without the rebuild steps. | Documented in `docs/REBUILD_DATA.md`; add a checksum check to it. | No |

## 4. What was not checked

- No external penetration test, load test or concurrency test.
- Android was tested on one emulator image (Pixel 8, Android 15), not on physical devices.
- The frozen RAG benchmark was not re-run (no RAG code changed).
- `pip-audit` reads public advisory databases; the installed-environment audit covered the project's 80 listed packages only.

## 5. Status after DEC-096 to DEC-100 (same day)

Final verification (§1 above records the morning run): `node tests/run_all_tests.js` 21/21; Python suites 388 passed, 2 skipped on the pinned `requirements.txt`; GitHub CI (`unit`, `integration`, Vercel) all green at `61d0119`.

| # | Gap | Status |
|---|---|---|
| §2.1–2 | Unsourced 98.4% / 12.59 ms | **Replaced by measurements**: screening latency (DEC-098), retrieval and answer/abstain (DEC-099). |
| 1 | Clinical validation | **Open, owner.** Unchanged: the pharmacist sheet is not returned. |
| 2 | Retrieval quality | **Measured, developer-written set** (DEC-099/100): frozen index R@3 0.967 reranked; label path 39/39 answered, 10/10 abstained, 34/39 from the asked section. A clinician-written or reviewed set is still needed for the paper. |
| 3 | Regulatory status | **Open, owner.** |
| 4 | Migration 014 (now also 015) on `rag_healthcare` | **Open, owner.** The backend refuses to start on a DB without 015 (preflight). |
| 5 | HTTPS host, release key | **Open, owner.** |
| 6 | `requirements.txt` | **Fixed (DEC-100)**: frozen from the tested environment, patched; only torch 2.6.0 still has advisories (owner's choice); frozen retrieval identical before/after. |
| 7 | Translations | **Open, owner.** |
| 8 | Booking hours vs schedules | **Fixed (DEC-096)**: clinic hours win; start < end enforced. |
| 10 | Override note visible to patients | **Fixed (DEC-096)**: separate column, hidden from patients. |
| 11 | Security hardening | **Mostly fixed (DEC-097)**: 15-character minimum (NIST SP 800-63B-4), small blocklist, lockout, CDS/upload limits. Open: a full breached-password list, an external penetration test. |
| 12 | Operations | **Partly fixed (DEC-100)**: encrypted, off-site, restore-verified backups with a scheduler script; service logs to rotated files; a truthful `/health`. Open: register the task (owner), uptime alerting, load test, single machine. |
| 13 | ESLint | Empty catches **reviewed, kept** (best-effort cleanup). The other rules are unchanged. |
| 14 | Orphan tests | **Listed** in `docs/testing/ORPHAN_TESTS.md` (100 files, 9 stale); not deleted, per the owner's rule. |
| 15 | CI subset | **Extended (DEC-100)**: `integration` job builds the DB from empty and runs 8 suites; verified locally, GitHub run pending a push. The gateway suites still need the local data. |
| 16–18 | Indian sources, LiveKit, delivery webhook | **Open, owner.** |
| 19 | Data checksums | **Fixed (DEC-100)**: `docs/data_checksums_2026-12-22.txt`. |

### Owner checklist (things only you can do)

1. **Pharmacist review**: send `docs/clinical_review/` (8 rules, 73 pairs); a clinician to review `evaluation/datasets/retrieval_gold_v1.json`.
2. **Translations**: send `docs/translation_review/ui_translation_review.xlsx` to a native speaker per language.
3. **CDSCO**: write the intended-use statement and check the software classification.
4. **Primary DB** (done 2027-01-01, DEC-118): back up, then apply migrations 014 and 015 with your credentials (the runner refuses `rag_healthcare`):
   `python scripts/db_backup.py backup --db rag_healthcare`, then run the two `.sql` files in `migrations/` with the MySQL client.
5. **Scheduled backups**: the three one-time steps at the top of `scripts/register_backup_task.ps1` (login path, `keygen`, register).
6. **HTTPS and release key**: deploy behind TLS (`deploy/`), then the `keytool` step in `docs/ANDROID_WEB_INTEGRATION.md`.
7. **Accounts**: LiveKit; an email/SMS provider for `OUT_OF_BAND_DELIVERY_WEBHOOK_URL`.
8. **Licensing**: the Indian source decisions in `docs/INDIAN_SOURCE_RESEARCH.md`.

## 6. Merged status (2026-12-22)

- PR #3 merged into `main` as `a439e5c` (7 commits: DEC-096 to DEC-100, the CI fix `61d0119`, the docs fix `bd4da94`). The merged tree is identical to the PR head.
- GitHub CI on `main` at `a439e5c`: `unit` and `integration` passed.
- Primary `rag_healthcare`: table files unchanged; migrations 014 and 015 **not applied** (owner approval required).

**Remaining, owner only:**
1. Done 2027-01-01 (DEC-118, migrations 014 to 017): Back up `rag_healthcare`, then apply migrations 014 and 015.
2. Register the backup task.
3. Clinical review (pharmacist sheet, retrieval gold set).
4. Translation review.
5. CDSCO assessment.
6. HTTPS host and release key.
7. LiveKit and an email/SMS provider.
8. Indian source licensing.
9. An external penetration test.

**Remaining, technical (not in PR #3):**
- transformers 5.25.0 and a torch upgrade, each with a before/after `evaluation/run_retrieval_eval.py` run;
- the npm `tar`/`plist`/`glob`/`minimatch` alerts from `@capacitor/cli` (Android build tooling) and `nodemon` (dev);
- uptime alerting and a load test;
- cleanup of `docs/testing/ORPHAN_TESTS.md`.
