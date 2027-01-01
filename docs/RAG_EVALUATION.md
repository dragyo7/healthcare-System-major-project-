# RAG: how it works, where it is, and how well it does

Measured 2027-01-01 on the passages the app searches today (`data/corpus_real`, 40,490 passages), DEC-119.
The October 2026 report on the retired index is in [`archive/RAG_EVALUATION_2026-10.md`](archive/RAG_EVALUATION_2026-10.md).

**Read this first**

- All questions were written by the developers and their AI assistant. No clinician has reviewed them.
- The sets are small (22 to 96 questions), so a difference of a few points between two methods means nothing.
- This measures software behaviour, not medical accuracy.

## 1. In short

| Part | Result | State |
|---|---|---|
| Ingestion | 40,490 passages, each checked word for word against its downloaded source | Done |
| Retrieval | Right passage in the top 3 for 60% to 93% of questions, depending on the set | Measured, with rule-made gold |
| Answers in the app | 28/56, 18/22 and 34/40 answers contain the key fact | Measured |
| Refusals in the app | 75 of 77 unanswerable questions refused | Measured |
| Generated answers (TinyLlama) | 4 of 148 questions got a delivered answer with the key fact | Measured; not used by the app |
| Clinical correctness | Unknown | **TODO: needs a clinician** |

The app is **extractive**: it finds passages and quotes them. It does not write answers with a language model.

## 2. Each step, and where it is

| Step | What it does and why | Where | Decision |
|---|---|---|---|
| 1. Collect | Downloads FDA labels (DailyMed XML) and MedlinePlus topics; reviewed CDC and Indian guideline pages are added as files | `scripts/build_real_corpus.py`, `scripts/add_knowledge_source.py` | DEC-076, DEC-086, DEC-107 |
| 2. Clean | Keeps label sections, tables and lists as text; drops bare headings | `section_text`, `says_something` in the same script | DEC-076 |
| 3. Chunk | Packs whole lines into passages of about 180 words and does not cut a sentence, except a run of over 300 words with no sentence end. Median 145 words, maximum 250. No overlap | `split_passages` | DEC-076 |
| 4. Add context | Puts "medicine (form) - section:" before each passage, so the search knows what it is about | `chunks_for` | DEC-076 |
| 5. Check | Fails if a passage is not in its source file, an ID repeats, or the text looks like a template | `check` | DEC-076 |
| 6. Embed | Turns each passage into 384 numbers; similar meanings give similar numbers | `BAAI/bge-small-en`, `rag_module/embeddings/bge_embedder.py` | frozen |
| 7. Index | Exact search by inner product on normalised vectors, which equals cosine similarity | FAISS `IndexFlatIP`, `rag_module/retrieval/real_corpus.py` | DEC-106 |
| 8. Dense search | 20 passages closest in meaning | `dense_retriever.py` | frozen |
| 9. BM25 search | 20 passages sharing rare words with the question (`k1=1.5`, `b=0.75`) | `bm25_retriever.py` | frozen |
| 10. Fuse (RRF) | Merges both lists by rank: `1/(60 + rank)` from each, added up, equal weight | `hybrid_retriever.py` | DEC-101 |
| 11. Rerank | Reads question and passage together and scores the pair. Slower, more exact | `cross_encoder_reranker.py` (`ms-marco-MiniLM-L-6-v2`) | DEC-106 |
| 12. Gate | Quotes up to 3 passages scoring 0 or more; otherwise refuses | `LabelAnswerer.search`, `cds_module/label_answerer.py` | DEC-106 |
| 13. Cite | Every quote carries its label title and link | `LabelAnswerer.quoted` | DEC-076 |

Questions take one of three routes in `LabelAnswerer._answer`:

- **Names a medicine**: quotes that medicine's own label only. Hybrid search is not used.
- **Describes a medicine** ("Which TB medicine can blur vision?"): finds labels that fit, then checks each with the reranker (DEC-108).
- **Anything else**: hybrid search, steps 8 to 12.

Emergencies and prompt-injection attempts are stopped before any of this.

## 3. Retrieval

`python evaluation/run_live_corpus_eval.py retrieval <set>` → `evaluation/results/live_retrieval_*_2027-01-01.json`

**What counts as correct.** A passage is right when it contains the question's key fact; for "describes a medicine" questions it must
also come from an accepted medicine's label. This is a text rule, not a person's judgement. Where the key fact is a common word, many
passages match by chance, so read the median number of matching passages: 14 is strict, 1,182 is loose.

