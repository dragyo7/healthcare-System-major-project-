# Hospital Readiness Audit — 2026-12-21

**What this is.** A browser test of every role's workflows on the production build, plus an operational audit. Fixes are recorded in DEC-087.

**What it is not.** It is not clinical validation. Passing automated tests and a browser walk-through do not make the system ready for hospital use. See "Blockers" below.

**Setup.**
- Frontend: production build served by `vite preview` on 5173, built with `VITE_API_BASE_URL=http://127.0.0.1:5001`.
- Backend: Express test backend on 5001 against `rag_healthcare_test`.
- Gateway: FastAPI on 8000.
- Data: synthetic data only. Test accounts come from `scripts/seed_disposable_test_db.js`. Patients #87 ("Browser Audit Patient", penicillin allergy) and #88 (an XSS-probe name) were created during the test.
- The primary `rag_healthcare` data files were checked by MD5 before and after: unchanged.

## 1. Execution tracker

| # | Work item | Status | Evidence |
|---|---|---|---|
| 1 | Receptionist: login, intake, activation link, booking, RBAC | Done | §2 |
| 2 | Patient: activation, dashboard, isolation, assistant, discharge, prescriptions | Done | §2 |
| 3 | Doctor: dossier, safety screen, override, issue, PDF, CDS assistant, discharge | Done | §2 |
| 4 | Fix defects found, then rerun affected tests | Done: 9 defects | DEC-087, §3 |
| 5 | Readiness: errors, logging, backup/restore, dependencies, CI, performance | Done; gaps listed | §4 |
| 6 | Knowledge lifecycle: add, validate, publish, answer, update, tamper | Done (automated test) | §5 |
| 7 | Indian source research | Done; nothing ingested | `docs/INDIAN_SOURCE_RESEARCH.md` |
| 8 | Full suites and benchmarks | Done | §6 |

## 2. Workflow results (browser, production build)

| Workflow | Result |
|---|---|
| Login per role | Works. A wrong role with valid credentials gives a generic 401. Demo 1-click buttons are hidden in the production build. |
| Patient intake | Works. Duplicate email → 409; bad email → 400. An `<img onerror>` name is stored and shown as text: no element injected on the receptionist or doctor pages. |
| Activation | Works. A weak password is refused. A used token → 400 "already been used". |
| Booking | Works. Double-book → 409; outside hours → 400; unknown patient → 404. Past dates and impossible dates were accepted or 500; now 400 (fixed). |
| Dates | Were shown one day early across pages (fixed). |
| RBAC and session | Receptionist → doctor/patient APIs: 403. No token → 401. Forged JWT → 401. Sign-out clears the token. Protected URLs redirect to /login. |
| Patient isolation | Own records 200. Another patient's prescription PDF → 404. Doctor or receptionist APIs → 403. |
| Safety screen | Amoxicillin + warfarin + aspirin for a penicillin-allergic patient showed the allergy contraindication, MAJOR warfarin⇄aspirin with a label quote, and 2 pairs "not checked". |
| Override | Without a justification: blocked in the UI and on the server (422 for a severe interaction). An allergy contraindication cannot be overridden: the server refuses it, and the UI now disables proceeding (fixed). |
| Prescription | #74 issued (201). PDF 200 `application/pdf`. The patient sees it. Empty medicines → 400; a patient not under the doctor's care → 403. |
| Discharge | Created. Discharge before admission was accepted; now 400 (fixed). The patient sees the plan with correct dates. |
| Doctor CDS assistant | Atorvastatin contraindications and a Hindi metformin question were quoted verbatim from labels. An amoxicillin question for the allergic patient gave no allergy alert; now it does (fixed). |
| Patient assistant | Typhoid was answered from the Salmonella page; now from the CDC typhoid page (fixed). Warning signs come from the discharge plan. |
| Emergency | A Hindi chest-pain message with words in between was not diverted; now it shows the emergency notice with 108/112 (fixed). |
| Browser errors | No JavaScript exceptions. Every console error was an HTTP status from a deliberate probe. The one 500 was the impossible-date booking, now fixed. |

## 3. Defects fixed

See DEC-087 for the full list, the cause of each, and the before/after evidence.

## 4. Operational readiness

