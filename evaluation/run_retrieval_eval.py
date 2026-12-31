"""Retrieval and answer/abstain evaluation on a gold set (DEC-099, DEC-101, DEC-102). One command, results written, never retyped.

    python evaluation/run_retrieval_eval.py [v1|v2] [--no-decision | --decision-only]

v1 (default): questions naming a medicine. v2: questions naming none, plus 40 unanswerable ones.

Retrieval layer (in process, frozen index, production settings 20 dense + 20 BM25 candidates, RRF k=60):
  recall@1/3/5/10 and MRR@10 against gold chunk ids, for dense, BM25, RRF fusion, and RRF + cross-encoder rerank.
  hit@k = share of questions with at least one gold chunk in the top k. recall@k = share of the gold chunks found.
  Every v1 question has exactly one gold chunk, so there hit@k = recall@k and precision@k = recall@k / k (at most 0.2 at
  k=5). v2 questions have 1 to 13 gold chunks.
  same_medicine@k (v1 only) = share of the top k chunks that are about the asked medicine (exact title match; combinations count as
  other medicines). It is the precision figure that can move: chunks about another medicine are the risky ones.
  Measured before the pipeline's own entity filter, which drops other medicines' chunks when it recognises the name.
  Weight sweep: the same questions with other dense/BM25 weights, before and after reranking (production is 0.5/0.5).
Decision layer (needs the gateway on 127.0.0.1:8000): POST /cds/evaluate, doctor mode; records which pipeline answered. ANSWER = not abstained and
  not diverted as an emergency. Reports the confusion matrix, over-abstention and leak rate separately, and whether
  answered items cite the asked-about medicine.
Writes evaluation/results/retrieval_eval_<set>_<date>.json and .md (decision_eval_... with --decision-only).
"""
import datetime
import functools
import json
import re
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rag_module.config.rag_config import DEFAULT_CONFIG  # noqa: E402
from rag_module.retrieval.bm25_retriever import BM25Retriever  # noqa: E402
from rag_module.retrieval.dense_retriever import DenseRetriever  # noqa: E402
from rag_module.retrieval.hybrid_retriever import HybridRetriever  # noqa: E402
from rag_module.reranking.cross_encoder_reranker import CrossEncoderReranker  # noqa: E402

KS = (1, 3, 5, 10)
CANDIDATES = 20
DENSE_SHARES = (1.0, 0.9, 0.7, 0.6, 0.5, 0.4, 0.3, 0.0)


def scores(ranked, gold, medicine_of, medicine):
    gold = set(gold)
    hit_ranks = [i + 1 for i, c in enumerate(ranked[:10]) if c in gold]
    out = {f"hit@{k}": float(any(r <= k for r in hit_ranks)) for k in KS}
    out.update({f"recall@{k}": sum(r <= k for r in hit_ranks) / len(gold) for k in KS})
    out.update({f"precision@{k}": sum(r <= k for r in hit_ranks) / k for k in KS})
    if medicine:
        out.update({f"same_medicine@{k}": sum(medicine_of[c] == medicine for c in ranked[:k]) / k for k in KS})
    out["mrr@10"] = 1 / hit_ranks[0] if hit_ranks else 0.0
    return out


def mean(rows, key):
    return round(sum(r[key] for r in rows) / len(rows), 3) if rows else None