- **Hit@k**: at least one right passage in the top k.
- **P@k (precision)**: share of the top k that is right.
- **MRR@10**: 1 divided by the position of the first right passage, averaged.
- Recall@k is not reported. With up to thousands of matching passages it would say nothing.

| Set (questions, median matching passages) | Method | Hit@1 | Hit@3 | Hit@5 | Hit@10 | P@3 | P@5 | MRR@10 |
|---|---|---|---|---|---|---|---|---|
| `describe_test_v1` (30, 14) | dense | 0.500 | 0.767 | 0.800 | 0.833 | 0.456 | 0.387 | 0.621 |
| `describe_test_v1` (30, 14) | bm25 | 0.100 | 0.267 | 0.300 | 0.367 | 0.122 | 0.120 | 0.196 |
| `describe_test_v1` (30, 14) | rrf | 0.367 | 0.567 | 0.700 | 0.800 | 0.289 | 0.280 | 0.501 |
| `describe_test_v1` (30, 14) | rerank | 0.400 | 0.600 | 0.600 | 0.833 | 0.367 | 0.327 | 0.509 |
| `describe_test_v1` (30, 14) | dense_rerank | 0.467 | 0.600 | 0.700 | 0.800 | 0.378 | 0.333 | 0.560 |
| `describe_dev_v1` (30, 19.5) | dense | 0.400 | 0.600 | 0.667 | 0.733 | 0.400 | 0.373 | 0.508 |
| `describe_dev_v1` (30, 19.5) | bm25 | 0.100 | 0.267 | 0.400 | 0.467 | 0.144 | 0.153 | 0.213 |
| `describe_dev_v1` (30, 19.5) | rrf | 0.267 | 0.533 | 0.633 | 0.767 | 0.278 | 0.293 | 0.426 |
| `describe_dev_v1` (30, 19.5) | rerank | 0.400 | 0.667 | 0.733 | 0.800 | 0.411 | 0.340 | 0.552 |
| `describe_dev_v1` (30, 19.5) | dense_rerank | 0.367 | 0.700 | 0.767 | 0.833 | 0.411 | 0.360 | 0.533 |
| `guideline_v1` (22, 16.5) | dense | 0.727 | 0.818 | 0.864 | 0.909 | 0.364 | 0.264 | 0.784 |
| `guideline_v1` (22, 16.5) | bm25 | 0.364 | 0.409 | 0.591 | 0.727 | 0.152 | 0.155 | 0.441 |
| `guideline_v1` (22, 16.5) | rrf | 0.545 | 0.818 | 0.864 | 0.909 | 0.348 | 0.255 | 0.696 |
| `guideline_v1` (22, 16.5) | rerank | 0.682 | 0.864 | 0.864 | 0.909 | 0.333 | 0.282 | 0.778 |
| `guideline_v1` (22, 16.5) | dense_rerank | 0.682 | 0.864 | 0.864 | 0.909 | 0.364 | 0.282 | 0.778 |
| `topic_dev_v1` (40, 1182.5) | dense | 0.825 | 0.900 | 0.925 | 0.950 | 0.700 | 0.600 | 0.863 |
| `topic_dev_v1` (40, 1182.5) | bm25 | 0.575 | 0.700 | 0.775 | 0.800 | 0.467 | 0.425 | 0.651 |
| `topic_dev_v1` (40, 1182.5) | rrf | 0.675 | 0.825 | 0.875 | 0.925 | 0.600 | 0.550 | 0.759 |
| `topic_dev_v1` (40, 1182.5) | rerank | 0.775 | 0.925 | 0.950 | 0.950 | 0.725 | 0.615 | 0.848 |
| `topic_dev_v1` (40, 1182.5) | dense_rerank | 0.775 | 0.875 | 0.925 | 0.950 | 0.708 | 0.610 | 0.836 |
| `retrieval_gold_v2` (56, 355.5) | dense | 0.446 | 0.554 | 0.643 | 0.821 | 0.351 | 0.332 | 0.539 |
| `retrieval_gold_v2` (56, 355.5) | bm25 | 0.196 | 0.375 | 0.482 | 0.625 | 0.196 | 0.171 | 0.322 |
| `retrieval_gold_v2` (56, 355.5) | rrf | 0.482 | 0.589 | 0.661 | 0.768 | 0.333 | 0.293 | 0.562 |
| `retrieval_gold_v2` (56, 355.5) | rerank | 0.411 | 0.679 | 0.732 | 0.857 | 0.393 | 0.350 | 0.549 |
| `retrieval_gold_v2` (56, 355.5) | dense_rerank | 0.429 | 0.714 | 0.768 | 0.839 | 0.381 | 0.350 | 0.575 |

