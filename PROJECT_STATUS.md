# PROJECT_STATUS.md — Living State & Verification Snapshot

> **Update (2026-12-31, DEC-106).** The app no longer uses the 2,204-passage template index described in this document. All retrieval runs on the real passages in `data/corpus_real` (40,490: DailyMed 36,745, MedlinePlus 3,577, CDC 46, Government of India 122). The old index stays on disk only to reproduce earlier measurements.

> **Status Reference**: Authoritative Living Project Status
> **Repository**: `dragyo7/healthcare-System-major-project-`
> **Current Branch**: `main`
> **Snapshot Timing**: header and §1 to §2 history from 2026-12-02; latest check 2026-12-22, below. (2026-12-02: Primary `rag_healthcare:5000` migrated `000`–`013` & seeded with Synthea FHIR R4 cohort; isolated `rag_healthcare_test:5001` cleanly reset; CDS DDI isolation + missed-dose fail-closed gate + Saved History + OCR E2E fixes applied)
> **Active Services Status**: Runtime configured for MySQL (`3306`, `rag_healthcare`), FastAPI (`8000`), Express (`5000` default / `5001` isolated test), and Vite (`5173`).
> **Frozen RAG Implementation Baseline**: Commit `497a547` (V2.10 Hard-Frozen, 2,204 chunks, 193 pass, 2 skip, 0 fail). Since DEC-106 the app searches the 40,490 real passages instead.
> **Candidate Bundle Target**: Opt-in candidate bundle `candidate-v2.12.4-batch2-amox-suspension-548` (548 chunks) activated strictly via `x-cds-corpus-target: candidate`.
> **Architecture Note**: Single-port unified entry on port 5173 (`/doctor`, `/patient`, `/receptionist`, `/activate`, `/reset-password`) per DEC-013, DEC-034, DEC-046.
> **Engineering Governance**: Governed by DEC-001 through DEC-120 and `FINAL-CDSS-VERIFICATION-008`.
> **Release Gate Verdict**: **STAGING-READY (SYNTHETIC ENVIRONMENT)**: 12/12 fresh holdout pass (100% phrase/citation assertions), 24/24 regression pass (100%), 8/8 cross-product and DDI isolation pass (100%), 20/20 multi-role E2E pass (100%), 20/20 activation/RBAC pass (100%), 27/27 route auth matrix pass (100%), 4/4 frontend production builds 0 errors. Latencies clearly disambiguated: in-process component and concurrent benchmarks (Reranker p50: 189.28ms, p95: 368.34ms; Concurrent 3-Worker Warm p95: 1.391s in-process) vs authenticated HTTP round-trip times through Express (Single-User Warm p95: 1.402s; Fresh Holdout Warm p95: 2.225s, all well under 5.0s SLA). Networked staging stays blocked pending HTTPS, out-of-band activation delivery, and a least-privilege staging database account.

> **Latest measurements (2027-01-01, DEC-119)**: retrieval, answers, refusals, generator and response time on the live 40,490 passages: `docs/RAG_EVALUATION.md`. Primary `rag_healthcare` is at migration 017 since DEC-118; older lines below that say 013 or "not applied" are history. Not clinical validation.

> **Latest audit (2026-12-21, DEC-087)**: browser test of all three roles on the production build against the test DB, and an operational readiness audit: `docs/HOSPITAL_READINESS_AUDIT.md`. Nine defects fixed. Not clinical validation; the blockers to hospital use are listed there.

> **Latest merge (2026-12-22)**: PR #3 (DEC-096 to DEC-100) merged into `main` as `a439e5c`. GitHub CI on `main` passed (`unit`, `integration`). Verified before merge: `node tests/run_all_tests.js` 21/21; Python suites 388 passed, 2 skipped on the pinned `requirements.txt`. **Primary `rag_healthcare` is unchanged: migrations 014 and 015 are NOT applied** (the backend refuses to start on it until 015 is, and since DEC-110 until 016 is). Not clinical validation; human-action blockers in `docs/GAP_ANALYSIS_2026-12-22.md` §6.