def retrieval_layer(items):
    dense = DenseRetriever(config=DEFAULT_CONFIG)
    if DEFAULT_CONFIG.BM25_INDEX_PATH.exists():
        bm25 = BM25Retriever.load(DEFAULT_CONFIG.BM25_INDEX_PATH)
    else:
        bm25 = BM25Retriever()
        bm25.fit(dense.metadata)
    hybrid = HybridRetriever(dense_retriever=dense, bm25_retriever=bm25, config=DEFAULT_CONFIG)
    reranker = CrossEncoderReranker(model_name=DEFAULT_CONFIG.RERANKER_MODEL_NAME, use_reranker=True)
    dense.search, bm25.search = functools.cache(dense.search), functools.cache(bm25.search)  # the sweep repeats queries
    ids = [m["chunk_id"] for m in dense.metadata]
    medicine_of = {m["chunk_id"]: m["title"].split(" - ")[0] for m in dense.metadata}
    per = {"dense": [], "bm25": [], "rrf": [], "rrf_rerank": []}
    sweep = {w: {"fused": [], "reranked": []} for w in DENSE_SHARES}
    for it in items:
        q, gold = it["question"], it["gold_chunk_ids"]
        ranked = {
            "dense": [ids[i] for i, _ in dense.search(q, top_k=CANDIDATES)],
            "bm25": [ids[i] for i, _ in bm25.search(q, top_k=CANDIDATES)],
        }
        fused = hybrid.search(q, dense_k=CANDIDATES, bm25_k=CANDIDATES, final_k=CANDIDATES, rrf_k=DEFAULT_CONFIG.HYBRID_RRF_K)
        ranked["rrf"] = [c["chunk_id"] for c in fused]
        # Score every candidate from both retrievers once; each weighting below reuses these scores.
        pool = hybrid.search(q, dense_k=CANDIDATES, bm25_k=CANDIDATES, final_k=2 * CANDIDATES)
        ce = {c["chunk_id"]: c["rerank_score"] for c in reranker.rerank(q, pool, top_k=len(pool))}
        ranked["rrf_rerank"] = sorted(ranked["rrf"], key=ce.get, reverse=True)
        for name, r in ranked.items():
            per[name].append({"id": it["id"], **scores(r, gold, medicine_of, it.get("drug")), "top3": r[:3]})
        for w, rows in sweep.items():
            r = [c["chunk_id"] for c in hybrid.search(q, dense_k=CANDIDATES, bm25_k=CANDIDATES, final_k=CANDIDATES,
                                                      dense_weight=w, bm25_weight=1 - w)]
            rows["fused"].append(scores(r, gold, medicine_of, it.get("drug")))
            rows["reranked"].append(scores(sorted(r, key=ce.get, reverse=True), gold, medicine_of, it.get("drug")))
    metrics = list(scores([], [""], medicine_of, items[0].get("drug")))
    table = {name: {m: mean(rows, m) for m in metrics} for name, rows in per.items()}
    table_sweep = [{"dense": w, "bm25": round(1 - w, 1), **{f"{stage}_{m}": mean(rows, m) for stage, rows in by_stage.items()
                    for m in ("hit@3", "hit@5", "mrr@10")}} for w, by_stage in sweep.items()]
    by_section = {}
    for it, row in zip(items, per["rrf_rerank"]):
        by_section.setdefault(it.get("section") or it["category"], []).append(row)
    table_sections = {s: {"n": len(rows), "hit@3": mean(rows, "hit@3"), "mrr@10": mean(rows, "mrr@10")}
                      for s, rows in by_section.items()}
    return table, table_sections, table_sweep, per