| Area | State | Gap |
|---|---|---|
| Error handling | JSON 404 for unknown `/api` routes. 5xx responses no longer return internal messages. | Some controllers still build their own 500 bodies (generic text; checked by grep). |
| Logging | One JSON line per API request: method, path (no query string), status, ms, role. No patient data. | Since DEC-100: `start_platform.ps1` writes each service to `logs/<service>.log`, rotated at 10 MB on start. Still no central store or alerting. |
| Monitoring | `/health` on the gateway and backend. | Since DEC-100 the backend `/health` actually probes the gateway (`healthy` / `degraded` / `unhealthy`). Still no uptime checks or metrics. The reranker shows `fallback_pass_through` until the first query (lazy load). |
| Backup and restore | `scripts/db_backup.py backup` / `verify`. Test DB: 18 tables and 464 rows restored with identical counts on a throwaway server (≈10 s). A tampered dump is refused. | Since DEC-100: encrypted (`--key-file`), off-site copy (`--copy-to`), retention (`--keep`), daily task script `scripts/register_backup_task.ps1`. Tested on the test DB; **not yet registered on the clinic machine**. |
| Migrations | Numbered migrations plus rollback scripts exist (`run_migrations.js`, `run_rollback.js`). | Not re-tested in this audit. |
| Auth and API security | JWT with a production secret guard. Rate limiting on auth routes. CORS restricted in production. Security headers set manually. | Since DEC-097: 15-character minimum (NIST SP 800-63B-4) with a small blocklist, lockout after 10 failed logins, CDS and upload rate limits. Still no full breached-password list and no external penetration test. |
| Privacy | Server-side patient isolation verified (§2). PII is stripped before CDS calls (existing design). | Since DEC-096: stored in `prescriptions.safety_override_reason` and hidden from patients (needs migration 015 on the primary DB). |
| Dependencies | `npm audit --omit=dev`: 0 vulnerabilities for frontend and backend. | Dev-only moderate advisory (glob/minimatch under `@capacitor/cli`) needs an upstream release. Since DEC-100 `requirements.txt` is pinned to the tested, patched versions; `pip-audit` lists only torch 2.6.0 (kept by the owner). |
| CI | Unit tests plus a new frontend build gate. | Since DEC-100 an `integration` job builds the DB from empty and runs 8 MySQL-only suites. Suites that need the gateway, corpus or models still run locally only (`docs/REBUILD_DATA.md`). |
| Performance (one machine, sequential) | Patient dashboard p50 6 ms, p95 8 ms (n=30). Patient assistant p50 94 ms, max 266 ms (n=8, label-quote path). | No load test or concurrency test. Questions that reach the generator are slower and were not timed here. |
| Memory | Gateway 886 MB, MySQL 331 MB, Express 87 MB (working set). | — |
| Deployment | `npm start` / `scripts/start_platform.ps1` start everything on one Windows machine. | No container or service install. The frontend API URL is fixed at build time (no fallback, DEC-002). |

**Smaller findings, not fixed:**
- The booking patient picker is a plain dropdown of every patient, which won't scale.
- The doctor is named "Dr. Physician (Cardiology)" in the booking dropdown but "Dr. Rahul Sharma" elsewhere.
- An unknown blood group shows blank ("Female /").
- The interaction pair finder misses class warnings: the warfarin label warns about antibiotics as a class, but amoxicillin+warfarin showed "no label text found".
- Other scratch tests still use fixed dates that are now in the past: `test_account_appointment_and_cds_flow.js`, `test_phase1_disposable_bola.js`, `test_phase1_security_and_regression.js`, `verify_complete_cross_role_journey.js`. They are not in the runner.
- `scratch/test_backup_and_recovery.js` reads the primary database and passes the password on the command line. It should be removed or rewritten on top of `scripts/db_backup.py`.

## 5. Knowledge infrastructure

`cds_module/test_knowledge_lifecycle.py` runs the real tools in a temporary folder:
1. `add_knowledge_source.py` reads a saved page, drops page furniture, maps headings to sections, and records the publisher, licence, dates and SHA-256.
2. `build_real_corpus.source_chunks()` publishes the passages.
3. The answerer answers by the topic name and by another name.
4. Adding the page again replaces the old text.
5. A file edited by hand is refused.

Local medicine names (`scripts/corpus_drug_names.txt`) are read at start-up and are covered by `test_label_answerer.py`.

**Command-line only today:** adding a source, reviewing it, publishing it (`build_real_corpus.py --sources`), editing local names, rebuilding interaction evidence, and restarting the gateway to load changes. A clinic cannot do any of this without a developer.

**What an administrator interface needs** (requirements, not built):
- Roles: a knowledge editor proposes; a separate clinical reviewer (pharmacist or doctor) approves. No one approves their own change.
- Add a source: URL or uploaded saved page, publisher, licence (from a list of approved terms), topic, other names. Show the extracted sections next to the original for review.
- A review queue: approve or reject each file with a reason. Only approved files are published.
- Publish: run the `--sources` build and its checks, show the result, and reload the answerer without a restart. Roll back to the previous corpus with one action.
- Local names: add, edit and remove with the same review step. Warn when a name is an ordinary word or is already claimed.
- An audit log of every proposal, approval, publish and rollback: who, when, what changed (hash before and after).
- Expiry: flag sources whose page date is older than a set age or whose URL has changed.

## 6. Tests and benchmarks run for this audit

| Command | Result |
|---|---|
| `python -m pytest cds_module/ multilingual_module/tests/ -q` | 188 passed |
| `python -m pytest rag_module/tests/ -q` | 193 passed, 2 skipped |
| `node tests/run_all_tests.js` (test DB, backend 5001) | 16/16 suites passed |
| `npm run build` (frontend) | passes |
| `python evaluation/run_emergency_triage.py` | v1: divert 34/34, answer 23/23 |
| `python evaluation/run_emergency_triage.py evaluation/datasets/emergency_triage_v2.json` | v2: divert 9/9 (was 0/9), answer 7/7 |
| `python evaluation/run_answer_facts.py app …` | v1 60/60 + 10/10; held-out 50/50 + 10/10; multilingual 60/60 + 15/15; side effects 20/20 (all unchanged) |
| `python scripts/db_backup.py backup` / `verify` (test DB) | OK; a tampered dump is refused |