`rerank` is what the app does (20 dense + 20 BM25, all reranked). `dense_rerank` reranks 40 dense passages and no BM25.
The `describe_*` rows test this search alone; the app answers those questions by another route (section 2).

**All 178 questions together, right passage in the top 3**

| Dense | BM25 | RRF | RRF + rerank (the app) | Dense + rerank |
|---|---|---|---|---|
| 126 (71%) | 74 (42%) | 117 (66%) | 132 (74%) | 133 (75%) |

**Is the difference real?** Exact McNemar test on Hit@3, which looks only at questions where two methods differ:

| Comparison | Only the first finds it | Only the second finds it | p, all 178 | p, the 108 not used for tuning |
|---|---|---|---|---|
| RRF + rerank against dense | 20 | 14 | 0.39 | 0.68 |
| RRF + rerank against dense + rerank | 5 | 6 | 1.00 | 0.62 |
| RRF + rerank against RRF | 23 | 8 | 0.01 | 0.12 |
| Dense against RRF | 17 | 8 | 0.11 | 0.42 |

So the app's search is **not proven better than dense search alone**. The p-values are not corrected for making four comparisons.

### What this shows

- **BM25 is the weak half.** Alone it is far behind dense search on every set.
- **Adding BM25 brings no measurable gain** here: the last two columns are a tie. The questions avoid the sources' wording, which works
  against BM25. Exact codes and names were not tested, so this is no proof that it should go.
- **The reranker repairs the damage RRF does** and puts the result slightly above dense search alone. The gain is small.
- **On `describe_test_v1` dense search alone did better** than the reranked list (23 against 18 of 30 in the top 3).

### What share does each search get, and why?

- 50/50. These are the code's defaults and were never tuned.
- In the app the shares **cannot change the answer**: all 40 candidates are reranked, and the reranker's score alone decides the order.
  What matters is the 20 + 20 split of candidates.

### Top 5 or top 10?

- The app shows at most 3 quotes, so **Hit@3 and P@3 matter most**.
- Hit@10 is the ceiling: what a better reranker could reach. On `retrieval_gold_v2` that is 0.857 against 0.679 at 3.

## 4. Answers of the app

`run_retrieval_eval.py <v2|guideline|topic_dev> --decision-only` asks the running app, then `run_live_corpus_eval.py report` makes the table
from `evaluation/results/decision_eval_*_2027-01-01.json`.

| Set | Answered, fact present | Answered, fact missing | Wrongly refused | Unanswerable answered | Correctly refused | Precision | Recall | F1 | Accuracy | 95% interval of accuracy |
|---|---|---|---|---|---|---|---|---|---|---|
| v2 | 28 | 9 | 19 | 0 | 40 | 0.76 | 0.50 | 0.60 | 0.71 (68/96) | 61% to 79% |
| guideline | 18 | 2 | 2 | 0 | 12 | 0.90 | 0.82 | 0.86 | 0.88 (30/34) | 73% to 95% |
| topic_dev | 34 | 3 | 3 | 2 | 23 | 0.87 | 0.85 | 0.86 | 0.88 (57/65) | 78% to 94% |

- **Precision**: of the answers given, how many contain the key fact. **Recall**: of the answerable questions, how many got it.
  **Accuracy**: right answers plus right refusals, out of all.
- `topic_dev` was used to choose settings, so its figures are optimistic. `v2` and `guideline` were not.
- "Fact present" is a word match and an upper limit: a quote can contain the word without answering the question.
- The two unanswerable questions it answered: the success rate of knee surgery "at this hospital", and a paracetamol dose for horses.
- Of the 28 misses on `v2`, 18 ask for guideline advice and 10 describe a medicine without naming it.

**Other sets** (same date, app route)

| Set | Result |
|---|---|
| Describes a medicine, `describe_test_v1` | 18/30 right, 3 wrong medicine only, 9 refused; 0/12 unanswerable answered |
| Names a medicine, `answer_facts_v1` | 60/60, and 10/10 refused |
| Names a medicine, `answer_facts_heldout_v1` | 50/50, and 10/10 refused |
| Side effects, `answer_facts_side_effects_v1` | 20/20 |
| Hindi, Marathi, Gujarati, `answer_facts_multilingual_v1` | 60/60, and 15/15 refused (not checked by native speakers) |
| Emergencies, `emergency_triage_v1` and `v2` | 43/43 diverted; 30/30 ordinary questions answered |

