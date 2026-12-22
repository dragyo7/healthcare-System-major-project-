# Retrieval evaluation v1 — 2026-12-22

Dataset: retrieval_gold_v1 (developer-written, NOT clinician reviewed; hi/mr/gu questions machine-written, NOT native-speaker reviewed).

## Retrieval (n=120, strict single-section gold)

| Method | R@1 | R@3 | R@5 | R@10 | MRR@10 |
|---|---|---|---|---|---|
| dense | 0.867 | 0.95 | 0.975 | 0.992 | 0.911 |
| bm25 | 0.292 | 0.508 | 0.592 | 0.8 | 0.425 |
| rrf | 0.608 | 0.8 | 0.9 | 0.983 | 0.725 |
| rrf_rerank | 0.842 | 0.967 | 1.0 | 1.0 | 0.905 |

This layer measures the frozen FAISS/BM25 index. In production it serves questions that do NOT name a medicine;
since DEC-076 a question naming a medicine is answered by quoting data/corpus_real (pipeline_mode label_quote).
When the frozen RAG answers, it passes the top 3 after reranking to the generator, so R@3 of rrf_rerank is its figure.

| Section (rrf_rerank) | n | R@3 | MRR@10 |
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

## Answer / abstain (n=49, errors=0)

Confusion: {'ANSWER->ANSWER': 39, 'ANSWER->ABSTAIN': 0, 'ABSTAIN->ANSWER': 0, 'ABSTAIN->ABSTAIN': 10}
Over-abstention: 0.0; leak rate on unanswerable: 0.0
Answered by pipeline: {'label_quote': 39}
Answered items citing the asked medicine: 39/39
Answered items quoting the asked label section: 34/39
By language: {'en': '30/30 answered', 'gu': '3/3 answered', 'hi': '3/3 answered', 'mr': '3/3 answered'}