def decision_layer(items):
    rows = []
    for it in items:
        body = json.dumps({"clinical_query": it["question"], "mode": "doctor"}).encode()
        req = urllib.request.Request("http://127.0.0.1:8000/cds/evaluate", data=body, headers={"Content-Type": "application/json"})
        try:
            res = json.loads(urllib.request.urlopen(req, timeout=180).read())
        except OSError as e:
            rows.append({"id": it["id"], "error": str(e)})
            continue
        answered = not res.get("abstained") and not res.get("is_emergency")
        cites_drug = "drug" in it and any(it["drug"].split(" (")[0].split("/")[0].lower() in json.dumps(c).lower() for c in res.get("citations", []))
        cites_section = it.get("section", "").lower() in json.dumps(res.get("citations", [])).lower() if it.get("section") else None
        rows.append({"id": it["id"], "language": it["language"], "expected": it["expected"], "category": it.get("category"),
                     "question": it["question"], "is_emergency": res.get("is_emergency"), "answer": res.get("answer"),
                     "has_key_fact": bool(re.search(it["key_fact"], " ".join((res.get("answer") or "").split()), re.I))
                     if answered and "key_fact" in it else None,
                     "cited": [c.get("title") for c in res.get("citations", [])],
                     "cites_gold_section": cites_section if answered else None,
                     "got": "ANSWER" if answered else "ABSTAIN", "cites_asked_medicine": cites_drug if answered else None,
                     "verification_status": res.get("verification_status"), "pipeline_mode": res.get("pipeline_mode")})
    ok = [r for r in rows if "error" not in r]
    cm = {f"{e}->{g}": sum(r["expected"] == e and r["got"] == g for r in ok) for e in ("ANSWER", "ABSTAIN") for g in ("ANSWER", "ABSTAIN")}
    exp_answer = [r for r in ok if r["expected"] == "ANSWER"]
    exp_abstain = [r for r in ok if r["expected"] == "ABSTAIN"]
    answered = [r for r in exp_answer if r["got"] == "ANSWER"]
    summary = {
        "n": len(rows), "errors": len(rows) - len(ok), "confusion": cm,
        "over_abstention": round(cm["ANSWER->ABSTAIN"] / len(exp_answer), 3) if exp_answer else None,
        "leak_rate_on_unanswerable": round(cm["ABSTAIN->ANSWER"] / len(exp_abstain), 3) if exp_abstain else None,
        "answered_by_pipeline": {m: sum(1 for r in ok if r["got"] == "ANSWER" and r["pipeline_mode"] == m)
                                 for m in sorted({r["pipeline_mode"] for r in ok if r["got"] == "ANSWER"})},
        "answered_citing_asked_medicine": f"{sum(bool(r['cites_asked_medicine']) for r in answered)}/{len(answered)}",
        "answered_citing_gold_section": f"{sum(bool(r['cites_gold_section']) for r in answered)}/{len(answered)}",
        "answered_with_key_fact_upper_limit": {m: f"{sum(bool(r['has_key_fact']) for r in answered if r['pipeline_mode'] == m)}/"
                                                  f"{sum(r['pipeline_mode'] == m for r in answered)}"
                                               for m in sorted({r["pipeline_mode"] for r in answered if r["has_key_fact"] is not None})},
        "by_language": {lang: f"{sum(r['got'] == 'ANSWER' for r in ok if r['language'] == lang and r['expected'] == 'ANSWER')}/"
                              f"{sum(1 for r in ok if r['language'] == lang and r['expected'] == 'ANSWER')} answered"
                        for lang in sorted({r['language'] for r in ok})},
    }
    return summary, rows


