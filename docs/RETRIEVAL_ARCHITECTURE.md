# Retrieval Architecture & Evaluation Benchmark

> **Update (2026-12-31, DEC-106).** The app no longer uses the 2,204-passage template index described in this document. All retrieval runs on the real passages in `data/corpus_real` (40,490: DailyMed 36,745, MedlinePlus 3,577, CDC 46, Government of India 122). The old index stays on disk only to reproduce earlier measurements.

## 1. Architectural Overview

The Clinical Decision Support (CDS) Retrieval-Augmented Generation system uses a **two-stage hybrid retrieval pipeline** with reciprocal rank fusion (RRF) and cross-encoder reranking. This architecture combines the high recall of dense semantic embeddings with the precision of lexical keyword matching (crucial for exact drug names, dosages, and medical acronyms), followed by full cross-attention scoring for top-k candidates.

```
                  ┌────────────────────────┐
                  │ Clinical Query / Input │
                  └───────────┬────────────┘
                              │
               ┌──────────────┴──────────────┐
               ▼                             ▼
   ┌───────────────────────┐     ┌───────────────────────┐
   │    Dense Retriever    │     │   Lexical Retriever   │
   │   BAAI/bge-small-en   │     │    BM25 (own Okapi)   │
   │    FAISS IndexFlatIP  │     │   Tokenized Corpus    │
   │    (Top 15-30 chunks) │     │   (Top 15-30 chunks)  │
   └───────────┬───────────┘     └───────────┬───────────┘
               │                             │
               └──────────────┬──────────────┘
                              ▼
               ┌─────────────────────────────┐
               │    Reciprocal Rank Fusion   │
               │         RRF (k=60)          │
               │     Top 15-30 candidates    │
               └──────────────┬──────────────┘
                              │
                              ▼
               ┌─────────────────────────────┐
               │    Cross-Encoder Reranker   │
               │ ms-marco-MiniLM-L-6-v2      │
               │ (Full Query-Doc Attention)  │
               └──────────────┬──────────────┘
                              │
                              ▼
               ┌─────────────────────────────┐
               │   Evidence Policy Engine    │
               │  - Provenance Verification  │
               │  - Contradiction Detection  │
               │  - Minimum Confidence Gate  │
               │  - Top 5 in, max 3 to LLM   │
               └──────────────┬──────────────┘
                              │
                              ▼
               ┌─────────────────────────────┐
               │  Clinical Decision Support  │
               │      Response & Citations   │
               └─────────────────────────────┘
```

---

## 2. Component Specifications

### Stage 1A: Dense Semantic Retrieval
- **Embedding Model**: `BAAI/bge-small-en` (384 dimensions, cosine similarity via normalized inner product).
- **Index Engine**: FAISS (`IndexFlatIP`) with full exact search across 2,204 verified clinical chunks.
- **Role**: Captures conceptual relationships, clinical synonyms, symptom paraphrasing, and semantic context (e.g., "renal impairment" ↔ "kidney failure").

### Stage 1B: Lexical Retrieval (BM25)
- **Algorithm**: Okapi BM25 (`k1=1.5`, `b=0.75`) using regex word tokenization and lowercase normalization.
- **Role**: Matches exact terms: drug nomenclature, brand names, clinical codes, dosages (e.g., "500 mg", "Lisinopril", "ICMR-AMR-2022").

### Stage 1C: Reciprocal Rank Fusion (RRF)
Combines dense and sparse ranking lists without requiring score calibration or normalization:

$$\text{RRF\_Score}(d \in D) = \sum_{m \in \{\text{dense}, \text{bm25}\}} \frac{1}{k + \text{rank}_m(d)}$$

Where:
- $k = 60$ (standard smoothing constant to prevent top-rank bias)
- $\text{rank}_m(d)$ is the 1-based rank of document $d$ in system $m$.
- If $d$ does not appear in the top-k of system $m$, rank is treated as $\infty$ ($\frac{1}{\infty} = 0$).

### Stage 2: Cross-Encoder Reranking
- **Model**: `cross-encoder/ms-marco-MiniLM-L-6-v2`.
- **Mechanism**: Jointly processes `[CLS] Query [SEP] Chunk [SEP]` through 6 transformer layers, allowing every query token to attend directly to every chunk token.
- **Role**: Eliminates false positives from bag-of-words or bi-encoder vector dot products, scoring fine-grained clinical logic and conditioning.

---

## 3. Measured Results

> **Correction (2026-12-30, DEC-101).** An earlier table here (20 queries, "Hybrid R@3 90%") did not match its own data file,
> `docs/retrieval_benchmark_results.json`: there, hybrid and dense tie at R@3 85%, and only reranking reaches 90%. That run also
> used an index with a different hash from the frozen one. It is replaced by the runs below.

**Where this pipeline is used:** in the 325-question census (`evaluation/results/route_census_2026-12-21.json`) the label-quote path
handled 301 questions, earlier steps 12, and this hybrid pipeline 12, all of which it refused. The results below measure
a component, not the app's answers.

