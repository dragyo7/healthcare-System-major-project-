# AGENTS.md — Developer & AI Agent Operations Manual

> **Update (2026-12-31, DEC-106).** The app no longer uses the 2,204-passage template index described in this document. All retrieval runs on the real passages in `data/corpus_real` (40,490: DailyMed 36,745, MedlinePlus 3,577, CDC 46, Government of India 122). The old index stays on disk only to reproduce earlier measurements.

> **Authoritative Root Guide for Developers and AI Coding Agents**
> **Project**: Modular AI-Powered Clinical Decision Support (CDS) System (4th-Year Major Project)
> **Repository Branch**: `main` (Merged Baseline `cbee83a`, Hardened `5a03d85`)
> **RAG Frozen Baseline Commit**: `497a547` (Hardened V2.10)
> **Frontend Integration Baseline Commit**: `893155a` (Verified E2E)

---

## 1. What is this Project?

This project is a **Modular Clinical Decision Support (CDS) System** designed to assist healthcare professionals and patients with:
1. **Evidence-Grounded Medical Intelligence (RAG)**: Multi-source, citation-backed answers with strict fail-closed safety.
2. **Medication Safety & Interaction Engine (`drug_module`)**: Multi-drug interaction screening from 8 curated rules plus quotes from both drugs' DailyMed labels, and allergy-class matching.
3. **Prescription OCR & Extraction (Express backend)**: Offline Tesseract.js OCR and regex extraction (drug, dose, route, frequency, duration), always confirmed by a clinician. Typed text only; handwriting is untested.
4. **Clinical Web App "CDSS Healthcare" (`frontend`)**: React + Vite app for all three roles (doctor, receptionist, patient), with the doctor CDS assistant and the patient post-discharge assistant.

---

## 2. Project Architecture & Module Locations

```text
                          FRONTEND "CDSS Healthcare"
                      (React + Vite on port 5173)
                                     │
                                     ▼
                     EXPRESS EHR GATEWAY (port 5000)
        (JWT, RBAC, MySQL, OCR, PDFs; strips PII before CDS calls)
                                     │
                                     ▼
                       FASTAPI CDS GATEWAY (port 8000)
                         cds_module orchestrator
          ┌──────────────────────────┼──────────────────────────┐
          ▼                          ▼                          ▼
     rag_module                 drug_module            label answerer
(Evidence RAG v2.10)        (Drug Safety Engine)     (cds_module, DEC-076)
   • FAISS (40,490 passages)   • 8 Interaction Rules       • Quotes DailyMed /
   • BM25 Lexical Search       • Label pair quotes           MedlinePlus text
   • RRF Fusion (k=60)         • Allergy classes           • data/corpus_real
   • Cross-Encoder Rerank
   • Verifier (Fail-Closed)
          └──────────────────────────┬──────────────────────────┘
                                     ▼
                               CLINICAL DATA
          (data/ — FAISS indices, corpus_real labels, rules)
```

### Module Layout
* **`rag_module/`**: Production RAG intelligence engine (Frozen v2.10).
  * Entry point: `rag_module/api.py` (`app = FastAPI(version="2.9.1")`)
  * Pipeline orchestrator: `rag_module/rag_pipeline.py` (`MedicalRAGPipeline`)
  * Service layer: `rag_module/service.py` (`RAGService`)
  * Retrieval: `rag_module/retrieval/` (`dense_retriever.py`, `bm25_retriever.py`, `hybrid_retriever.py`)
  * Reranking: `rag_module/reranking/cross_encoder_reranker.py` (`cross-encoder/ms-marco-MiniLM-L-6-v2`)
  * Safety: `rag_module/safety/` (`guardrails.py`, `evidence_policy.py`, `grounding_verifier.py`)
  * Generation: `rag_module/generation/generator_v2.py` (`TinyLlama-1.1B-Chat-v1.0`)
* **`drug_module/`**: Medication safety and interaction engine, used through `cds_module` (no API of its own).
  * Data loader: `drug_module/data_loader.py` (rules from `data/rules/medication_interactions/`)
  * Interaction engine: `drug_module/interaction_engine.py`; allergy classes: `drug_module/allergy.py`; label pair quotes: `drug_module/label_evidence.py`