> **Latest check (2026-12-22, `main` at `5479079` plus uncommitted doc and test fixes)**: Python 388 passed, 2 skipped (RAG 193, CDS 151, multilingual 44); knowledge ingestion 14 passed; all 21 Node suites passed (20 in one run; the knowledge suite, 81 checks, on a re-run with the data folder that matches the test DB); prescription save safety 11 passed after its stale assertion was updated for DEC-096; frontend builds; corpus check passed (40,490 passages). Not re-run: browser, Android, answer benchmarks. The older per-suite counts in §2 are history.

---

## 1. Verified vs. Reported Subsystem Status

| Subsystem / Layer | Implementation Status | Verification Standard | Evidence & Notes |
| :--- | :---: | :---: | :--- |
| **Unified Frontend (Port 5173)** | Complete | **Verified** | Single React 19 + Vite 8 SPA branded "CDSS Healthcare" (DEC-082), with a 2-column emerald sign-in hero. Houses Doctor, Patient, Receptionist, and Activation routes. Dynamic 4-language support (`en`, `hi`, `mr`, `gu` across 372 keys). Builds cleanly (`0 errors in 891ms`). Real browser journeys verified. |
| **Express EHR Gateway (Port 5000/5001)** | Complete | **Verified** | Server-side RBAC, BOLA isolation, Zero-PII sanitization, PDFKit prescription generation, and offline OCR coordination. Zero fallback secret; anti-self-approval enforced. |
| **FastAPI CDS Gateway (Port 8000)** | Complete | **Verified** | Centralized clinical orchestrator (`POST /cds/evaluate`, `POST /cds/screen-prescription`). Stripped of PII. Discharge care directive grounding & doctor dossier integration verified. |
| **Prescription PDF Generation** | Complete | **Verified** | Generates real, styled outpatient prescription PDFs with St. Mary Hospital header, prescriber credentials, medication tables, and CDSS attestation stamp (%PDF- byte validated). |
| **Post-Discharge Care Grounding** | Complete | **Verified** | Ordinary recovery questions and paraphrases use the authenticated patient's saved discharge plan first. Missing plans abstain with zero citations; browser verified for one patient with and one without a plan. |
| **MySQL Database (Port 3306)** | Complete | **Verified** | 22 tables after 16 forward migrations (`000` to `015`; counted on `rag_healthcare_test`, 2026-12-22). Primary is at `013`, 18 tables. Relational EHR data strictly separated from vector storage. Primary DB `rag_healthcare` preserved 100% untouched. |
| **Label-Quote Knowledge Base** | Complete | **Verified** | `data/corpus_real`: 40,490 verbatim passages (711 FDA labels, 1,014 MedlinePlus topics, 5 CDC clinical pages, 5 Government of India guidelines). Build check verifies every passage against its source file. Clinics add names, medicines and source pages without code changes (`docs/CLINIC_KNOWLEDGE_GUIDE.md`, DEC-086). NLEM 2022 coverage 294/365. |
| **Hybrid search and quoting** | Complete | **Measured** | Dense + BM25, RRF and a cross-encoder over 40,490 real passages; quotes up to 3 or refuses (DEC-106). Results and gaps: `docs/RAG_EVALUATION.md`. The older generating pipeline (TinyLlama) remains behind `/chat`, which the web app does not call. |
| **Deterministic Medication Safety** | Complete | **Verified** | Evaluates 8 interaction rules quoted from DailyMed labels (quote verified against the label; **not clinician reviewed**) and allergy classes. In-process p95 ≤ 8.3 ms (2026-12-22). The SIDER side-effect file is empty and unused. Passes its own deterministic safety suite. |
| **Decoupled Allergy Hard Stop** | Complete | **Verified** | Documented patient allergies (and cross-reactive classes) return HTTP 422 with `cannot_override: true` across all persistence paths (DEC-016). This applies to recognised medicine names; an unrecognised one needs a written reason (DEC-103). |
| **Evidence-Backed Alternative Engine**| Complete | **Verified** | DailyMed-backed alternative suggestions with explicit evidence provenance (`FDA_LABEL_EXPLICIT_MENTION` vs `CLINICAL_CONSENSUS_INFERRED`). |
| **Indic Multilingual Engine** | Complete | **Verified** | Entity-preserving canonicalization and pre-verified safety templates for English, Hindi, Marathi, Gujarati across UI and RAG. 100% pass on 12/12 multilingual matrix. |
| **Prescription OCR Pipeline** | Complete | **Verified** | Local Tesseract.js with auto-orientation correction, magic byte validation, and strictly local traineddata assets (`gzip: false`). Enforces human clinician review invariant. |
| **Clinical Knowledge Ingestion** | Complete | **Verified** | 7-stage offline ingestion pipeline with fail-closed HMAC-SHA256 audit seals (`INGESTION_AUDIT_SECRET` required) and role authorization (DEC-017, DEC-018). |