Source: `python evaluation/run_retrieval_eval.py --no-decision` → `evaluation/results/retrieval_eval_v1_2026-12-30.json`.
120 questions, 12 per label section, developer-written, **not clinician reviewed**; every question names a medicine.

### 3.1 Recall, precision and MRR

| Method | R@1 | R@3 | R@5 | R@10 | MRR@10 | P@5 (max 0.2) | Same medicine @3 | @5 | @10 |
|---|---|---|---|---|---|---|---|---|---|
| Dense | 0.867 | 0.950 | 0.975 | 0.992 | 0.911 | 0.195 | 0.911 | 0.867 | 0.750 |
| BM25 | 0.292 | 0.508 | 0.592 | 0.800 | 0.425 | 0.118 | 0.708 | 0.697 | 0.644 |
| RRF 50/50 | 0.608 | 0.800 | 0.900 | 0.983 | 0.725 | 0.180 | 0.944 | 0.905 | 0.787 |
| RRF + reranker | 0.842 | 0.967 | 1.000 | 1.000 | 0.905 | 0.200 | 0.861 | 0.835 | 0.773 |

- **Recall@k**: is the correct chunk in the top k? Each question has exactly one gold chunk.
- **Precision@k**: with one gold chunk it is recall@k / k, so it cannot exceed 0.2 at k=5 and adds no information here.
- **Same medicine@k**: share of the top k chunks about the asked medicine, before the pipeline's entity filter.
  The reranker finds the right section more often but lets in more chunks about other medicines.

### 3.2 How many chunks: 5 or 10

Express sends `top_k: 5`. The evidence policy judges those 5; the context builder passes at most 3 (`FINAL_TOP_K`) to the LLM.
Source: `python evaluation/run_context_depth.py` → `evaluation/results/context_depth_v1_2026-12-30.json`.

| Through the real pipeline | top_k = 5 | top_k = 10 |
|---|---|---|
| Answerable questions refused before generation | 19/120 | 9/120 |
| Gold chunk in the final context | 98/120 | 107/120 |
| Chunks about another medicine in the final context | 27/299 | 26/332 |
| **Unanswerable questions not refused** | **0/10** | **1/10** |

On this set 10 refuses fewer valid questions but lets one unanswerable question through. The larger set in 3.4 does not
repeat that cost, so the case for 5 is now weak. Still 5, because it is part of the frozen setup (see 3.4).

### 3.3 Fusion weights

Production uses equal weights (`dense_weight = bm25_weight = 1.0`). They are the code's defaults and were not tuned.

| Dense / BM25 | Fused R@3 | Reranked R@3 | Reranked MRR@10 |
|---|---|---|---|
| 100 / 0 | 0.950 | 0.967 | 0.905 |
| 90 / 10 | 0.933 | 0.967 | 0.905 |
| 70 / 30 | 0.900 | 0.967 | 0.905 |
| 60 / 40 | 0.867 | 0.967 | 0.905 |
| **50 / 50** | 0.800 | 0.967 | 0.905 |
| 40 / 60 | 0.692 | 0.908 | 0.846 |
| 30 / 70 | 0.650 | 0.908 | 0.846 |
| 0 / 100 | 0.508 | 0.908 | 0.846 |

> **Correction (2026-12-30, later audit)**: most v1 gold is template text, not real label text: every gold chunk in 144 of 159 v1 questions, and in 7 of 56 v2 questions. The scores show how well search finds sections of the frozen index, not medical accuracy (`RECTIFICATION_LIST.md` N15).

### 3.4 Questions that name no medicine (v2, DEC-102)

`python evaluation/build_no_medicine_gold.py` → `evaluation/datasets/retrieval_gold_v2.json`: 56 answerable questions
(30 from the guideline and topic chunks, 26 that describe a medicine without naming it) and 40 unanswerable ones (10 each:
invented conditions, medicines absent from both corpora, local or patient-record questions, near misses). Gold comes from
text rules, 1 to 13 chunks per question. Developer-written, **not clinician reviewed**.

| Method | Hit@1 | Hit@3 | Hit@5 | Hit@10 | MRR@10 | P@3 (max 0.554) | P@5 (max 0.375) | Recall@5 |
|---|---|---|---|---|---|---|---|---|
| Dense | 0.732 | 0.893 | 0.911 | 0.964 | 0.819 | 0.458 | 0.332 | 0.837 |
| BM25 | 0.304 | 0.464 | 0.571 | 0.607 | 0.404 | 0.190 | 0.164 | 0.452 |
| RRF 50/50 | 0.643 | 0.857 | 0.946 | 0.946 | 0.746 | 0.399 | 0.314 | 0.855 |
| RRF + reranker | 0.732 | 0.875 | 0.875 | 0.964 | 0.809 | 0.446 | 0.318 | 0.812 |