* **Prescription OCR and extraction** run in the Express backend (`Portal Major P/Bhumi/Doctor portal/backend`). The old Python `prescription_module/` was removed (DEC-081).
* **`frontend/`**: the one web app, "CDSS Healthcare", for all three roles.
  * Entry point: `frontend/src/main.jsx`, routes in `frontend/src/routes/AppRoutes.jsx`
  * Doctor CDS assistant: `frontend/src/pages/Doctor/CDS.jsx`
  * Patient assistant: `frontend/src/pages/Patient/Assistant.jsx`
  * Every file under `frontend/src` is reachable from `main.jsx` (DEC-080).
* **`data/`**: Production vector indices, metadata, and clinical interaction rules.
  * `data/faiss_index/` & `rag_module/data/faiss_index/`: Production FAISS index (`index_v2.bin`, `meta_v2.pkl`) with 2,204 chunks.
  * `data/rules/medication_interactions/`: 8 drug-drug interaction rules that quote DailyMed labels (not clinician reviewed) and side-effect term lists.
* **`docs/`**: Active architectural documentation and archived historical audit records (`docs/archive/`).

---

## 3. What is FROZEN (DO NOT MODIFY)

The RAG backend evaluation state is **HARD FROZEN** at commit `497a547`.

> **Correction (2026-12-20).** The frozen safety and generation files have changed since `497a547`: commits
> `4453c81`, `b805e7f` and `19e213f` edited `rag_module/safety/` and `rag_module/generation/generator_v2.py`.
> Since DEC-106 (2026-12-31, approved by the owner) all retrieval uses the real passages, not the template index.
> The working baseline is the current `rag_module/`, not `497a547`. Since DEC-076, questions that name a medicine
> or health topic are answered by quoting `data/corpus_real` (`cds_module/label_answerer.py`); the frozen pipeline
> answers the rest.

**DO NOT MODIFY OR REDESIGN:**
* Retrieval corpus: the published passages in `data/corpus_real` (DEC-106)
* Embedding model (`BAAI/bge-small-en`, 384 dimensions)
* BM25 sparse lexical retriever
* Reciprocal Rank Fusion (RRF, `k=60`)
* Cross-Encoder second-stage reranker (`cross-encoder/ms-marco-MiniLM-L-6-v2`)
* `EvidencePolicyEngine` and dynamic entity isolation rules
* `AnswerGroundingVerifier` contract and proposition extraction rules
* Grounding thresholds and fail-closed safety behavior
* Emergency triage interception logic
* Prompt-injection defense logic

> **Rule for Agents**: Do not attempt to alter RAG evaluation scores or relax grounding thresholds. Build **around** the frozen RAG engine.

---

## 4. Current Status & Phase Progress

* **Phase 0 (RAG Core Freeze)**: **COMPLETE & HARD FROZEN** (Commit `497a547`, 2,204 chunks, 190 pass).
* **Phase 1 (CDS Gateway & Security Boundary)**: **COMPLETE & VERIFIED** (`/cds/evaluate`, `/cds/screen-prescription`, 9/9 pass).
* **Phase 2 (Doctor Portal E2E Integration)**: **COMPLETE & VERIFIED** (Express Bridge 7/7 pass, Portal Responsibilities 25/25 pass, Doctor E2E 26/26 pass, Browser E2E verified).
* **Phase 3 (Multilingual Foundation)**: **COMPLETE & VERIFIED** (en, hi, mr, 16/16 pass).
* **Phase 4 (Secure Receptionist Integration)**: **COMPLETE & VERIFIED** (receptionist UI first built on port 5174, now part of the web app on 5173 (DEC-081), Express routes verified, 9/9 pass).
* **Phase 5 (Patient Self-Service Portal)**: **COMPLETE & VERIFIED** (patient UI first built on port 5175, now part of the web app on 5173 (DEC-081), Express endpoints verified, 14/14 pass).
* **Phase 6 (Post-Discharge Care & Follow-Up)**: **COMPLETE & VERIFIED** (Discharges migration 002, Doctor discharge creation, Patient discharge viewing, Restricted educational CDS).
* **Phase 7 (Prescription Image OCR Pipeline)**: **COMPLETE & VERIFIED** (OCR jobs migration 003, Multer magic-byte validation, offline Tesseract.js, Regex entity extraction, Clinician review invariant, 12/12 pass).
* **Phase 8 (Full-System Multi-Role Synthetic Journey)**: **COMPLETE & VERIFIED** (End-to-end multi-role lifecycle, negative security matrix, 20/20 pass).
* **Phase 9 (Secure Role Selection, Account Lifecycle & RBAC)**: **COMPLETE & VERIFIED** (Migration 004, 3-role entry selector, no universal passwords, cryptographic single-use activation, 12/12 pass, browser E2E verified).