---

## 2. Test Execution Evidence & Pass Rates

> **How to read this table (2026-12-30).** Most rows are older runs on developer-written tests and were not re-run on this date.
> A pass rate shows the software did what its tests expect. It is not medical accuracy.
> Retrieval and generation figures here use the template index and are replaced by `docs/RAG_EVALUATION.md` (2027-01-01).

| Test Suite / Runner | Target Boundary | Pass / Total | Exit Code | Verified Execution Notes |
| :--- | :--- | :---: | :---: | :--- |
| `python scratch/benchmark_retrieval_ablation.py` | Empirical Retrieval Pipeline Ablation (BM25 vs Dense vs Hybrid vs Hybrid+Cross-Encoder across 20 queries, Component Latency Profiling & Concurrent Load) | **20 / 20 (100%)** | `0` | BM25 Alone: Recall@5=0.8235, MRR=0.5549, p50=1.74ms. Dense Alone: Recall@5=1.0000, MRR=0.8431, p50=15.26ms. Hybrid RRF: Recall@5=0.8824, MRR=0.7451, p50=15.93ms. Hybrid+Reranker: Recall@5=**1.0000**, MRR=**0.9020**, p50=**189.28ms**, p95=**368.34ms** in-process. Component breakdown: Retrieval=16.59ms (0.1%), Reranking=151.93ms (0.6%), Verification=0.67ms (0.0%), Answer Generation (CPU)=26,283.89ms (99.4%). Concurrent load (3 workers): 4.46 req/s, warm p95=**1,390.71ms** in-process (< 5.0s SLA target), 0 errors (DEC-066) |
| `python scratch/test_cross_product_isolation.py` | Cross-Product Isolation, Mention-Only Chunk Rejection, Conflicting Label Rows, Dynamic Patient DDI Resolution, Care Directive Abstention | **8 / 8 (100%)** | `0` | Verified Cefdinir returns abstained_policy with 0 citations; Amoxicillin (73 mL) vs Cephalexin (64 mL) 100% strict isolation (Cephalexin exists strictly as an isolated evaluation fixture); Warfarin mention-only chunk rejected; Conflicting rows isolated (83 mL vs 71 mL); Post-discharge care grounded via dynamic DDI rule RUL-INT-003 with Citations: ['RUL-INT-003']; Unrelated Metformin + Ibuprofen returns honest evidence gap (0 citations); Unindexed Zylophin-B returns honest evidence gap (0 citations); Missing saved care plan returns honest abstention (DEC-066) |
| `node scratch/test_fresh_holdout_audit.js` | Fresh Holdout Matrix (Unseen Numeric 150 mL Bottle, Cefdinir Cross-Product Isolation, Ambiguous Bare Strength, Multi-Turn Dialogue, Saved Care Plan, Unsupported Entity) | **12 / 12 (100%)** | `0` | Verified 110 mL water, Cefdinir honest gap (0 citations, 0 borrowing), Lipitor myopathy/rhabdomyolysis, discharge care directives, 100% phrase/citation assertions, 0 false abstentions, 0 errors, warm p95=2.225s |
| `node scratch/test_procedure_and_formulation_authenticated.js` | Authenticated Procedure, Formulation & Storage Matrix Across Doctor & Patient Roles (24 Scenarios) | **24 / 24 (100%)** | `0` | Verified water-first wording, two bottles ambiguity, bare strength ambiguity, all 4 mixing steps in order, DailyMed Table 3 row checks, cold start=14.519s, warm p50=0.042s, warm p95=1.402s |
| `powershell ./scripts/doctor.ps1` | Teammate Environment Portability & Service Readiness (14 Pre-flight Checks) | **14 / 14 (100%)** | `0` | Automated environment diagnostic verifying Node >= 18, Python >= 3.9, Git, MySQL 3306, FastAPI 8000, Express 5000/5001, Vite 5173, FAISS index, Synthea archive SHA-256, DDI rules, and HTTP probes |
| `node scratch/test_appointment_concurrency_and_conflicts.js` | Appointment Interval Validation, Operating Hours, Half-Open Interleaving & Multi-Resource Concurrency (12 Scenarios) | **23 / 23 (100%)** | `0` | Verified 09:00-17:00 Mon-Sat clinic hours, 15-120m bounds, `[start, end)` half-open intervals, rescheduling, BOLA ownership, and sorted multi-resource advisory locking (`['appt_doc_*', 'appt_pat_*'].sort()`) |
| `node scratch/run_live_acceptance_suite_24.js` | Live 24-Case Acceptance Suite (Doctor Info, Patient Discharge, Rx Safety, Security, Concurrency) | **25 / 25 (100%)** | `0` | 100% pass on all 24 acceptance cases + CONC-01 concurrency slot double-booking conflict (DEC-042) |
| `node scratch/test_staff_security_gap.js` | Staff Approval Security & Session Revocation (Zero Operator Secret Fallback, Anti-Self-Approval) | **9 / 9** | `0` | Rejects missing/empty secret, prevents doctor self-approval, enforces admin authorization (DEC-041) |
| `node scratch/test_phase3_express_bridge.js` | Express -> FastAPI CDS Bridge Authentication & Payload Routing | **7 / 7** | `0` | 100% pass across doctor/patient token bridge, evaluation routing, and error contracts |
| `node scratch/test_portal_cds_responsibilities.js` | Doctor/patient CDS, triage diversion, injection early block, citations | **25 / 25** | `0` | Clinical safety boundaries and fail-closed responses verified |
| `node scratch/test_priority7_multilingual_and_appointments.js` | Appointment Lifecycle & Multilingual Behavior | **12 / 12** | `0` | Pending -> Confirmed -> Immutable terminal state, 409 interval conflict, Indic CDS (`en`, `hi`, `mr`, `gu`) |
| `node scratch/gap_closure_master_verification.js` | Master Presentation Readiness & Gap Closure (Auth, PDF, Discharge, OCR) | **22 / 22** | `0` | 100% pass across demo logins, real PDFKit generation, pypdf text extraction, discharge grounding, and OCR invariants |
| `python scripts/evaluate_ddi_comprehensive.py` | DDI Sensitivity, Specificity, Negative Controls, Abstentions | **29 / 29** | `0` | 15 TP, 5 Inferred Non-Interacting TN, 2 Dup, 4 Unknown, 3 Allergy |
| `python -m pytest tests/test_clinical_knowledge_ingestion.py -v` | Staged ingestion, role whitelist, license syntax, fail-closed HMAC seals | **14 / 14** | `0` | Missing, empty, rotated secrets, staged record tampering, and non-leakage tests pass |
| `node tests/integration/test_prescription_ocr_live.js` | Real offline Tesseract OCR on 0°, 90°, 180°, 270°, noisy images, magic bytes | **6 / 6** | `0` | Live local OCR, deskewing, oversized rejection, allergy block, and clinician review pass |
| `node scratch/test_adversarial_allergy_bypass.js` | Direct API & OCR confirmation allergy bypass resistance | **3 / 3** | `0` | Blocked with HTTP 422 `cannot_override: true`; 0 MySQL records |
| `node tests/integration/test_doctor_safety_and_alternatives_e2e.js` | Doctor prescription safety, alternatives, live OCR pipeline | **14 / 14** | `0` | Full clinical workflow and alternative suppression verified |
| `node tests/integration/test_route_authorization_matrix.js` | BOLA, IDOR, parameter tampering, RBAC | **27 / 27** | `0` | Cross-patient dossier isolation verified |
| `node scratch/test_doctor_portal_e2e.js` | Doctor dashboard, patient dossier, prescriptions, appointments | **26 / 26** | `0` | Full E2E clinical workflow verified |
| `node scratch/test_activation_and_role_mismatch.js` | 32-byte single-use token, replay defense, RBAC | **20 / 20** | `0` | Replay returns HTTP 400; double-redemption blocked |
| `node scratch/test_patient_registration_validation.js` | DOB range validation, calendar validation, duplicate rejection | **9 / 9** | `0` | Validates 1900-today, rejects future dates / Feb 31 |
| `python -m pytest cds_module/ -v` | CDS Gateway orchestration, triage, injection | **9 / 9** | `0` | Centralized orchestrator verified |
| `python -m pytest multilingual_module/tests/ -v` | Language detection, canonicalizer, templates, e2e, Indic safety | **38 / 38** | `0` | All 38 passed; en, hi, mr, gu emergency diversion, negation, injection defense |
| `node tests/test_database_safety_foundation.js` | Database safety guard, test-isolation, destructive command blocking | **17 / 17** (30 assertions) | `0` | 100% test isolation, primary DB write attempts safely rejected |
| `node scratch/test_consent_regression_suite.js` | Patient registration consent validation, UTC timestamp & version persistence | **11 / 11** | `0` | String/"1"/false/missing rejected; partial records blocked |
| `node tests/integration/test_doctor_profile_integration.js` | Doctor profile GET/PUT, RBAC, input validation, reload persistence | **19 / 19** | `0` | Live updates & persistence verified; read-only license preserved |
| `node scratch/test_patient_and_discharge.js` | Patient portal, post-discharge instructions, BOLA isolation, restricted CDS | **14 / 14** | `0` | Discharge episode authoring and retrieval verified |
| `node scratch/test_prescription_ocr_pipeline.js` | Image upload, magic bytes, Tesseract OCR, allergy block, human review | **12 / 12** | `0` | Clinician confirmation invariant strictly enforced |
| `node scratch/test_full_system_multi_role_e2e.js` | Multi-role end-to-end journey (Receptionist -> Doctor -> Patient) | **20 / 20** | `0` | Cross-role lifecycle and negative security matrix verified |
| `node scratch/test_doctor_direct_registration_e2e.js` | Direct Doctor Signup, Immediate Login, DB Persistence, Security Invariants | **36 / 36** | `0` | 100% pass across doctor signup (HTTP 201), immediate login (HTTP 200), bcrypt verification, profile updates, BOLA defense, negative auth, existing accounts, primary DB intact |
| `node scratch/test_identity_receptionist_directory_e2e.js` | Team-Blocker Repair (Identity Isolation, CDS Gateway, Doctor Directory, Direct Receptionist Signup) | **45 / 45** | `0` | 100% pass across synthetic patient isolation (Priya vs Rohan), grounded CDS retrieval, doctor directory discoverability, appointment booking loop, direct receptionist signup, 403 RBAC |
| `node scratch/run_quality_engineering_benchmark.js` | Quality Engineering 55-Query Taxonomy Benchmark (Cat A-K) | **49 / 55 (89.1%)** | `0` | Baseline 36/55 (65.5%) -> Post-Repair 49/55 (89.1%), 22 grounded answers (+83.3%) (DEC-037). The earlier "0.0% hallucination leakage" is withdrawn: the script counts only a few failure types and does not check whether answers are true |
| `node scratch/test_priority1_post_discharge.js` | Priority 1: Post-Discharge Assistant Transport Fallback, Grounding, Absent Care Disclosure, Emergency Intercept, BOLA | **5 / 5** | `0` | 100% pass across verified grounded answers, absent wound-care disclosure, emergency intercept, and BOLA rejection |
| `node scratch/test_receptionist_direct_signup_e2e.js` | Priority 2: Direct Receptionist Walk-in Patient Registration Without Activation Tokens | **4 / 4** | `0` | Immediate active status, zero token/activation URL generated, immediate login |
| `node scratch/test_doctor_metrics_e2e.js` | Priority 3: Doctor Patient Access, Authorized Dossiers, Truthful Dashboard Aggregates, BOLA Denial | **5 / 5** | `0` | Live database metrics (48 active meds, 27 followups), no fake strings, 403 BOLA denial |
| `node scratch/test_appointment_lifecycle_e2e.js` | Priority 4: Complete Appointment Request, Receptionist Approval, Doctor/Patient Matching Schedule | **8 / 8** | `0` | Full persistent lifecycle: requested -> confirmed, 409 conflict detection, patient cancel |
| `node scratch/test_patient_credential_security_audit.js` | Independent Audit: Mandatory Unique Password Enforcement & Total Token Removal | **7 / 7** | `0` | Rejects missing/short passwords, enforces unique password hashing, immediate login, rejects legacy default |
| `node scratch/test_multilingual_independent_audit.js` | Independent Audit: 4-Language Matrix Across Medical, Emergency & Discharge Flows | **12 / 12** | `0` | 100% pass across English, Hindi, Marathi, Gujarati with real localized text, citations, and emergency triage |
| `cd frontend; npm run build` | Vite 8 + React 19 production bundle | **2,253 modules** | `0` | Clean build in 803ms, 0 errors |
| `python -m unittest scratch/test_priority1_honest_discharge.py` | Priority 1: Honest Discharge Directives & Absent Care Abstention | **6 / 6** | `0` | Truthful abstention on absent discharge, negation preservation, lab/followup separation, educational guidance |
| `node scratch/test_priority2_unified_prescription_gate.js` | Priority 2: Unified Prescription Safety Gate (Direct & OCR) | **11 / 11** | `0` | Allergy hard-stop (422), severe DDI override requirement, clinician reason audit trail, atomic OCR lock |
| `node scratch/test_priority3_staff_authorization.js` | Priority 3: Staff Approval Boundary & Persistent Authorization | **9 / 9** | `0` | Dynamic `staff_status` check, unapproved 403, active login, patient BOLA dossier isolation |
| `node scratch/test_priority4_patient_semantics.js` | Priority 4: Unknown Clinical Data Semantics (No Synthetic Defaults) | **10 / 10** | `0` | Missing DOB/Blood/Allergies stored as raw NULLs (not '1990-01-01', 'O+', 'None'), zero context pollution |
| `node scratch/test_priority5_dashboard_metrics.js` | Priority 5: Doctor Dashboard Metrics & Authorization Scope | **8 / 8** | `0` | Active consultations, pending follow-ups, 30-day active meds, authorized patient counts, BOLA rejection |
| `browser_subagent` (Live E2E Multi-Role Journey) | Real Browser Journey: Doctor Allergy Hard Stop + DDI Override -> Patient Discharge Diet Grounding & EMS Triage -> Receptionist Confirmation | **6 / 6 journeys** | `0` | Live browser journey executed and visually attested in `audit_evidence/live_acceptance_repair_20261025/` (DEC-041) |
| `python scratch/import_synthea_cohort.py --archive ... --db-name rag_healthcare_test --dry-run` | Synthea FHIR mapping and manifest generation | **5 / 5 mappings** | `0` | Zero database writes; real `dosageInstruction` fields retained, missing fields remain null, exact destination IDs recorded (DEC-043). |
| `python scratch/verify_synthea_import.py --manifest ... --db-name rag_healthcare_test` | Exact Synthea identity and legacy-fabrication assertions | **5 / 5 mappings** | `0` | Patient/account linkage verified; zero old importer-marked current prescriptions remain. |
| Playwright CLI browser session | Patient saved-plan and missing-plan journeys | **2 / 2 journeys** | `0` | Aarav receives his saved plan; Terrilyn receives an honest missing-record response; no `INVALID_CITATION` appears. |
| `python -m pytest cds_module/test_patient_recovery_context.py scratch/test_synthea_mapping.py cds_module/test_cds_gateway.py -q` | Recovery intent, FHIR mapping, gateway regression | **13 / 13** | `0` | Includes natural recovery paraphrase and follow-up warning question; frozen RAG boundaries unchanged. |
| `node scratch/verify_e2e_10_scenarios.js` | 10 Required End-to-End Clinical Scenarios (Auth, Grounded Recovery, BOLA, Honest Absence, Frozen RAG, Safe Abstention, No Verifier Leaks, Allergy/DDI Screening, Synthea Provenance, Error Handling) | **10 / 10** | `0` | 100% pass across all 10 end-to-end integration scenarios specified in prompt (DEC-044). |
| Second-Pass Engineering Audit Suite | Multi-suite independent verification: E2E 10 (10/10), DDI Benchmark (29/29), CDS Gateway Pytest (11/11), Honest Discharge (6/6), Unified Rx Gate (11/11), Allergy Bypass (3/3), OCR Pipeline (12/12), Password Security (7/7), Multilingual Matrix (12/12), Gap Closure (22/22) | **123 / 123** | `0` | 100% pass independently reproduced and verified against `rag_healthcare_test`; 22 screenshots archived in `audit_evidence/second_pass_audit_20261025/` (DEC-045). |
| `node scratch/test_password_reset_flow.js` | Full Password Reset Lifecycle (Anti-Enumeration, Single-Use SHA-256 Token, Expiry, Replay Defense, New Login) | **21 / 21** | `0` | Migration 010, `password_resets` table in MySQL, 64-hex token validation, old password invalidation, new JWT issuance (DEC-046). |
| `node scratch/test_supabase_security_and_deployment.js` | Supabase Security Boundary, Zero Service Key Exposure, Role Sanitization, BOLA Isolation, DNS Audit | **35 / 35** | `0` | Proves zero service keys in bundle, client role tampering blocked, server-side RBAC enforced, dead-DNS reality documented (DEC-046). |
| **Final Release Gate Consolidated Suite** | Complete regression suite (E2E 10, DDI 29, Pytest CDS 11, Discharge 6, Unified Rx Gate 11, Allergy Bypass 3, OCR 12, Password Security 7, Multilingual 12, Gap Closure 22, Password Reset Flow 21, Supabase Security 35, Frontend Build) | **179 / 179 (100%)** | `0` | **179 PASSED, 0 FAILED, 0 SKIPPED** across all verified suites; 26/26 browser states verified and archived in `audit_evidence/final_release_gate_20261025/` (DEC-046). |
| **Consolidated Gate Regression Suite** | Multi-suite integration regression against `rag_healthcare_test` | **398 cases / 411 assertions** | `0` | **396 PASSED, 2 FAILED (TC-02/TC-05 fail-closed capacity limits), 0 SKIPPED** across all verified suites |
| `node scratch/test_deployment_readiness_holdout.js` | Fresh 16-Case Deployment Holdout Benchmark across indexed medicines, formulations, saved care plans, ambiguous products, unindexed drugs, follow-up turns, and network retry | **16 / 16 (100%)** | `0` | Cold start 16.629s, warm p50 1.138s, warm p95 3.053s (< 5.0s target), 37/37 phrase/citation assertions, 0 false abstentions, 0 technical errors (DEC-064) |
| `node scratch/test_procedure_and_formulation_authenticated.js` | Authenticated Procedure & Formulation Regression Matrix across Doctor & Patient routes | **24 / 24 (100%)** | `0` | Strict 4-step preparation order, Table 3 water volume specificity, Aspirin ER swallowing directives, warm p95 2.846s (DEC-063, DEC-064) |
| `node scratch/test_baseline_rollback.js` | Frozen Baseline V2.10 Rollback & Isolation Verification | **4 / 4 (100%)** | `0` | Proves clean default to Frozen Baseline V2.10 (2,204 chunks, commit `497a547`) with zero candidate chunk leakage and 100% fail-closed safety intact (DEC-064) |
| `python scratch/test_ingestion_builder_isolated.py` | Isolated 548-Chunk Ingestion Rebuild & Retrieval Verification | **5 / 5 (100%)** | `0` | Built into isolated `scratch/temp_candidate_bundle_548/`, verified all 5 retrieval probe queries in top-5 (DEC-063) |
| `browser_subagent` (Multi-Role Real Browser QA) | Real Browser End-to-End CDS & Discharge Verification (`http://localhost:5173`) | **6 / 6 (100%)** | `0` | Verified 4-step procedure, water clarification, unindexed drug abstention, bare-strength clarification, compound mixing/storage, and post-discharge care; visual evidence saved in `browser_evidence/` (DEC-063) |
| `npm --prefix frontend run build` | Frontend Production Build Check (Vite 8.3.8) | **2,253 modules** | `0` | Clean production build in 2.93s, 0 errors, 1,487 kB JS bundle (DEC-064) |

