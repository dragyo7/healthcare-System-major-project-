# Rebuilding the data a fresh clone does not have

Large generated files are not in git (`.gitignore`: `*.bin`, `*.pkl`, `data/corpus_real/candidate_chunks.json`).
Without them the gateway still starts, but answers less well. `GET /ready` shows which parts are present.

| What | Used for | Rebuild | Needs |
| --- | --- | --- | --- |
| `rag_module/data/faiss_index/` (`index_v2.bin`, `bm25_index.pkl`, `meta_v2.pkl`) | Frozen RAG index (2,204 chunks), questions that name no medicine or topic | `venv/Scripts/python scripts/build_and_lock_indices.py` (source `data/normalized/expanded_production_chunks.json` is in git) | Embedding model download on first run |
| `data/corpus_real/candidate_chunks.json` (+ `candidate_index.bin`, `candidate_meta.pkl`, `candidate_bm25.pkl`) | Medicine and health-topic answers, quoted from FDA labels and MedlinePlus (DEC-076). `/ready` field `label_corpus_ready` | `venv/Scripts/python scripts/build_real_corpus.py`, then `--check` | Network access to DailyMed and MedlinePlus; about an hour |
| `data/corpus_real/interaction_evidence.json` | Source for `pair_quotes.json.gz` (that file is in git) | `venv/Scripts/python scripts/build_interaction_evidence.py`, then `--check` | The corpus above |

A rebuilt label corpus reflects the labels published on the day you run it, so quotes can differ from the
results files in `evaluation/results/`. Rerun `python evaluation/run_answer_facts.py app` after a rebuild.
