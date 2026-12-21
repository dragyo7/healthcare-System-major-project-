"""Which component answers each benchmark question in production (read-only; DEC-090).

Runs CDSOrchestrator.evaluate in-process on the default (baseline) data and records, per question, whether the
label/topic quote answerer returned the answer, the frozen RAG pipeline (FAISS + BM25 + RRF + cross-encoder) was
queried, or an earlier step (emergency, injection, rules) answered. Writes evaluation/results/route_census_<date>.json.

    python evaluation/route_census.py
"""
import collections
import datetime
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cds_module.orchestrator import CDSOrchestrator  # noqa: E402
from cds_module.models import CDSEvaluateRequest  # noqa: E402

SETS = {
    "answer_facts_v1": "q", "answer_facts_heldout_v1": "q", "answer_facts_side_effects_v1": "q",
    "answer_facts_multilingual_v1": "q", "clinical_benchmark_100": "query",
}


def main():
    orch = CDSOrchestrator()
    seen = {}
    label = orch._answer_from_label
    rag = orch.rag_pipeline.query

    def label_wrapped(*a, **k):
        out = label(*a, **k)
        seen["label"] = out is not None
        return out

    def rag_wrapped(*a, **k):
        seen["rag"] = True
        return rag(*a, **k)

    orch._answer_from_label = label_wrapped
    orch.rag_pipeline.query = rag_wrapped
    rows, totals = [], collections.Counter()
    for name, field in SETS.items():
        items = json.loads((ROOT / "evaluation/datasets" / f"{name}.json").read_text(encoding="utf-8"))
        for item in items:
            seen.clear()
            res = orch.evaluate(CDSEvaluateRequest(clinical_query=item[field], mode="doctor"))
            route = "label_quote" if seen.get("label") else "frozen_rag" if seen.get("rag") else "earlier_step"
            totals[(name, route)] += 1
            totals[("ALL", route)] += 1
            rows.append({"set": name, "q": item[field], "route": route, "abstained": bool(getattr(res, "abstained", False))})
    summary = collections.defaultdict(dict)
    for (name, route), n in sorted(totals.items()):
        summary[name][route] = n
    out = ROOT / "evaluation/results" / f"route_census_{datetime.date.today().isoformat()}.json"
    out.write_text(json.dumps({"summary": summary, "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