---

## 5. How to Run the System

### A. Run MySQL Server (Port 3306)
```powershell
& "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysqld.exe" --datadir=".../scratch/mysql_data" --port=3306 --console
```

### B. Run Express EHR Backend with OCR (Port 5000)
```powershell
cd "Portal Major P/Bhumi/Doctor portal/backend"
node server.js
```

### C. Run FastAPI CDS Gateway & Frozen RAG (Port 8000)
```powershell
python -m uvicorn rag_module.api:app --host 127.0.0.1 --port 8000
```
* Interactive Docs (Swagger): `http://127.0.0.1:8000/docs`
* Health Endpoint: `http://127.0.0.1:8000/health`
* CDS Endpoint: `http://127.0.0.1:8000/cds/evaluate`

### D. Run Unified Healthcare Web Application (Port 5173)
```powershell
cd "frontend"
npm run dev
```
* Primary Web Application Entry URL: `http://localhost:5173`
* Unified Login: `http://localhost:5173/login`
* Single-Use Account Activation: `http://localhost:5173/activate`

### E. One-Command Master Startup Orchestrator
```powershell
# Run from repository root
npm start
# OR
powershell -ExecutionPolicy Bypass -File ./scripts/start_platform.ps1
```
Automatically verifies, starts, and health-checks MySQL (3306), FastAPI CDS Gateway (8000), Express EHR Backend (5000), and Unified Frontend (5173).

---


## 6. How to Test (Full Regression Suite)

