# CURRENT STATE — CANONICAL PROJECT BASELINE

> **Update (2026-12-31, DEC-106).** The app no longer uses the 2,204-passage template index described in this document. All retrieval runs on the real passages in `data/corpus_real` (40,490: DailyMed 36,745, MedlinePlus 3,577, CDC 46, Government of India 122). The old index stays on disk only to reproduce earlier measurements.

> **Document Type**: Authoritative Canonical Project State
> **Repository Branch**: `main` (Merged Release Baseline `cbee83a`, Hardened `5a03d85`)
> **Status**: **VERIFIED, HARDENED & MERGED ON MAIN (All Phases Complete: Phase 0 RAG, Phase 1 CDS Gateway, Phase 2 Doctor E2E, Phase 3 Multilingual, Phase 4 Receptionist Integration, Phase 5 Patient Portal, Phase 6 Discharge Care, Phase 7 Prescription OCR Pipeline, Phase 8 Full-System Multi-Role E2E, Phase 9 Account Lifecycle & RBAC)**
> **Date**: October 2026
> **Authoritative Baseline Reference**: Hardened Frozen RAG V2.10 + CDS Gateway + Express EHR + Unified Portal (Port 5173) + Offline OCR Pipeline

---

## 1. Project Overview

This project is a **Modular AI-Powered Multilingual Clinical Decision Support (CDS) System** designed as a 4th-year Major Project for healthcare environments.

The system serves three roles (Doctor, Patient, Receptionist) from one web app, "CDSS Healthcare" (`frontend/`, port 5173), connected to a centralized clinical intelligence engine:
1. **Evidence-Grounded Medical Intelligence (RAG)**: Multi-source, citation-backed answers with strict fail-closed verification.
2. **Deterministic Medication Safety Engine (`drug_module`)**: Multi-drug interaction screening and contraindication detection based on 8 rules that quote DailyMed labels (not clinician reviewed) and allergy classes. Dose, pregnancy, kidney function and existing conditions are not checked.
3. **Prescription Extraction & Safety Flow (Express backend)**: Offline OCR (`tesseract.js`) image scanning, regex entity extraction and safety screening. The old Python `prescription_module` was removed (DEC-081).
4. **Post-Discharge Care & Follow-Up**: Doctor discharge summaries, red-flag warning signs, and restricted patient post-discharge CDS.
5. **Multilingual Foundation (`multilingual_module`)**: Cross-cutting language identification, canonical medical normalization, and localized response generation for English, Hindi, Marathi, and Gujarati.
6. **Electronic Health Record (EHR) Gateway (`backend`)**: Express + MySQL backend enforcing server-side JWT authentication, role-based access control (RBAC), Broken Object Level Authorization (BOLA) defenses, and Zero-PII sanitization.

---

## 2. Current Architecture