---

## 3. Known Limitations & Operating Boundaries

1. **Compact Generator Entity Drift & Disentangled Verification (DEC-019)**:
   - The local 1.1B generator occasionally generates conversational preambles (e.g., *"the subject medication for metformin is indicated..."*).
   - The `AnswerGroundingVerifier` intercepts these fail-closed (`[ENTITY_MISMATCH] Claim entity 'subject' does not match evidence entity 'Metformin'`), safely withholding ungrounded answers and citations (`citations: []`).
   - The test suite explicitly separates safe fail-closed withholding (`test_01a`, `len(citations) == 0`) from successful grounded answerability (`test_01b`, `len(citations) >= 1`).
2. **First-Request Cold Start**:
   - The Cross-Encoder reranker (`ms-marco-MiniLM-L-6-v2`) lazy-loads into memory on the first request (~1.5s cold-start), then remains fast in-memory.
3. **Negative Control Inferred Non-Interacting Status**:
   - In `evaluate_ddi_comprehensive.py`, negative controls are compatible based on zero matched DDI rules among indexed entities. The CDSS does not claim universal compatibility certification across all unindexed drug classes.
4. **Knowledge Corpus Boundary**:
   - The production FAISS index contains **2,204 chunks**: 2,176 marked DailyMed that are template summaries, not label text, 16 MedlinePlus, 8 ICMR and 4 MoHFW. The ICMR and MoHFW passages were typed by hand and not checked against the source documents. Inquiries on unindexed entities safely trigger policy abstentions (`abstained_policy`).
   - Questions that name a medicine or topic are answered from the label-quote corpus instead (DEC-076). It has no text for medicines without a US label (vaccines, antisera, ORS, Indian-only brands such as domperidone); these are refused as unknown, never guessed.