Hit@k = at least one gold chunk in the top k; recall@k = share of all gold chunks found (they differ here, unlike v1).
Weights: reranked Hit@3 is 0.857 to 0.875 for a dense share of 50% or more and 0.714 below it, the same cliff as v1.

| Through the real pipeline | top_k = 5 | top_k = 10 |
|---|---|---|
| Answerable questions refused before generation | 18/56 | 13/56 |
| A gold chunk in the final context | 33/56 | 37/56 |
| Unanswerable questions not refused at this gate | 14/40 | 14/40 |

**The running app** (`run_retrieval_eval.py v2 --decision-only` → `evaluation/results/decision_eval_v2_2026-12-30.json`):

| Path taken | Answerable (56) | Answers containing the key fact | Unanswerable (40) answered |
|---|---|---|---|
| Label quote | 45 answered | **at most 8/45** | **13** |
| Hybrid pipeline | 6 answered, 4 refused | 6/6 | 0 of the 6 that reached it |
| Emergency diversion | 1 (a question about a suicidal-thoughts warning) | | |

- "At most": the check looks for the key words, and three of the 8 contain them only in passing (n040, n052, n054).
- All 58 label quotes are marked `grounded`. That says the quote is word for word, not that it answers the question.
- **Cause**: `label_answerer.py` fires on any of 1,019 topic names, including generic ones ("Medicines", "Blood", "Health
  Facilities"), then quotes the best passage inside that topic with no minimum relevance. "Which germ most often causes a
  lung infection caught outside hospital?" returns the Health Facilities page. The hybrid index held the answer.
- Not fixed: this was a measurement-only change.

## 4. What the Results Mean

1. **BM25 does not help on this set.** Any dense share from 50% to 100% gives the same result after reranking. The questions
   deliberately avoid the label's wording, which works against BM25, so this does not show BM25 is useless for exact terms.
2. **The reranker makes up for equal-weight fusion**: R@3 0.800 before it, 0.967 after.
3. **On questions naming no medicine, neither fusion nor reranking beats dense search alone** (Hit@3 0.875 against 0.893; one
   question, so call it a tie). BM25 is weak there too.
4. **The app's weak point is routing, not search.** Most v2 questions never reach this pipeline (3.4).
5. **Not measured**: the faithfulness of TinyLlama answers. All 6 hybrid answers in 3.4 were extracted text, not generated.

---

## 5. V2.9 Grounding Verifier & Final Safety Gate

In RAG V2.9, post-generation grounding verification is integrated directly downstream of candidate LLM generation:

```
[Candidate Answer] ──> [AnswerGroundingVerifier] ──> [Grounded?] ──YES──> [Returned with Citations]
                                                           │
                                                           NO
                                                           ▼
                                                [Fail-Closed Withholding + Disclaimer]
```

- **Proposition Deconstruction**: Decomposes candidate text into atomic assertions and extracts standardized `(subject, predicate, target_object, numeric_value, unit, qualifiers)`.
- **Dynamic Entity Isolation**: Checks claim entities against dynamic corpus-derived metadata (e.g. DailyMed SPL monograph titles) without static dictionaries.
- **Fail-Closed Suppression**: If any proposition exhibits an unsupported claim, contradiction, entity mismatch, or numeric conflict, the user-facing answer is withheld (`abstained=True`) while internal diagnostic provenance is fully preserved in `/rag/trace`.

---

## 6. RAG V2.10 Hard Freeze & Evaluation Metrics Distinction

The RAG backend is **HARD FROZEN at Commit `497a547`** (DailyMed 2,204 chunks, FAISS `index_v2.bin`, `meta_v2.pkl`, BM25, Cross-Encoder, `EvidencePolicyEngine`, and `AnswerGroundingVerifier`).

When analyzing system performance, future researchers and examiners must distinguish between three orthogonal performance axes:

| Evaluation Axis | Metric & Observation | Architectural Rationale & Behavior |
| :--- | :--- | :--- |
| **1. Safety & Hallucination Leakage** | **Not measured (TODO)** | The verifier withholds answers it cannot match to the retrieved text, but it does not check that the text is about the right medicine; one wrong-medicine answer was marked grounded (see FINAL_GOAL.md, Grounding Verification). The earlier "0.0%" is withdrawn. |
| **2. Answer Coverage vs. Over-Abstention** | **~62% Direct Answer Rate / ~38% Conservative Abstention** | The local 1.1B generator occasionally generates conversational preambles that fail exact token verification. The system conservatively withholds these answers (`withheld_verification_failure`) rather than risk clinical misinformation. Coverage optimization is scheduled for Phase 8. |
| **3. Latency Profile** | **~154 ms Retrieval (p50) / ~1.2s Generation on CPU** | Two-stage retrieval is fast (<160ms); generation latency is bounded by local CPU execution of TinyLlama. Suitable for interactive desktop CDS. |