```text
┌──────────────────────────────────────────────────────────────────────────────┐
│                    UNIFIED CDSS REACT WEB APPLICATION                        │
│                   (Port 5173 - Canonical Root Frontend)                      │
│  • /login — Unified 3-Role Authentication Entry Point                         │
│  • /doctor/* — Clinician CDS Assistant, Patient Dossier & Prescriptions      │
│  • /patient/* — Post-Discharge Recovery & Grounded Health Assistant          │
│  • /receptionist/* — Front Desk Intake, Directory & Scheduling               │
│  • /activate — Single-Use Cryptographic Account Activation                   │
└──────────────────────────────────────┬───────────────────────────────────────┘
                                       │ HTTP (localhost:5000/api/*)
                                       ▼
                   ┌─────────────────────────────────────────┐
                   │          Express API Gateway            │  (Node.js on Port 5000)
                   │  • JWT Bearer Authentication (RBAC)     │
                   │  • Doctor-Patient BOLA Check            │
                   │  • Zero-PII Context Sanitizer           │
                   │  • Offline Prescription OCR Engine      │
                   │  • Session Advisory Lock Manager        │
                   └────────────┬──────────────────┬─────────┘
                                │                  │
                     SQL (3306) │                  │ HTTP (127.0.0.1:8000/cds/evaluate)
                                ▼                  ▼
           ┌───────────────────────┐  ┌────────────────────────────────────────────────────────┐
           │    MySQL Database     │  │                 FastAPI CDS Gateway                    │
           │   (rag_healthcare)    │  │                 (Python on Port 8000)                  │
           │ • Users (Doc, Pat,    │  │                                                        │
           │   Receptionist)       │  │  ┌──────────────────────┐    ┌──────────────────────┐  │
           │ • Patients & Profiles │  │  │ Multilingual Layer   │    │  Deterministic Drug  │  │
           │ • Medical Hist & Sym  │  │  │ (en / hi / mr / gu)  │    │     Safety Engine    │  │
           │ • Prescriptions & Rx  │  │  │ • Detector           │    │ • 8 DailyMed Rules   │  │
           │ • Discharges (Table)  │  │  │ • Canonicalizer      │    │ • Allergy Classes    │  │
           │ • OCR Jobs (Table)    │  │  │ • Safety Templates   │    │ • Severity Rules     │  │
           │ • Activations (Table) │  │  └──────────┬───────────┘    └──────────┬───────────┘  │
           │ • Appointments/Sched  │  │             │                           │              │
           └───────────────────────┘  │             ▼                           ▼              │
                                      │  ┌──────────────────────────────────────────────────┐  │
                                      │  │              FROZEN MEDICAL RAG V2.10            │  │
                                      │  │ • 2,204 Chunks (2,176 template summaries)        │  │
                                      │  │ • FAISS Dense (BAAI/bge-small-en 384D)           │  │
                                      │  │ • BM25 Lexical Retriever                         │  │
                                      │  │ • Reciprocal Rank Fusion (k=60)                  │  │
                                      │  │ • Cross-Encoder Reranker (ms-marco-MiniLM-L-6)   │  │
                                      │  │ • EvidencePolicyEngine (Dynamic Entity Isolation)│  │
                                      │  │ • AnswerGroundingVerifier (Token-Level Verified) │  │
                                      │  │ • Fail-Closed Abstention Safety Policy           │  │
                                      │  └──────────────────────────────────────────────────┘  │
                                      └────────────────────────────────────────────────────────┘
```

---

## 3. Current Branch & Git Baseline

* **Active Git Branch**: `main`
* **Baseline Commits**:
  * `497a547`: Hardened RAG V2.10 Core Freeze
  * `7b0867b`: Integration of Frozen RAG V2.10 with verified Doctor Portal
  * `cbee83a`: Merge branch `release/cdss-final` into `main` (Phases 0–9 consolidated)
  * `db34fe4`: Prescription concurrency idempotency via MySQL session advisory locks
  * `b2b9a40`: Prescription PDF authorization and lock-timeout fail-closed defense
  * `c905c9a`: Receptionist registration modal repair, date validation, and manuscript finalization
  * `5a03d85`: Route matrix, database migration docs, and explicit system limitations

---

## 4. Frozen Components (DO NOT MODIFY)

The following components are **HARD FROZEN** and validated. They must NOT be altered without formal architectural review and regression benchmarks:

1. **RAG V2.10 Knowledge Base**:
   * FAISS dense index (`data/faiss_index/index_v2.bin`, 2,204 chunks, of which 2,176 are template summaries, not label text; 384 dimensions)
   * Pre-computed metadata (`meta_v2.pkl`)
   * BAAI/bge-small-en dense embedding model
   * BM25 sparse lexical index
   * Reciprocal Rank Fusion (`k=60`)
   * Cross-Encoder reranker (`cross-encoder/ms-marco-MiniLM-L-6-v2`)
2. **RAG Safety & Verification Engine**:
   * `EvidencePolicyEngine` dynamic entity isolation rules
   * `AnswerGroundingVerifier` strict token-overlap verification contract
   * Fail-closed safety behavior (`abstained_policy`, `withheld_verification_failure`)
   * Emergency triage interception regexes (English)
   * Prompt-injection defense regexes (English)
3. **Zero-PII Gateway Boundary**:
   * Direct patient identifiers (`name`, `email`, `phone`, `address`, `patient_id`) must NEVER be forwarded to FastAPI.
   * Patient health data must NEVER be indexed into FAISS, BM25, or DailyMed storage.

---

## 5. Working & Verified Components