5. **OCR Semantic Accuracy vs Confidence**:
   - Tesseract's reported confidence score (e.g. 0.94) is an optical character probability, not semantic field extraction accuracy. Human clinician confirmation (`needs_review: true`) is mandatory before any prescription is persisted.
6. **Syntactic Clinician License Validation**:
   - The knowledge ingestion pipeline validates role authorization and license syntax length ($\ge 6$ chars), but does not connect to live national medical council registries (NMC/MCI).
7. **Multilingual Scope**:
   - Multilingual support is achieved via entity-preserving canonicalization and pre-verified clinical safety templates. Novel, un-templated English generator paragraphs are not dynamically translated into Indic languages via neural machine translation.
8. **Ingestion Threat Model & Local Boundary (DEC-018)**:
   - `INGESTION_AUDIT_SECRET` fails closed if missing or empty, protecting against unkeyed offline file tampering. However, on a shared local host, any user with read access to `.env` or process memory can inspect the secret. Production enterprise deployment requires OS keychain or HSM integration.
9. **Offline Startup & Model Loading Boundary**:
   - Python embeddings (`bge-small-en`), reranker (`ms-marco-MiniLM-L-6-v2`), and generator (`TinyLlama-1.1B-Chat`) operate fully offline when `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1` are set.
   - Node.js Tesseract OCR is locked to local traineddata files (`eng.traineddata`, `osd.traineddata`) with `gzip: false` and local core `.wasm` assets, preventing remote CDN asset fetching.

