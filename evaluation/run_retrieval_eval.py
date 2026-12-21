"""Retrieval and answer/abstain evaluation on retrieval_gold_v1 (DEC-099). One command, results written, never retyped.

    python evaluation/run_retrieval_eval.py [--no-decision]

Retrieval layer (in process, frozen index, production settings 20 dense + 20 BM25 candidates, RRF k=60):
  recall@1/3/5/10 and MRR@10 against gold chunk ids, for dense, BM25, RRF fusion, and RRF + cross-encoder rerank.
  recall@k = share of questions with at least one gold chunk in the top k.
Decision layer (needs the gateway on 127.0.0.1:8000): POST /cds/evaluate, doctor mode; records which pipeline answered. ANSWER = not abstained and
  not diverted as an emergency. Reports the confusion matrix, over-abstention and leak rate separately, and whether
  answered items cite the asked-about medicine.
Writes evaluation/results/retrieval_eval_v1_<date>.json and .md.
"""
import datetime
import json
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


def scores(ranked, gold):
    gold = set(gold)
    hit_ranks = [i + 1 for i, c in enumerate(ranked[:10]) if c in gold]
    out = {f"recall@{k}": float(any(r <= k for r in hit_ranks)) for k in KS}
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
    ids = [m["chunk_id"] for m in dense.metadata]
    per = {"dense": [], "bm25": [], "rrf": [], "rrf_rerank": []}
    for it in items:
        q, gold = it["question"], it["gold_chunk_ids"]
        ranked = {
            "dense": [ids[i] for i, _ in dense.search(q, top_k=CANDIDATES)],
            "bm25": [ids[i] for i, _ in bm25.search(q, top_k=CANDIDATES)],
        }
        fused = hybrid.search(q, dense_k=CANDIDATES, bm25_k=CANDIDATES, final_k=CANDIDATES, rrf_k=DEFAULT_CONFIG.HYBRID_RRF_K)
        ranked["rrf"] = [c["chunk_id"] for c in fused]
        ranked["rrf_rerank"] = [c["chunk_id"] for c in reranker.rerank(q, fused, top_k=CANDIDATES)]
        for name, r in ranked.items():
            per[name].append({"id": it["id"], **scores(r, gold), "top3": r[:3]})
    table = {name: {m: mean(rows, m) for m in [f"recall@{k}" for k in KS] + ["mrr@10"]} for name, rows in per.items()}
    by_section = {}
    for it, row in zip(items, per["rrf_rerank"]):
        by_section.setdefault(it["section"], []).append(row)
    table_sections = {s: {"n": len(rows), "recall@3": mean(rows, "recall@3"), "mrr@10": mean(rows, "mrr@10")}
                      for s, rows in by_section.items()}
    return table, table_sections, per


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
        cites_drug = any(it["drug"].split(" (")[0].split("/")[0].lower() in json.dumps(c).lower() for c in res.get("citations", []))
        cites_section = it.get("section", "").lower() in json.dumps(res.get("citations", [])).lower() if it.get("section") else None
        rows.append({"id": it["id"], "language": it["language"], "expected": it["expected"],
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
        "by_language": {lang: f"{sum(r['got'] == 'ANSWER' for r in ok if r['language'] == lang and r['expected'] == 'ANSWER')}/"
                              f"{sum(1 for r in ok if r['language'] == lang and r['expected'] == 'ANSWER')} answered"
                        for lang in sorted({r['language'] for r in ok})},
    }
    return summary, rows


def main():
    data = json.loads(Path("evaluation/datasets/retrieval_gold_v1.json").read_text(encoding="utf-8"))
    retrieval_items = [i for i in data["items"] if i["layer"] == "retrieval"]
    decision_items = [i for i in data["items"] if i["layer"] == "decision"]
    date = datetime.date.today().isoformat()
    table, sections, per = retrieval_layer(retrieval_items)
    result = {"date": date, "dataset": data["version"], "review_status": data["review_status"],
              "settings": {"candidates_per_retriever": CANDIDATES, "rrf_k": DEFAULT_CONFIG.HYBRID_RRF_K,
                           "reranker": DEFAULT_CONFIG.RERANKER_MODEL_NAME, "production_final_top_k": DEFAULT_CONFIG.FINAL_TOP_K},
              "retrieval": {"n": len(retrieval_items), "by_method": table, "rrf_rerank_by_section": sections}, "retrieval_rows": per}
    if "--no-decision" not in sys.argv:
        result["decision"], result["decision_rows"] = decision_layer(decision_items)
    out = Path(f"evaluation/results/retrieval_eval_v1_{date}")
    out.with_suffix(".json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    md = [f"# Retrieval evaluation v1 — {date}", "", f"Dataset: {data['version']} ({data['review_status']}).", "",
          f"## Retrieval (n={len(retrieval_items)}, strict single-section gold)", "",
          "| Method | R@1 | R@3 | R@5 | R@10 | MRR@10 |", "|---|---|---|---|---|---|"]
    for name, t in table.items():
        md.append(f"| {name} | {t['recall@1']} | {t['recall@3']} | {t['recall@5']} | {t['recall@10']} | {t['mrr@10']} |")
    md += ["", "This layer measures the frozen FAISS/BM25 index. In production it serves questions that do NOT name a medicine;",
           "since DEC-076 a question naming a medicine is answered by quoting data/corpus_real (pipeline_mode label_quote).",
           "When the frozen RAG answers, it passes the top 3 after reranking to the generator, so R@3 of rrf_rerank is its figure.",
           "", "| Section (rrf_rerank) | n | R@3 | MRR@10 |", "|---|---|---|---|"]
    md += [f"| {s} | {v['n']} | {v['recall@3']} | {v['mrr@10']} |" for s, v in sections.items()]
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