* **Doctor Portal Workflows (26/26 Verified)**:
  * Doctor authentication, JWT issuance, unauthenticated 401 blocking, patient-role 403 blocking.
  * Real MySQL dashboard metrics (zero mock data).
  * Patient list and comprehensive dossier hydration (demographics, history, symptoms, reports, prescriptions).
  * Server-side BOLA authorization defense (HTTP 403 on unlinked patient inspection).
  * PDF report streaming with path traversal protection.
  * Prescription drafting with MySQL transaction commitment and dynamic PDFKit rendering.
  * Appointment lifecycle state machine (`scheduled` $\to$ `completed` $\to$ `cancelled`).
  * Doctor consultation schedule slot CRUD.
  * In-dossier CDS Assistant (grounded queries, candidate medication screening, interaction alerts, emergency diversion, unsupported query fail-closed abstention, prompt injection defense).
* **Receptionist Portal Workflows (9/9 Verified)**:
  * Receptionist authentication, JWT verification, and RBAC authorization boundary.
  * Verified endpoints: `GET /api/receptionist/doctors`, `GET /api/receptionist/patients`, `POST /api/receptionist/patients`, `GET /api/receptionist/appointments`, `POST /api/receptionist/appointments`, `PATCH /api/receptionist/appointments/:id/status`.
  * Administrative boundary: 403 Forbidden when receptionist attempts clinical CDS or patient dossier routes.
  * Receptionist pages in the web app (`frontend/src/pages/Receptionist`, port 5173). The old port-5174 portal was removed (DEC-081).
* **Patient Self-Service Portal (14/14 Verified)**:
  * Patient authentication, JWT issuance, and patient identity scoping.
  * Verified endpoints: `GET /api/patient/profile`, `GET /api/patient/dashboard`, `GET /api/patient/medical-history`, `GET /api/patient/prescriptions`, `GET /api/patient/medications`, `GET /api/patient/discharge`, `GET /api/patient/appointments`, `POST /api/patient/cds`.
  * Restricted educational CDS assistant with sanitized patient context (Zero PII).
  * Patient pages in the web app (`frontend/src/pages/Patient`, port 5173). The old port-5175 portal was removed (DEC-081).
* **Post-Discharge Care & Follow-Up (Verified)**:
  * Authoritative `discharges` table with `discharge_summary`, `follow_up_date`, `discharge_status`, `red_flag_warning_signs`, `dietary_lifestyle_precautions`.
  * Doctor endpoints: `POST /api/doctor/discharge` and `GET /api/doctor/patients/:patientId/discharge`.
  * Patient endpoint: `GET /api/patient/discharge`.
  * Patient post-discharge CDS queries with zero raw PII forwarding.
* **Prescription Image OCR & Extraction Pipeline (12/12 Verified)**:
  * Authoritative `prescription_ocr_jobs` table.
  * Express upload middleware `ocrUploadMiddleware.js` (Multer $\le 5$MB) with magic byte validation (PNG, JPEG, WebP) rejecting spoofed files with 400 Bad Request.
  * Offline `tesseract.js` OCR engine + regex entity parser (medication names, dosage, frequency, duration, route, instructions).
  * Explicit clinician review endpoint `POST /api/doctor/prescriptions/confirm-ocr`. Zero auto-confirm safety invariant verified.
* **Full-System Multi-Role Synthetic Journey (20/20 Verified)**:
  * End-to-end synthetic lifecycle tested: Receptionist patient registration & appointment booking $\to$ Doctor consultation, CDS assistant, and OCR prescription image scan & confirmation $\to$ Doctor discharge care creation with red-flag warning signs $\to$ Patient portal viewing demographics, prescriptions, discharge instructions, and running post-discharge health CDS $\to$ Multi-role negative security matrix (401/403 RBAC & BOLA defense).
* **Tier-Isolated Network Architecture**:
  * Browser $\to$ Express (port 5000) $\to$ FastAPI (port 8000) $\to$ Express $\to$ Browser.
  * Zero direct browser calls to port 8000.
* **Label-Quote Knowledge Base (DEC-076, DEC-086)**:
  * `data/corpus_real`: 40,490 verbatim passages: 711 FDA labels (708 medicines), 1,014 MedlinePlus topics, and reviewed source files in `data/knowledge_sources/` (5 CDC clinical pages: typhoid, scrub typhus, leptospirosis, Japanese encephalitis, lymphatic filariasis; 5 Government of India guidelines, DEC-107).
  * Adding to it: other names in `scripts/corpus_drug_names.txt` (read at start-up, no rebuild); medicines via `scripts/build_real_corpus.py`; source pages via `scripts/add_knowledge_source.py` and `build_real_corpus.py --sources`. Procedure: `docs/CLINIC_KNOWLEDGE_GUIDE.md`.
  * Coverage against India's NLEM 2022 (a medicine counts only when every ingredient finds a label): 294 of 365 (primary care 152 of 197); was 273 (141).