---

## 4. Current Documentation Architecture & Active Task

### Active Documentation Status
- [x] `README.md`: Aligned with Mermaid topology, route matrix, runbook, and test commands.
- [x] `AGENTS.md`: Authoritative developer operations manual aligned to `main`.
- [x] `FINAL_GOAL.md`: Product completion contract authored.
- [x] `PROJECT_STATUS.md`: Authoritative living status updated with latest verified reality.
- [x] `DECISIONS.md`: Engineering decisions log (DEC-001 through DEC-104) established and updated.
- [x] `FLOW.md`: Function-by-function execution and data-flow map established (including LIVE-ACCEPTANCE-REPAIR-AND-VERIFICATION-002).
- [x] `audit_evidence/live_acceptance_repair_20261025/FINAL_ACCEPTANCE_REPORT.md`: Comprehensive live CDSS acceptance report authored.

### Active Blockers / Dependencies
- Primary `rag_healthcare` schema is now migrated (`000`–`013`, 18 tables), cleaned of verified automated-test rows (`abh@gmail.com` preserved), and seeded with 5 Synthea FHIR R4 patient bundles plus labeled `[DEMO FIXTURE]` appointments/baseline Rx (`DB_PASSWORD` configured for local MySQL).
- `Telehealth` (LiveKit credentials) and `Google OAuth` (external Google Cloud + Supabase Dashboard OAuth client setup) remain intentionally disabled (`false`) pending external credentials. Live platform requires MySQL 3306, FastAPI 8000, Express 5000, and Vite 5173.