The Node suites below, and eight more, run together against MySQL `rag_healthcare_test`, a test backend on 5001 and the gateway on 8000:
```powershell
$env:ALLOW_DESTRUCTIVE_DATABASE_TESTS="true"; $env:DB_NAME="rag_healthcare_test"; $env:DB_USER="cdss_test_user"; $env:TEST_EXPRESS_PORT="5001"; node tests/run_all_tests.js
```
Last run 2026-12-31 (after DEC-106): 19/21 suites passed. The doctor safety suite had an outdated expectation; corrected, it passed on its own. The Supabase suite fails one check: the configured Supabase host does not resolve in DNS. CI runs 8 of them from an empty database (`scripts/ci_integration.sh`). Python suites: 388 passed, 2 skipped, on the pinned `requirements.txt` (the knowledge suite needs `OPERATOR_SECRET` set to the test backend's value; since DEC-090 the test backend also needs `OPERATOR_SECRET_EXPIRES_AT` within 7 days, and `KNOWLEDGE_DATA_ROOT` set to the same scratch copy enables the disk-level checks; that copy must be the one the test DB last published to, otherwise publishing is refused with 409 "changed outside the Knowledge module"). Per-assertion counts for the Node suites were not re-counted on that date.

1. **RAG Core Regression (193 passed, 2 skipped, 2026-12-31, on the real corpus)**:
   ```powershell
   python -m pytest rag_module/tests/ -q
   ```
2. **CDS Gateway Suite (194 passed, 2026-12-31)**:
   ```powershell
   python -m pytest cds_module/ -v
   ```
3. **Express -> FastAPI Bridge Suite**:
   ```powershell
   node scratch/test_phase3_express_bridge.js
   ```
4. **Portal CDS Responsibilities Suite**:
   ```powershell
   node scratch/test_portal_cds_responsibilities.js
   ```
5. **Doctor Portal Automated E2E Suite**:
   ```powershell
   node scratch/test_doctor_portal_e2e.js
   ```
6. **Multilingual Foundation Suite (44 passed, 2026-12-31)**:
   ```powershell
   python -m pytest multilingual_module/tests/ -v
   ```
7. **Receptionist Endpoints Suite**:
   ```powershell
   node scratch/test_receptionist_endpoints.js
   ```
8. **Patient & Discharge Care Suite**:
   ```powershell
   node scratch/test_patient_and_discharge.js
   ```
9. **Prescription OCR Pipeline Suite**:
   ```powershell
   node scratch/test_prescription_ocr_pipeline.js
   ```
10. **Full-System Multi-Role Synthetic Journey**:
    ```powershell
    node scratch/test_full_system_multi_role_e2e.js
    ```
11. **Account Activation & RBAC Suite**:
    ```powershell
    node scratch/test_activation_and_role_mismatch.js
    ```
12. **Frontend Production Build Check**:
    ```powershell
    cd "frontend"; npm run build
    ```

---

## 7. Known Limitations (Documented, Not Bugs)

1. **Lazy Loading Cold-Start**:
   * The Cross-Encoder reranker is loaded into GPU/CPU memory on the first inference request (~1.5s cold-start), then dynamically switches to `"available"`.
2. **Compact Generator Capacity (`TinyLlama-1.1B-Chat`)**:
   * Local 1.1B generator occasionally generates conversational preambles or anaphora drift. The `AnswerGroundingVerifier` intercepts these fail-closed, withholding unverified answers safely. The web app does not use this generator; measured results: `docs/RAG_EVALUATION.md`.
3. **Corpus Coverage**:
   * The frozen index contains 2,204 chunks (the 2,176 marked DailyMed are template summaries, not label text) covering major cardiovascular, diabetic, and primary care medications. Unindexed entities correctly trigger policy abstentions (`abstained_policy`).

---

## 8. Milestone History

* `066f7a4`: **RAG Core Freeze** — Frozen RAG V2.10 backend with verified emergency safety and 100-query benchmark.
* `497a547`: **RAG API Hardening** — Hardened `/chat` contract, fixed Lipitor generic normalization, and prompt-injection early block.
* `218b718`: **Pre-Frontend Checkpoint** — Checkpoint commit before frontend integration.
* `a825690`: **Frontend Integration** — Integrated Doctor Dashboard and conversational assistant with live RAG `/chat`.
* `893155a`: **E2E Validation & Polish** — Polished 8-query demo pills, removed hardcoded emergency numbers, verified E2E fidelity.
* `58a2bcd`: **State Consolidation** — Consolidated documentation and baseline freeze.
* `7b0867b`: **Unified Platform Merge** — Integrated Frozen RAG V2.10, CDS Gateway, verified Doctor Portal, and Multilingual Foundation.

---

## 9. Authoritative Documentation Index

* [`FINAL_GOAL.md`](file:///E:/Major%20Project%20Code/FINAL_GOAL.md): Authoritative product completion contract & acceptance criteria.
* [`PROJECT_STATUS.md`](file:///E:/Major%20Project%20Code/PROJECT_STATUS.md): Living reality snapshot (verified vs reported functionality, test results).
* [`DECISIONS.md`](file:///E:/Major%20Project%20Code/DECISIONS.md): Canonical engineering decisions log (DEC-001 through DEC-120 as of 2027-01-01).
* [`FLOW.md`](file:///E:/Major%20Project%20Code/FLOW.md): Function-by-function execution and data-flow map.
* [`docs/RAG_EVALUATION.md`](docs/RAG_EVALUATION.md): RAG steps, where each one is, and measured results on the live corpus.
* [`docs/CURRENT_STATE.md`](file:///E:/Major%20Project%20Code/docs/CURRENT_STATE.md): Canonical state inventory and subsystem architecture.
* [`docs/DO_NOT_BREAK.md`](file:///E:/Major%20Project%20Code/docs/DO_NOT_BREAK.md): Non-negotiable architectural invariants & freeze rules.
* [`docs/ROADMAP.md`](file:///E:/Major%20Project%20Code/docs/ROADMAP.md): Multi-phase roadmap and verified milestones.

---

## 10. Mandatory AI Agent Operating Contract

Every future AI coding assistant working in this repository MUST strictly abide by these operating rules:

1. **Read Canonical Documents First**: Before proposing or executing meaningful code modifications, you MUST read `FINAL_GOAL.md`, `PROJECT_STATUS.md`, `DECISIONS.md`, and the relevant call path in `FLOW.md`.
2. **Establish Reality from Source Code**: Never trust an old summary over current source code. Always inspect actual files, routes, and tests.
3. **Protect the Frozen RAG Baseline**: Do NOT modify the FAISS index, embedding models, BM25, reranker, or grounding thresholds without explicit before-and-after benchmark evaluation and user authorization.
4. **Synchronize Decisions and Flow Maps**: Every meaningful code modification MUST update `DECISIONS.md` (recording context, decision, alternatives, trade-offs) and `FLOW.md` (updating the execution path and "Current Change" section) in the same commit.
5. **Mandatory User Quiz Gate**: Before implementing any meaningful code change, explain the execution path, trade-offs, and failure risks to the user, and test their understanding with targeted questions. Only proceed once the user demonstrates understanding.
6. **No Fabricated Claims**: Distinguish between Verified, Reported, Partially Verified, and Unverified results. Never invent credentials, endpoints, or benchmark metrics.
7. **No Unrequested Git Pushes**: Never execute `git push` without the user's explicit request.