* **Multilingual Foundation Layer (16/16 Verified)**:
  * Deterministic script & lexical marker language detection (English, Hindi, Marathi).
  * Canonical medical query normalization preserving dosages, units, numbers, and negations.
  * Authoritative trilingual safety templates for emergencies (112/108), injection blocking, and interaction warnings.
  * Response localization attaching DailyMed citations without unconstrained LLM generation.

---

## 6. Partially Implemented Components

* **Telehealth video consultations (LiveKit)**: code and migration `012` exist; they work only when LiveKit credentials are configured on the backend. Not exercised by the test suites.
* **Google sign-in (Supabase)**: code and migration `013` exist; it needs a Supabase project and keys. Not exercised by the test suites.
* **Clinical review**: the unreviewed interaction rules and the label answers await a pharmacist's review; the Hindi, Marathi and Gujarati wording awaits native-speaker review.
* Portal workflows, post-discharge tracking and the prescription OCR pipeline are implemented and covered by the suites in section 8.

---

## 7. Missing Components (Deliberate / Future Scope)

* **Containerized Deployment (`docker-compose.yml`)**: Planned for Phase 9 production packaging.
* **Readiness audit (DEC-087)**: `docs/HOSPITAL_READINESS_AUDIT.md` lists what was tested in the browser, what is fixed, the operational gaps (no scheduled backups, console-only logs, no load test, no knowledge admin UI) and the blockers to hospital use. Indian source licensing: `docs/INDIAN_SOURCE_RESEARCH.md` (nothing ingested).
* **Medicines with no US label**: the label corpus (`data/corpus_real`, 708 medicines) cannot quote medicines that have no DailyMed label: vaccines, immunoglobulins, antisera, ORS, and Indian-only medicines such as domperidone and carbimazole. They are refused as unknown. Covering them needs an Indian official source (CDSCO labels or the National Formulary of India) added through `data/knowledge_sources/` (DEC-086). The frozen FAISS index (2,204 chunks) is unchanged.

---

## 8. Verified Test Baseline

Last run: 2026-12-22, `main`, MySQL `rag_healthcare_test`. The two "Answer facts" rows are from 2026-12-21 and were not re-run.

| Test Suite | Command | Result |
| :--- | :--- | :--- |
| RAG regression | `python -m pytest rag_module/tests/ -q` | 193 passed, 2 skipped |
| CDS gateway | `python -m pytest cds_module/ -q` | 151 passed |
| Multilingual | `python -m pytest multilingual_module/ -q` | 44 passed |
| Knowledge ingestion | `python -m pytest tests/test_clinical_knowledge_ingestion.py -q` | 14 passed |
| Node integration (21 suites, listed in `tests/run_all_tests.js`) | `node tests/run_all_tests.js` (env in `AGENTS.md` section 6) | 21/21 suites passed |
| Prescription save safety | `node tests/test_prescription_save_safety.js` | 11 passed, 0 failed |
| Rate limiter | `node tests/unit/test_rate_limiter.js` | pass |
| Frontend build | `cd frontend; npm run build` | builds (one web app since DEC-081) |
| Answer facts, in process | `python evaluation/run_answer_facts.py app evaluation/datasets/<set>.json` | v1 59/60 answerable + 10/10 refusals; held-out 48/50 + 10/10; multilingual 60/60 + 15/15; side effects 18/20 |
| Answer facts, through the browser | the same 225 questions typed into the doctor CDS page | 220/225; every answer the gateway returned was shown on the page |

The Node suites print pass or fail per suite; their per-assertion counts were not re-counted on this date. Older figures (340 assertions across 11 suites, four frontend builds) describe the layout before DEC-080 and DEC-081.

---

## 9. Security Guarantees & Invariants

