# CDSS Healthcare — future architecture (documented, not built)

Status: planning notes, recorded 2026-12-21. Nothing here is implemented. The current system is text-only
and should stay that way until the text layer is reviewed by clinicians and in use at a clinic.

## Where the system is today

| Layer | Today | Seam where future work attaches |
|---|---|---|
| Knowledge sources | DailyMed labels, MedlinePlus topics, reviewed pages in `data/knowledge_sources/` | a new source type is one more reader in `scripts/build_real_corpus.py` producing passages with provenance |
| Storage | passages in JSON + FAISS vector index + BM25 (`data/corpus_real`) | passages carry stable IDs (`chunk_id`, `document_id`, `set_id`) that other stores can reference |
| Retrieval / answering | entity resolution → section intent → rerank → verbatim quote (`cds_module/label_answerer.py`); frozen RAG for the rest | the answerer takes a list of candidate passages; any store that returns passages can feed it |
| Patient data | MySQL EHR behind Express; PII stripped before CDS calls | CDS receives a sanitised context object, not database rows |

The design rule for everything below: **add stores beside the passage store, linked by IDs; do not replace it.**

## 1. Graph storage (storage layer, not a drug graph)

Purpose: connect records that are not similar text, e.g. a patient → their images → the reports about
them → the knowledge passages cited in a decision.

- Options: PostgreSQL with relational link tables first (no new server; fits the existing SQL skills);
  a property graph (Neo4j, Apache AGE inside PostgreSQL) only once queries need multi-hop traversal.
- Migration: nodes are the existing IDs (patient id, `document_id`, `chunk_id`); edges are new tables.
  The vector index stays the text search; the graph answers "what is linked to this".
- Prerequisite: a decision on which relations matter clinically, written down before choosing a database.

## 2. Imaging (X-ray, scans)

- Needs: DICOM storage (an object store or a PACS such as Orthanc), de-identification before any model
  sees an image, a model validated for the specific task, and clinician sign-off on every result.
- Retrieval: image embeddings in a separate vector index; results linked to the patient and report nodes.
- Regulatory: image-based diagnosis is software as a medical device in most jurisdictions (India: CDSCO
  Medical Device Rules). Treat as a separate project with its own validation.

## 3. Wider OCR and document extraction

- Today: prescription images only (Tesseract.js, clinician confirmation required).
- Next: lab reports and discharge summaries. Same invariant: extracted values are proposals until a
  clinician confirms them. Store the original file, the extracted text and the confirmed values separately.

## 4. Longitudinal patient record

- Structured vitals, labs, diagnoses (ICD-10), medications over time, in MySQL tables, not text.
- Lets CDS checks use real values (renal function for dosing, potassium for interactions) instead of
  asking the clinician.
- Cross-referencing a patient with knowledge stays one-way: patient facts select which passages to quote;
  knowledge text never writes into the record.

## 5. Multimodal and structured retrieval

- One query planner choosing between text search, structured lookup (SQL) and image search, each
  returning items with provenance. The answer step keeps today's rule: quote or show sources, never
  invent clinical content.

## Milestones (suggested order)

1. Clinician review of the current text answers and rules; deploy at one clinic. *(prerequisite)*
2. Indian medicine source (CDSCO / NFI) through `data/knowledge_sources/`.
3. Structured vitals and labs in the patient record; CDS checks that use them.
4. Lab-report OCR with confirmation.
5. Link tables (graph-shaped data in PostgreSQL/MySQL) between patients, documents and passages.
6. Imaging pilot as a separate, validated project.

## Dependencies to decide later

GPU capacity for image models; object storage and backup for images; a de-identification tool; whether
to move the EHR from MySQL to PostgreSQL before adding graph or vector extensions.