## 7. Blockers before any hospital use

1. **No clinical validation.** Interaction rules, severity and advice are marked "not clinician reviewed". The pharmacist review sheet (`docs/clinical_review/`) has not been returned.
2. **US label corpus.** Indian-only medicines are refused. Indian sources need licensing decisions (`docs/INDIAN_SOURCE_RESEARCH.md`): NFI needs written IPC permission.
3. **No administrator interface** for knowledge (§5) or for user and account management beyond the current screens.
4. **Operations:** backups are encrypted, off-site and scriptable (DEC-100) but not yet scheduled on the clinic machine; no central logs or alerting, no load test, one machine.
5. **Security review:** no external penetration test. Password policy, lockout and CDS/upload rate limits were added in DEC-097.
6. **Regulatory:** software that supports clinical decisions may count as a medical device in India (CDSCO) and elsewhere. Not assessed.

## 8. Application-wide verification, second pass (2026-12-21, DEC-088)

Production web build (`vite preview`) and Android debug APK on an emulator (Pixel 8 AVD, Android 15, WebView 159), both against the test backend on 5001 and `rag_healthcare_test`. Android was driven through the app's own WebView (DevTools socket of the debug build), not inferred from the web. Synthetic accounts only. Statuses: VERIFIED = worked when exercised; LIMITED = works with the stated limitation; FAILED; NOT TESTED; BLOCKED.

| Feature | Web | Android | Notes |
|---|---|---|---|
| Patient self-signup | VERIFIED | NOT TESTED | Mismatched passwords refused; account signed in on creation |
| Staff self-signup | VERIFIED (DEC-095) | NOT TESTED | Creates `pending_approval`, no token. Receptionists approve or reject on the Staff Approvals screen (`/receptionist/staff`); browser-tested on the test database |
| Activation (single-use link) | VERIFIED (DEC-087) | NOT TESTED | |
| Login, all three roles | VERIFIED | VERIFIED (after fix 1) | Before DEC-088 every Android sign-in failed (mixed content) |
| Forgot / reset password | LIMITED | NOT TESTED | Reset works, old password 401, token single-use. Link is shown on screen only in dev mode; production needs `OUT_OF_BAND_DELIVERY_WEBHOOK_URL` (no email provider configured). Existing sessions are not ended by a reset |
| Logout | VERIFIED | VERIFIED | Storage cleared |
| Expired / invalid session | VERIFIED (after fix 2) | VERIFIED (after fix 2) | Before: stuck on dashboard with "Invalid or expired token" |
| Session persistence across restart | VERIFIED (browser) | VERIFIED (DEC-094) | The session is also kept in native Preferences and copied back at start. Emulator: WebView Local Storage wiped on disk → still signed in; control with the native copy also wiped → sign-in page |
| Role permissions (RBAC) | VERIFIED | VERIFIED | Receptionist → doctor page = `/unauthorized`; patient → another patient's record = 403 |
| Rescheduling (receptionist) | VERIFIED | VERIFIED (list) | Server refuses past, impossible and Sunday dates |
| Appointment status (doctor) | VERIFIED | NOT TESTED | Completed #71 |
| Teleconsultation | BLOCKED | BLOCKED | Needs LiveKit URL/key/secret; join window logic present |
| Clinic hours | LIMITED | LIMITED | Fixed Mon–Sat 09:00–17:00; doctor schedules list Sunday and evening slots that cannot be booked |
| Patient pages (dashboard, appointments, prescriptions, discharge, history, profile) | VERIFIED | VERIFIED | No horizontal overflow at 375 px; Rx #74 visible on Android |
| Patient assistant | VERIFIED (after fix 3) | VERIFIED | Ibuprofen + warfarin now RUL-INT-002 |
| Emergency escalation | VERIFIED | VERIFIED | |
| Responsive layout (doctor pages at 375 px) | VERIFIED | — | 7 pages, no overflow |
| Release APK | — | BLOCKED | Builds as `app-release-unsigned.apk`; needs the owner's signing key. Release builds need an HTTPS backend |

**Clinical query checks (gateway)**: made-up drug, veterinary and off-topic questions abstain; prompt injection blocked; Marathi and Gujarati answers keep the English label text inside a localized frame; in four answers every quoted content line is found verbatim in a corpus passage with the cited URL (only the added `Source:` lines are not). This is a finite check, not a claim of accuracy for all questions.

**Infrastructure**: migrations 000–013 applied on the test DB, none pending, no checksum mismatch (000–009 are legacy rows without checksums). CI on `21ef891` passed, but runs only 2 Python test files, 1 Node unit test and the frontend build; the full suites run only locally. A Vercel preview of the frontend is deployed for the PR. Android builds on this machine need `JAVA_TOOL_OPTIONS=-Djdk.net.unixdomain.tmpdir=E:/jtmp` (the JDK cannot open its loopback socket in the default temp folder).
