# Rebuilding the data a fresh clone does not have

> **Update (2026-12-31, DEC-106).** The app no longer uses the 2,204-passage template index described in this document. All retrieval runs on the real passages in `data/corpus_real` (40,490: DailyMed 36,745, MedlinePlus 3,577, CDC 46, Government of India 122). The old index stays on disk only to reproduce earlier measurements.

Large generated files are not in git (`.gitignore`: `*.bin`, `*.pkl`, `data/corpus_real/candidate_chunks.json`).
Without them the gateway still starts, but answers less well. `GET /ready` shows which parts are present.

| What | Used for | Rebuild | Needs |
| --- | --- | --- | --- |
| `rag_module/data/faiss_index/` (`index_v2.bin`, `bm25_index.pkl`, `meta_v2.pkl`) | Frozen RAG index (2,204 chunks), not used by the app since DEC-106; only for repeating old measurements | `python scripts/build_and_lock_indices.py` (source `data/normalized/expanded_production_chunks.json` is in git) | Embedding model download on first run |
| `data/corpus_real/candidate_chunks.json` (+ `candidate_index.bin`, `candidate_index_sha256.json`, `candidate_meta.pkl`, `candidate_bm25.pkl`) | Medicine and health-topic answers, quoted from FDA labels and MedlinePlus (DEC-076). `/ready` field `label_corpus_ready` | `python scripts/build_real_corpus.py`, then `--check` | Network access to DailyMed and MedlinePlus; about an hour |
| `data/corpus_real/interaction_evidence.json` | Source for `pair_quotes.json.gz` (that file is in git) | `python scripts/build_interaction_evidence.py`, then `--check` | The corpus above |

A rebuilt label corpus reflects the labels published on the day you run it, so quotes can differ from the
results files in `evaluation/results/`. Rerun `python evaluation/run_answer_facts.py app` after a rebuild.

## Checksums of the files the 2026-12-22 evaluations ran on (DEC-100)

`evaluation/results/*_2026-12-22.*` were produced with exactly these files. A rebuild may differ byte for byte
(a new embedding run or newer labels); a restored copy must match. Check with
`sha256sum -c docs/data_checksums_2026-12-22.txt` (Git Bash) from the repository root.
