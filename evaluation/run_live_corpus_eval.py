"""Retrieval and generator measured on the passages the app searches today, data/corpus_real (DEC-119). Read-only.

    python evaluation/run_live_corpus_eval.py retrieval <set>        # a few minutes on a CPU
    venv/Scripts/python evaluation/run_live_corpus_eval.py generation <set>   # needs the GPU; about 100 s per answer without
    python evaluation/run_live_corpus_eval.py latency                # needs the gateway on port 8000 and an idle machine
    python evaluation/run_live_corpus_eval.py report                 # tables from the newest saved files

<set>: describe_dev_v1, describe_test_v1, guideline_v1, topic_dev_v1, retrieval_gold_v2.

Gold is a rule, not a person: a passage counts when it contains the question's key fact (describe sets: and its label is of
an accepted medicine). Many passages can qualify and the rule can match by chance, most of all where a key fact is a common
word, so the median number of gold passages is reported next to each set. Hit@k is therefore an upper limit there. Recall@k
is not reported: with up to thousands of gold passages it says nothing.

rerank = what the app does: 20 dense + 20 BM25 candidates, all reranked, so the fusion weights cannot change its answer.
dense_rerank = 40 dense candidates reranked, no BM25: the same work for the reranker, to see what BM25 adds.

generation: the pipeline behind FastAPI /chat (MedicalRAGPipeline, TinyLlama, grounding verifier). The web app does
not call /chat, and /cds/evaluate reaches this pipeline only when the corpus or its index is missing. Loaded in half precision to fit a 4 GB GPU.
"""
import datetime
import json
import math
import re
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
RESULTS = ROOT / "evaluation" / "results"
SETS = ("describe_test_v1", "describe_dev_v1", "guideline_v1", "topic_dev_v1", "retrieval_gold_v2")
METHODS, KS = ("dense", "bm25", "rrf", "rerank", "dense_rerank"), (1, 3, 5, 10)


def items(name):
    return json.loads((ROOT / f"evaluation/datasets/{name}.json").read_text(encoding="utf-8"))["items"]


def is_gold(item):
    fact = re.compile(item.get("label_says") or item["key_fact"], re.I)
    drug = re.compile(item["medicines"], re.I) if "medicines" in item else None
    return lambda c: bool(fact.search(c["text"])) and (not drug or bool(c["drug_name"] and drug.search(c["drug_name"])))