1. **Strict Server-Side BOLA Enforcement**:
   * Every patient-specific endpoint verifies the doctor-patient relationship in MySQL before reading or modifying clinical records.
   * Manipulating `patient_id` in URL parameters or request bodies returns HTTP 403 Forbidden.
2. **Zero-PII Forwarding**:
   * `sanitizePatientContext()` in `cdsBridgeService.js` explicitly strips patient name, email, phone, physical address, and database primary keys before contacting FastAPI.
3. **Role-Based CDS Boundary**:
   * Doctors receive full clinical monograph citations and internal chunk IDs.
   * Patients receive educational guidance with raw chunk IDs and similarity scores redacted.
   * Administrative/receptionist roles are rejected with HTTP 403 before any clinical intelligence execution.
4. **Deterministic Fail-Closed Behavior**:
   * Unindexed entities (e.g., fictitious medications) trigger immediate policy abstention.
   * Grounding verification failures withhold generated statements safely (`withheld_verification_failure`).
5. **Zero Auto-Confirm Safety Invariant (OCR)**:
   * OCR extraction results remain in `pending_review` until an authorized doctor explicitly confirms candidate entities. No direct insertion into `prescriptions` without human clinical approval.

---

## 10. Multilingual Status

* **Supported Languages**: English (`en`), Hindi (`hi`), Marathi (`mr`).
* **Implementation Mechanism**: Cross-cutting pre-retrieval canonicalization and post-verification response localization.
* **Authoritative Corpus**: Real English label text in `data/corpus_real`, plus the frozen 2,204-chunk index (mostly template summaries). Zero duplicate regional vector indexes.
* **Safety Translation**: Controlled localization templates with certified emergency numbers (`112`, `108`).

---

## 11. Known Limitations (Documented, Not Bugs)

1. **Reranker Cold-Start Latency**:
   * The Cross-Encoder model (`cross-encoder/ms-marco-MiniLM-L-6-v2`) loads on the first request (~1.5s cold-start), then switches to warm memory execution.
2. **Compact Generator Capacity (`TinyLlama-1.1B`)**:
   * The local 1.1B generator occasionally outputs conversational preambles that fail exact token verification. The `AnswerGroundingVerifier` intercepts these fail-closed (`withheld_verification_failure`).
3. **Corpus Coverage Boundaries**:
   * The DailyMed corpus covers cardiovascular, metabolic, diabetic, and primary care medications. Inquiries on unindexed entities safely trigger policy abstentions (`abstained_policy`).

---

## 12. Current Risks

1. **Concurrent Local Runtime Management**:
   * Running MySQL, Express, FastAPI, and Vite frontends as separate local processes requires lifecycle management until containerized with Docker.

---

## 13. System Port Allocation & Access

* **Web app, all three roles**: `http://localhost:5173` (synthetic accounts `doctor@gmail.com`, `receptionist@gmail.com`, `aarav@gmail.com`; credentials redacted from docs)
* **Patient Account Activation**: `http://localhost:5173/activate` (single-use token setup)
* **Android Mobile Client (Capacitor)**: `com.abhyudaya.medai` on Pixel 8 (`emulator-5554`, Android 15 API 35)
* **Express API Gateway**: `http://localhost:5000`
* **FastAPI CDS Gateway**: `http://127.0.0.1:8000`
* **MySQL Server**: `127.0.0.1:3306` (database: `rag_healthcare`; migrations `000`–`013` applied, 18 tables; `014`, `015` and `016` still to be applied by the owner)

---

## 14. Authoritative Verification Reports

* **Doctor Portal E2E**: [`docs/archive/phase_audits/DOCTOR_PORTAL_E2E_VERIFICATION.md`](file:///E:/Major%20Project%20Code/docs/archive/phase_audits/DOCTOR_PORTAL_E2E_VERIFICATION.md)
* **Android Emulator Acceptance**: [`docs/archive/phase_audits/ANDROID_EMULATOR_ACCEPTANCE_REPORT.md`](file:///E:/Major%20Project%20Code/docs/archive/phase_audits/ANDROID_EMULATOR_ACCEPTANCE_REPORT.md)
* **Supabase & Deployment Readiness**: [`docs/archive/phase_audits/SUPABASE_DEPLOYMENT_READINESS_REPORT.md`](file:///E:/Major%20Project%20Code/docs/archive/phase_audits/SUPABASE_DEPLOYMENT_READINESS_REPORT.md)


