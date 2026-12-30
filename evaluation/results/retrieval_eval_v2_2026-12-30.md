# Retrieval evaluation v2 — 2026-12-30

Dataset: retrieval_gold_v2 (developer-written, NOT clinician reviewed).

## Retrieval (n=56, hit@k = at least one gold chunk in the top k)

| Method | Hit@1 | Hit@3 | Hit@5 | Hit@10 | MRR@10 |
|---|---|---|---|---|---|
| dense | 0.732 | 0.893 | 0.911 | 0.964 | 0.819 |
| bm25 | 0.304 | 0.464 | 0.571 | 0.607 | 0.404 |
| rrf | 0.643 | 0.857 | 0.946 | 0.946 | 0.746 |
| rrf_rerank | 0.732 | 0.875 | 0.875 | 0.964 | 0.809 |

Precision and recall. The best possible precision with this gold is [1.0, 0.554, 0.375, 0.209] at k = [1, 3, 5, 10].
Same medicine = share of the top k chunks about the asked medicine, before the pipeline's entity filter.

| Method | P@1 | P@3 | P@5 | P@10 | Recall@3 | @5 | @10 | Same medicine @3 | @5 | @10 |
|---|---|---|---|---|---|---|---|---|---|---|
| dense | 0.732 | 0.458 | 0.332 | 0.195 | 0.771 | 0.837 | 0.922 | n/a | n/a | n/a |
| bm25 | 0.304 | 0.19 | 0.164 | 0.114 | 0.33 | 0.452 | 0.515 | n/a | n/a | n/a |
| rrf | 0.643 | 0.399 | 0.314 | 0.188 | 0.687 | 0.855 | 0.899 | n/a | n/a | n/a |
| rrf_rerank | 0.732 | 0.446 | 0.318 | 0.195 | 0.757 | 0.812 | 0.914 | n/a | n/a | n/a |

Fusion weight sweep (production is 0.5/0.5). Same questions for every row, so do not pick a weight from this alone.

| Dense | BM25 | Fused Hit@3 | Fused MRR@10 | Reranked Hit@3 | Reranked Hit@5 | Reranked MRR@10 |
|---|---|---|---|---|---|---|
| 1.0 | 0.0 | 0.893 | 0.819 | 0.857 | 0.893 | 0.796 |
| 0.9 | 0.1 | 0.893 | 0.796 | 0.857 | 0.893 | 0.796 |
| 0.7 | 0.3 | 0.857 | 0.767 | 0.857 | 0.893 | 0.796 |
| 0.6 | 0.4 | 0.875 | 0.766 | 0.857 | 0.893 | 0.796 |
| 0.5 | 0.5 | 0.857 | 0.746 | 0.875 | 0.875 | 0.809 |
| 0.4 | 0.6 | 0.696 | 0.626 | 0.714 | 0.714 | 0.685 |
| 0.3 | 0.7 | 0.696 | 0.618 | 0.714 | 0.714 | 0.685 |
| 0.0 | 1.0 | 0.464 | 0.404 | 0.714 | 0.714 | 0.685 |

This layer measures the frozen FAISS/BM25 index. In production it serves questions that do NOT name a medicine;
since DEC-076 a question naming a medicine is answered by quoting data/corpus_real (pipeline_mode label_quote).
When the frozen RAG answers, it passes the top 3 after reranking to the generator, so Hit@3 of rrf_rerank is its figure.

| Section or category (rrf_rerank) | n | Hit@3 | MRR@10 |
|---|---|---|---|
| guideline | 30 | 0.9 | 0.82 |
| medicine_fact | 26 | 0.846 | 0.797 |
