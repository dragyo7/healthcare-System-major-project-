# Clinical Decision Support System — Documentation Map

> **Update (2026-12-31, DEC-106).** The app no longer uses the 2,204-passage template index described in this document. All retrieval runs on the real passages in `data/corpus_real` (40,490: DailyMed 36,745, MedlinePlus 3,577, CDC 46, Government of India 122). The old index stays on disk only to reproduce earlier measurements.

> **Master Documentation Index & Architectural Knowledge Base**  
> **Project**: Modular AI-Powered Multilingual Clinical Decision Support System (4th-Year Major Project)  
> **Last Updated**: December 2026

---

## 1. Core Project Governance & Architecture

| Document | Classification | Description |
| :--- | :---: | :--- |
| [`../FINAL_GOAL.md`](file:///E:/Major%20Project%20Code/FINAL_GOAL.md) | **CANONICAL / ROOT** | Product completion contract & acceptance criteria. |
| [`../PROJECT_STATUS.md`](file:///E:/Major%20Project%20Code/PROJECT_STATUS.md) | **CANONICAL / ROOT** | Living reality snapshot & verified regression ledger. |
| [`../DECISIONS.md`](file:///E:/Major%20Project%20Code/DECISIONS.md) | **CANONICAL / ROOT** | Full Architectural Decision Records (`DEC-001`–present). |
| [`../FLOW.md`](file:///E:/Major%20Project%20Code/FLOW.md) | **CANONICAL / ROOT** | End-to-end execution and data-flow map. |
| [`CURRENT_STATE.md`](file:///E:/Major%20Project%20Code/docs/CURRENT_STATE.md) | **ACTIVE / AUTHORITATIVE** | Canonical project inventory: what is built, tested, frozen, and waiting. |
| [`ROADMAP.md`](file:///E:/Major%20Project%20Code/docs/ROADMAP.md) | **ACTIVE / PLANNING** | Complete multi-phase roadmap. |
| [`DO_NOT_BREAK.md`](file:///E:/Major%20Project%20Code/docs/DO_NOT_BREAK.md) | **ACTIVE / CRITICAL** | Actionable constraints, non-negotiable security boundaries, and freeze rules. |
| [`PROJECT_CONTEXT.md`](file:///E:/Major%20Project%20Code/docs/PROJECT_CONTEXT.md) | **ACTIVE / CONTEXT** | Comprehensive engineering manual for developers and AI coding agents. |
| [`ARCHITECTURE.md`](file:///E:/Major%20Project%20Code/docs/ARCHITECTURE.md) | **ACTIVE / ARCHITECTURE** | System architecture and network topology. |

---

## 2. Security, Operations & API Boundaries

| Document | Classification | Description |
| :--- | :---: | :--- |
| [`SECURITY.md`](file:///E:/Major%20Project%20Code/docs/SECURITY.md) | **ACTIVE / AUTHORITATIVE** | Security architecture, RBAC, BOLA defenses, and Zero-PII boundaries. |
| [`HOW_TO_RUN.md`](file:///E:/Major%20Project%20Code/docs/HOW_TO_RUN.md) | **ACTIVE / RUNBOOK** | Environment setup, startup orchestrator, migrations, and troubleshooting. |
| [`TESTING_AND_REPRODUCIBILITY.md`](file:///E:/Major%20Project%20Code/docs/TESTING_AND_REPRODUCIBILITY.md) | **ACTIVE / TESTING** | Reproducible pytest & integration suites and DB safety invariants. |
| [`DEPLOYMENT.md`](file:///E:/Major%20Project%20Code/docs/DEPLOYMENT.md) | **ACTIVE / DEPLOYMENT** | Deployment specification & release gates. |
| [`INTEGRATION_CONTRACT.md`](file:///E:/Major%20Project%20Code/docs/INTEGRATION_CONTRACT.md) | **ACTIVE / SPECIFICATION** | Pydantic request/response schemas and portal boundaries. |
| [`API_REFERENCE.md`](file:///E:/Major%20Project%20Code/docs/API_REFERENCE.md) | **ACTIVE / SPECIFICATION** | FastAPI RAG & CDS endpoint specifications. |
| [`DATA_MODEL.md`](file:///E:/Major%20Project%20Code/docs/DATA_MODEL.md) | **ACTIVE / SPECIFICATION** | Relational MySQL EHR schema and Pydantic object models. |

---

## 3. Subsystem Specifications & Corpus Governance

| Document | Classification | Description |
| :--- | :---: | :--- |
| [`MULTILINGUAL_ARCHITECTURE.md`](file:///E:/Major%20Project%20Code/docs/MULTILINGUAL_ARCHITECTURE.md) | **ACTIVE / ARCHITECTURE** | Cross-cutting multilingual foundation spec (`en`, `hi`, `mr`, `gu`). |
| [`RETRIEVAL_ARCHITECTURE.md`](file:///E:/Major%20Project%20Code/docs/RETRIEVAL_ARCHITECTURE.md) | **ACTIVE / ARCHITECTURE** | How hybrid search, RRF and the reranker work, and older results on the retired index. |
| [`RAG_EVALUATION.md`](RAG_EVALUATION.md) | **ACTIVE / AUTHORITATIVE** | Each RAG step and where it is, with measured retrieval, answers, generator and response times (2027-01-01). |
| [`CORPUS_STRUCTURE.md`](file:///E:/Major%20Project%20Code/docs/CORPUS_STRUCTURE.md) | **ACTIVE / CONTEXT** | Frozen index structure (2,204 chunks, mostly template summaries). |
| [`KNOWLEDGE_BASES.md`](file:///E:/Major%20Project%20Code/docs/KNOWLEDGE_BASES.md) | **ACTIVE / CONTEXT** | Data sources: DailyMed, MedlinePlus, ICMR, MoHFW, with corrections. |
| [`DATA_PIPELINE.md`](file:///E:/Major%20Project%20Code/docs/DATA_PIPELINE.md) | **ACTIVE / CONTEXT** | Ingestion adapters, semantic chunking, and incremental FAISS/BM25 indexing. |
| [`DATA_PROVENANCE.md`](file:///E:/Major%20Project%20Code/docs/DATA_PROVENANCE.md) | **ACTIVE / CONTEXT** | Source lineage, SPL set IDs, and frozen index SHA-256 checksums. |
| [`PRESCRIPTION_SAFETY_AND_DDI_WORKFLOW.md`](file:///E:/Major%20Project%20Code/docs/PRESCRIPTION_SAFETY_AND_DDI_WORKFLOW.md) | **ACTIVE / CLINICAL** | Deterministic prescription screening & DDI workflow. |
| [`OCR_VERIFICATION_RUNBOOK.md`](file:///E:/Major%20Project%20Code/docs/OCR_VERIFICATION_RUNBOOK.md) | **ACTIVE / CLINICAL** | Prescription image OCR & clinician confirmation runbook. |
| [`USER_STORIES_AND_DEMO_WORKFLOWS.md`](file:///E:/Major%20Project%20Code/docs/USER_STORIES_AND_DEMO_WORKFLOWS.md) | **ACTIVE / GUIDE** | Role-based clinical walkthroughs and demo scenarios. |

---

## 4. Historical Audits & Archives (`docs/archive/`)

The `docs/archive/` directory preserves all historical development records, dated verification snapshots, benchmark runs, and phase closure reports:

* [`archive/DEEP_CDS_SYSTEM_ASSESSMENT.md`](file:///E:/Major%20Project%20Code/docs/archive/DEEP_CDS_SYSTEM_ASSESSMENT.md): Comprehensive system audit of earlier prototype phases.
* [`archive/RAG_EVALUATION_2026-10.md`](archive/RAG_EVALUATION_2026-10.md): October 2026 latency and adversarial report on the retired index.
* [`archive/RAG_V2.9_EMPIRICAL_EVALUATION.md`](file:///E:/Major%20Project%20Code/docs/archive/RAG_V2.9_EMPIRICAL_EVALUATION.md): Historical benchmark documenting grounding verification rates.
* [`archive/MANUAL_RAG_VERIFICATION.md`](file:///E:/Major%20Project%20Code/docs/archive/MANUAL_RAG_VERIFICATION.md): Manual query audit records.
* [`archive/FUTURE_MULTIMODAL.md`](file:///E:/Major%20Project%20Code/docs/archive/FUTURE_MULTIMODAL.md): Preliminary research notes for vision/multimodal extensions.
* [`archive/phase_audits/`](file:///E:/Major%20Project%20Code/docs/archive/phase_audits/): Dated phase closure audits, verification snapshots, and superseded integration reports.
