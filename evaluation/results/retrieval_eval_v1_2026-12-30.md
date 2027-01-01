# Retrieval evaluation v1 — 2026-12-30

Dataset: retrieval_gold_v1 (developer-written, NOT clinician reviewed; hi/mr/gu questions machine-written, NOT native-speaker reviewed).

## Retrieval (n=120, hit@k = at least one gold chunk in the top k)

| Method | Hit@1 | Hit@3 | Hit@5 | Hit@10 | MRR@10 |
|---|---|---|---|---|---|
| dense | 0.867 | 0.95 | 0.975 | 0.992 | 0.911 |
| bm25 | 0.292 | 0.508 | 0.592 | 0.8 | 0.425 |
| rrf | 0.608 | 0.8 | 0.9 | 0.983 | 0.725 |
| rrf_rerank | 0.842 | 0.967 | 1.0 | 1.0 | 0.905 |

Precision and recall. The best possible precision with this gold is [1.0, 0.333, 0.2, 0.1] at k = [1, 3, 5, 10].
Same medicine = share of the top k chunks about the asked medicine, before the pipeline's entity filter.

| Method | P@1 | P@3 | P@5 | P@10 | Recall@3 | @5 | @10 | Same medicine @3 | @5 | @10 |
|---|---|---|---|---|---|---|---|---|---|---|
| dense | 0.867 | 0.317 | 0.195 | 0.099 | 0.95 | 0.975 | 0.992 | 0.911 | 0.867 | 0.75 |
| bm25 | 0.292 | 0.169 | 0.118 | 0.08 | 0.508 | 0.592 | 0.8 | 0.708 | 0.697 | 0.644 |
| rrf | 0.608 | 0.267 | 0.18 | 0.098 | 0.8 | 0.9 | 0.983 | 0.944 | 0.905 | 0.787 |
| rrf_rerank | 0.842 | 0.322 | 0.2 | 0.1 | 0.967 | 1.0 | 1.0 | 0.861 | 0.835 | 0.773 |

Fusion weight sweep (production is 0.5/0.5). Same questions for every row, so do not pick a weight from this alone.

| Dense | BM25 | Fused Hit@3 | Fused MRR@10 | Reranked Hit@3 | Reranked Hit@5 | Reranked MRR@10 |
|---|---|---|---|---|---|---|
| 1.0 | 0.0 | 0.95 | 0.911 | 0.967 | 1.0 | 0.905 |
| 0.9 | 0.1 | 0.933 | 0.889 | 0.967 | 1.0 | 0.905 |
| 0.7 | 0.3 | 0.9 | 0.852 | 0.967 | 1.0 | 0.905 |
| 0.6 | 0.4 | 0.867 | 0.762 | 0.967 | 1.0 | 0.905 |
| 0.5 | 0.5 | 0.8 | 0.725 | 0.967 | 1.0 | 0.905 |
| 0.4 | 0.6 | 0.692 | 0.616 | 0.908 | 0.933 | 0.846 |
| 0.3 | 0.7 | 0.65 | 0.569 | 0.908 | 0.933 | 0.846 |
| 0.0 | 1.0 | 0.508 | 0.425 | 0.908 | 0.933 | 0.846 |

This layer measures the frozen FAISS/BM25 index. In production it serves questions that do NOT name a medicine;
since DEC-076 a question naming a medicine is answered by quoting data/corpus_real (pipeline_mode label_quote).
When the frozen RAG answers, it passes the top 3 after reranking to the generator, so Hit@3 of rrf_rerank is its figure.

| Section or category (rrf_rerank) | n | Hit@3 | MRR@10 |
|---|---|---|---|
| Indications & Usage | 12 | 1.0 | 0.736 |
| Dosage & Administration | 12 | 1.0 | 1.0 |
| Contraindications | 12 | 1.0 | 0.958 |
| Warnings & Precautions | 12 | 1.0 | 1.0 |
| Adverse Reactions | 12 | 1.0 | 1.0 |
| Drug Interactions | 12 | 1.0 | 1.0 |
| Use in Specific Populations | 12 | 0.917 | 0.711 |
| Overdosage | 12 | 0.75 | 0.642 |
| Clinical Pharmacology | 12 | 1.0 | 1.0 |
| Boxed Warning | 12 | 1.0 | 1.0 |