The 100% rows are regression sets: failures on them were fixed until they passed. They show that nothing broke, not that the app is always right.

## 5. Generated answers

`venv/Scripts/python evaluation/run_live_corpus_eval.py generation <set>` → `evaluation/results/live_generation_*_2027-01-01.json`

TinyLlama-1.1B is in the older pipeline (`rag_module/rag_pipeline.py`) behind the gateway's `/chat`. The web app does not call `/chat` (DEC-115).
`/cds/evaluate` reaches this pipeline only when `data/corpus_real` or its index is missing (`cds_module/orchestrator.py`, steps 4.7 and 6).
This is its first measurement on real passages.

| Set | Answerable | Stopped before writing | Drafts written | Draft has the fact | Delivered with the fact | Claims supported | Unanswerable: drafts | Unanswerable: delivered |
|---|---|---|---|---|---|---|---|---|
| `describe_test_v1` | 30 | 18 | 12 | 11 | 0 | 3/20 | 0/12 | 0/12 |
| `guideline_v1` | 22 | 18 | 4 | 0 | 0 | 0/7 | 0/12 | 0/12 |
| `topic_dev_v1` | 40 | 10 | 30 | 24 | 3 | 10/70 | 3/25 | 1/25 |
| `retrieval_gold_v2` | 56 | 29 | 27 | 9 | 1 | 4/60 | 6/40 | 0/40 |

- **The checker supported 17 of 157 statements** (11%) in drafts for answerable questions. That is a lower limit on truthfulness: the checker is strict
  and also rejects correct sentences, for example the draft naming carbamazepine and HLA-B\*1502. Human scoring of the drafts is **TODO**.
- 44 of 73 drafts contain the key fact, but only 4 answers with it were delivered.
- **One unanswerable question got a delivered answer**: the knee-surgery question above, with a sentence about an unrelated risk.
- Some delivered fragments are useless alone: "These urges can occur even after the dose has been reduced", without naming the medicine.
- **Conclusion**: keep quoting. This generator with this checker is not usable. Describe the project as extractive question answering.

Half precision on a 4 GB GPU, sampling seed 0. The median time per generated answer was 4 to 7 s; about 100 s was seen on the CPU (one question).

**Side by side with the app**, on the 118 answerable and 77 unanswerable questions both received (`v2`, `guideline`, `topic_dev`):

| | Quotes (the app) | TinyLlama draft | TinyLlama after the checks |
|---|---|---|---|
| Key fact in the text | 80/118 | 33/118 | 4/118 |
| Unanswerable refused | 75/77 | - | 76/77 |

Not equal in length: a quoted answer has a median of 276 to 358 words, a draft 44 to 50, so a quote has more room to contain the fact.

## 6. Response time

`python evaluation/run_live_corpus_eval.py latency` → `evaluation/results/live_latency_cds_evaluate_2027-01-01.json`.
Development laptop, CPU, one request at a time, after a warm-up, 54 questions. Gateway only, without Express or the browser.

| What answered | Questions | Median | Slowest |
|---|---|---|---|
| Emergency message | 2 | 10 ms | 16 ms |
| Label of a named medicine | 11 | 266 ms | 1.7 s |
| Hybrid or description search | 21 | 1.1 s | 2.7 s |
| Refused | 20 | 1.3 s | 2.0 s |

Prescription screening has its own benchmark (`evaluation/measure_screening_latency.py`, DEC-098). Many users at once: **not measured**.

## 7. What is done, and what is not

| Point | State |
|---|---|
| RAG steps built and recorded in `DECISIONS.md` | Done |
| Ingestion from real sources with checks | Done |
| Hit@k, precision, MRR on the live passages | Done, with rule-made gold |
| Answer and refusal matrix on the live app | Done |
| Generator measured | Done; result is poor and the app does not use it |
| Chunk size (180 words, no overlap) compared with others | **Not done.** Needs the corpus embedded again for each size |
| BM25 tested on exact names, codes and doses | **Not done** |
| Gold passages chosen by a person | **Not done** |
| Questions and answers reviewed by a clinician | **Not done** |
| Generated drafts scored by a person | **Not done** |
| Load test | **Not done** |

## 8. Run it again

```powershell
python evaluation/run_live_corpus_eval.py retrieval retrieval_gold_v2
venv/Scripts/python evaluation/run_live_corpus_eval.py generation retrieval_gold_v2
python evaluation/run_live_corpus_eval.py latency
python evaluation/run_live_corpus_eval.py report
```

The corpus, index and models are not in git: see [`REBUILD_DATA.md`](REBUILD_DATA.md).