def main():
    # topic_dev: questions for choosing settings (DEC-106); guideline: the Indian guidelines (DEC-107). Decision layer only. v1 and v2 are for reporting.
    which = next((w for w in ("v2", "topic_dev", "guideline") if w in sys.argv), "v1")
    name = f"{which}_v1" if which in ("topic_dev", "guideline") else f"retrieval_gold_{which}"
    data = json.loads(Path(f"evaluation/datasets/{name}.json").read_text(encoding="utf-8"))
    retrieval_items = [i for i in data["items"] if i.get("layer") in ("retrieval", "both")]
    decision_items = [dict(i, language=i.get("language", "en")) for i in data["items"] if i.get("layer") in (None, "decision", "both")]
    date = datetime.date.today().isoformat()
    if "--decision-only" in sys.argv:
        summary, rows = decision_layer(decision_items)
        out = Path(f"evaluation/results/decision_eval_{which}_{date}.json")
        out.write_text(json.dumps({"date": date, "dataset": data["version"], "summary": summary, "rows": rows},
                                  ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps(summary, indent=1))
        return
    table, sections, sweep, per = retrieval_layer(retrieval_items)
    result = {"date": date, "dataset": data["version"], "review_status": data["review_status"],
              "settings": {"candidates_per_retriever": CANDIDATES, "rrf_k": DEFAULT_CONFIG.HYBRID_RRF_K,
                           "reranker": DEFAULT_CONFIG.RERANKER_MODEL_NAME, "production_final_top_k": DEFAULT_CONFIG.FINAL_TOP_K},
              "retrieval": {"n": len(retrieval_items), "by_method": table, "rrf_rerank_by_section": sections,
                            "weight_sweep": sweep}, "retrieval_rows": per}
    if "--no-decision" not in sys.argv:
        result["decision"], result["decision_rows"] = decision_layer(decision_items)
    out = Path(f"evaluation/results/retrieval_eval_{which}_{date}")
    out.with_suffix(".json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    md = [f"# Retrieval evaluation {which} — {date}", "", f"Dataset: {data['version']} ({data['review_status']}).", "",
          f"## Retrieval (n={len(retrieval_items)}, hit@k = at least one gold chunk in the top k)", "",
          "| Method | Hit@1 | Hit@3 | Hit@5 | Hit@10 | MRR@10 |", "|---|---|---|---|---|---|"]
    for name, t in table.items():
        md.append(f"| {name} | {t['hit@1']} | {t['hit@3']} | {t['hit@5']} | {t['hit@10']} | {t['mrr@10']} |")
    best = [round(sum(min(len(i["gold_chunk_ids"]), k) / k for i in retrieval_items) / len(retrieval_items), 3) for k in KS]
    md += ["", f"Precision and recall. The best possible precision with this gold is {best} at k = {list(KS)}.",
           "Same medicine = share of the top k chunks about the asked medicine, before the pipeline's entity filter.", "",
           "| Method | P@1 | P@3 | P@5 | P@10 | Recall@3 | @5 | @10 | Same medicine @3 | @5 | @10 |", "|" + "---|" * 11]
    for name, t in table.items():
        md.append(f"| {name} | " + " | ".join(str(t[f"precision@{k}"]) for k in KS) + " | "
                  + " | ".join(str(t.get(f"{m}@{k}", "n/a")) for m in ("recall", "same_medicine") for k in KS[1:]) + " |")
    md += ["", "Fusion weight sweep (production is 0.5/0.5). Same questions for every row, so do not pick a weight from this alone.", "",
           "| Dense | BM25 | Fused Hit@3 | Fused MRR@10 | Reranked Hit@3 | Reranked Hit@5 | Reranked MRR@10 |", "|---|---|---|---|---|---|---|"]
    md += [f"| {r['dense']} | {r['bm25']} | {r['fused_hit@3']} | {r['fused_mrr@10']} | {r['reranked_hit@3']} | "
           f"{r['reranked_hit@5']} | {r['reranked_mrr@10']} |" for r in sweep]
    md += ["", "This layer measures the old template index, which the app stopped using in DEC-106. It is kept for comparison only.",
           "The app's own answers are measured by the answer / abstain layer.",
           "", "| Section or category (rrf_rerank) | n | Hit@3 | MRR@10 |", "|---|---|---|---|"]
    md += [f"| {s} | {v['n']} | {v['hit@3']} | {v['mrr@10']} |" for s, v in sections.items()]
    if "decision" in result:
        d = result["decision"]
        md += ["", f"## Answer / abstain (n={d['n']}, errors={d['errors']})", "", f"Confusion: {d['confusion']}",
               f"Over-abstention: {d['over_abstention']}; leak rate on unanswerable: {d['leak_rate_on_unanswerable']}",
               f"Answered by pipeline: {d['answered_by_pipeline']}",
               f"Answered items citing the asked medicine: {d['answered_citing_asked_medicine']}",
               f"Answered items quoting the asked label section: {d['answered_citing_gold_section']}",
               f"By language: {d['by_language']}"]
    out.with_suffix(".md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