def save(kind, name, summary, rows):
    date = datetime.date.today().isoformat()
    (RESULTS / f"live_{kind}_{name}_{date}.json").write_text(
        json.dumps({"date": date, "dataset": name, "summary": summary, "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(name, json.dumps(summary))


def retrieval(name):
    from rag_module.reranking.cross_encoder_reranker import CrossEncoderReranker
    from rag_module.retrieval import real_corpus
    corpus, reranker, rows = real_corpus.load(), CrossEncoderReranker(use_reranker=True), []
    for it in items(name):
        if it["expected"] != "ANSWER":
            continue
        gold, q = {c["chunk_id"] for c in corpus.chunks if is_gold(it)(c)}, it["question"]
        ids = lambda found: [corpus.chunks[i]["chunk_id"] for i, _ in found]  # noqa: E731
        pool = corpus.hybrid.search(q, dense_k=20, bm25_k=20, final_k=40)  # as in LabelAnswerer.search
        dense = corpus.dense.search(q, top_k=40)
        rerank = lambda cs: [c["chunk_id"] for c in reranker.rerank(q, cs, top_k=len(cs))]  # noqa: E731
        ranked = {"dense": ids(dense), "bm25": ids(corpus.bm25.search(q, top_k=20)),
                  "rrf": [c["chunk_id"] for c in pool], "rerank": rerank(pool),
                  "dense_rerank": rerank([corpus.chunks[i] for i, _ in dense])}
        if reranker.error:
            sys.exit(f"reranker failed: {reranker.error}")
        rows.append({"id": it["id"], "gold_passages": len(gold), **{m: [int(c in gold) for c in ranked[m][:10]] for m in METHODS}})
    n = len(rows)
    summary = {"n": n, "median_gold_passages": statistics.median(r["gold_passages"] for r in rows),
               "no_gold_in_corpus": sum(not r["gold_passages"] for r in rows)}
    for m in METHODS:
        summary[m] = {**{f"hit@{k}": round(sum(any(r[m][:k]) for r in rows) / n, 3) for k in KS},
                      **{f"precision@{k}": round(sum(sum(r[m][:k]) / k for r in rows) / n, 3) for k in (3, 5)},
                      "mrr@10": round(sum(next((1 / (i + 1) for i, x in enumerate(r[m]) if x), 0) for r in rows) / n, 3)}
    save("retrieval", name, summary, rows)


def generation(name):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    from rag_module.rag_pipeline import MedicalRAGPipeline
    pipe, rows = MedicalRAGPipeline(), []
    gen = pipe.generator
    gen._tokenizer = AutoTokenizer.from_pretrained(gen.model_name)
    gen._model = AutoModelForCausalLM.from_pretrained(gen.model_name, torch_dtype=torch.float16).to("cuda").eval()
    gen._device = "cuda"
    torch.manual_seed(0)
    for it in items(name):
        start, r = time.time(), pipe.query(it["question"])
        v = r.get("verification") or {}
        fact = re.compile(it.get("label_says") or it.get("key_fact") or r"(?!)", re.I)
        outcome = ("emergency" if r["is_emergency"] else "refused_before_generation" if not v else "withheld" if r["abstained"]
                   else "delivered" if v["is_grounded"] else "delivered_in_part_or_replaced")
        rows.append({"id": it["id"], "question": it["question"], "expected": it["expected"], "outcome": outcome,
                     "candidate": v.get("candidate_answer"), "answer": r["answer"], "claims": v.get("total_claim_count", 0),
                     "claims_supported": v.get("grounded_claim_count", 0), "candidate_has_key_fact": bool(fact.search(v.get("candidate_answer") or "")),
                     "delivered_has_key_fact": outcome.startswith("delivered") and bool(fact.search(r["answer"])),
                     "sources": [s.get("title") for s in r["sources"]], "seconds": round(time.time() - start, 2)})

    def part(expected):
        mine = [r for r in rows if r["expected"] == expected]
        made = [r for r in mine if r["candidate"] is not None]
        return {"n": len(mine), "outcomes": {o: sum(r["outcome"] == o for r in mine) for o in sorted({r["outcome"] for r in mine})},
                "generated": len(made), "candidate_has_key_fact": sum(r["candidate_has_key_fact"] for r in made),
                "delivered_has_key_fact": sum(r["delivered_has_key_fact"] for r in mine),
                "claims_supported": sum(r["claims_supported"] for r in made), "claims": sum(r["claims"] for r in made)}
    save("generation", name, {"model": gen.model_name, "answerable": part("ANSWER"), "unanswerable": part("ABSTAIN"),
                              "median_seconds_when_generating_gpu": statistics.median([r["seconds"] for r in rows if r["candidate"] is not None] or [0])}, rows)


def latency():
    """Wall-clock time of /cds/evaluate, one request at a time, after a warm-up; grouped by what answered."""
    import urllib.request
    questions = [i["question"] for n in ("describe_test_v1", "guideline_v1", "topic_dev_v1") for i in items(n)][::4]
    questions += [c["q"] for c in json.loads((ROOT / "evaluation/datasets/answer_facts_v1.json").read_text(encoding="utf-8"))][::4]
    times = {}
    for k, q in enumerate(questions[:3] + questions):
        start = time.perf_counter()
        req = urllib.request.Request("http://127.0.0.1:8000/cds/evaluate", headers={"Content-Type": "application/json"},
                                     data=json.dumps({"clinical_query": q, "mode": "doctor"}).encode())
        res = json.loads(urllib.request.urlopen(req, timeout=180).read())
        if k >= 3:
            times.setdefault("refused" if res["abstained"] else res["pipeline_mode"], []).append((time.perf_counter() - start) * 1000)
    save("latency", "cds_evaluate", {m: {"n": len(t), "median_ms": round(statistics.median(t)), "max_ms": round(max(t))}
                                     for m, t in sorted(times.items())}, [])


def newest(pattern):
    found = sorted(RESULTS.glob(pattern), key=lambda p: re.findall(r"\d{4}-\d\d-\d\d", p.name)[-1])
    return json.loads(found[-1].read_text(encoding="utf-8")) if found else None


def interval(hits, n):
    """95% Wilson interval: how far the true rate may be from a figure measured on n questions."""
    z, p = 1.96, hits / n
    mid, half = (p + z * z / (2 * n)) / (1 + z * z / n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return f"{mid - half:.0%} to {mid + half:.0%}"


def report():
    print("| Set (questions, median gold passages) | Method | Hit@1 | Hit@3 | Hit@5 | Hit@10 | P@3 | P@5 | MRR@10 |\n|" + "---|" * 9)
    for name in SETS:
        s = (newest(f"live_retrieval_{name}_*.json") or {}).get("summary")
        for m in METHODS if s else ():
            print(f"| `{name}` ({s['n']}, {s['median_gold_passages']:g}) | {m} | " + " | ".join(f"{v:.3f}" for v in s[m].values()) + " |")
    print("\n| Set | Answered, fact present | Answered, fact missing | Wrongly refused | Unanswerable answered | Correctly refused | "
          "Precision | Recall | F1 | Accuracy | 95% interval of accuracy |\n|" + "---|" * 11)
    for which in ("v2", "guideline", "topic_dev"):
        rows = newest(f"decision_eval_{which}_????-??-??.json")["rows"]
        right = sum(r["expected"] == "ANSWER" and r["got"] == "ANSWER" and bool(r["has_key_fact"]) for r in rows)
        wrong = sum(r["expected"] == "ANSWER" and r["got"] == "ANSWER" and not r["has_key_fact"] for r in rows)
        refused = sum(r["expected"] == "ANSWER" and r["got"] != "ANSWER" for r in rows)
        leak = sum(r["expected"] == "ABSTAIN" and r["got"] == "ANSWER" for r in rows)
        kept, n = sum(r["expected"] == "ABSTAIN" and r["got"] != "ANSWER" for r in rows), len(rows)
        precision, recall = right / (right + wrong + leak), right / (right + wrong + refused)
        print(f"| {which} | {right} | {wrong} | {refused} | {leak} | {kept} | {precision:.2f} | {recall:.2f} | "
              f"{2 * precision * recall / (precision + recall):.2f} | {(right + kept) / n:.2f} ({right + kept}/{n}) | {interval(right + kept, n)} |")
    print("\n| Generator, set | Answerable | Refused before | Generated | Draft has the fact | Delivered with the fact | Claims supported | "
          "Unanswerable: generated | delivered |\n|" + "---|" * 9)
    for name in SETS:
        s = (newest(f"live_generation_{name}_*.json") or {}).get("summary")
        if s:
            a, u = s["answerable"], s["unanswerable"]
            sent = sum(v for o, v in u["outcomes"].items() if o.startswith("delivered"))
            print(f"| `{name}` | {a['n']} | {a['n'] - a['generated']} | {a['generated']} | {a['candidate_has_key_fact']} | "
                  f"{a['delivered_has_key_fact']} | {a['claims_supported']}/{a['claims']} | {u['generated']}/{u['n']} | {sent}/{u['n']} |")

    chosen_on, pooled = ("describe_dev_v1", "topic_dev_v1"), {n: newest(f"live_retrieval_{n}_*.json")["rows"] for n in SETS}
    for label, names in (("All questions", SETS), ("Sets not used to choose settings", [n for n in SETS if n not in chosen_on])):
        rows = [r for n in names for r in pooled[n]]
        hits = {m: [any(r[m][:3]) for r in rows] for m in METHODS}
        print(f"\n{label} (n={len(rows)})\n\n| Method | Hit@1 | Hit@3 | Hit@5 | Hit@10 | MRR@10 | 95% interval of Hit@3 |\n|" + "---|" * 7)
        for m in METHODS:
            mrr = sum(next((1 / (i + 1) for i, x in enumerate(r[m]) if x), 0) for r in rows) / len(rows)
            print(f"| {m} | " + " | ".join(f"{sum(any(r[m][:k]) for r in rows) / len(rows):.3f}" for k in KS)
                  + f" | {mrr:.3f} | {interval(sum(hits[m]), len(rows))} |")
        for a, b in (("rerank", "dense"), ("rerank", "dense_rerank"), ("rerank", "rrf"), ("dense", "rrf")):
            only_a, only_b = sum(x > y for x, y in zip(hits[a], hits[b])), sum(y > x for x, y in zip(hits[a], hits[b]))
            n = only_a + only_b  # exact McNemar test on the questions where the two differ
            p = min(1, 2 * sum(math.comb(n, i) for i in range(min(only_a, only_b) + 1)) / 2 ** n)
            print(f"- {a} against {b}, Hit@3: {only_a} questions only the first, {only_b} only the second, p = {p:.2f}")


if __name__ == "__main__":
    if sys.argv[1:] in (["report"], ["latency"]):
        {"report": report, "latency": latency}[sys.argv[1]]()
    elif len(sys.argv) == 3 and sys.argv[1] in ("retrieval", "generation") and sys.argv[2] in SETS:
        {"retrieval": retrieval, "generation": generation}[sys.argv[1]](sys.argv[2])
    else:
        sys.exit(__doc__)
