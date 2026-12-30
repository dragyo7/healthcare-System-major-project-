"""What reaches the LLM at different top_k, through the real frozen pipeline (DEC-101, DEC-102). No answer is generated.

    python evaluation/run_context_depth.py [v1|v2]

Runs MedicalRAGPipeline.query on a gold set (see run_retrieval_eval.py) with top_k 5 (what Express sends) and 10. The evidence policy judges
those top_k chunks; the context builder then passes at most FINAL_TOP_K (3) of them on. Reports, per top_k: questions
refused before generation, a gold chunk in the final context, and (v1) chunks about another medicine in it.
The unanswerable questions should all be refused. This bypasses the label-quote path, which answers these in the app.
Writes evaluation/results/context_depth_<set>_<date>.json.
"""
import datetime
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rag_module.config.rag_config import DEFAULT_CONFIG  # noqa: E402
from rag_module.rag_pipeline import MedicalRAGPipeline  # noqa: E402


def main():
    which = "v2" if "v2" in sys.argv else "v1"
    items = json.loads(Path(f"evaluation/datasets/retrieval_gold_{which}.json").read_text(encoding="utf-8"))["items"]
    answerable = [i for i in items if i["layer"] in ("retrieval", "both")]
    unanswerable = [i for i in items if i["expected"] == "ABSTAIN"]
    pipeline = MedicalRAGPipeline(generator=object())  # never called: generate_answer=False
    medicine_of = {m["chunk_id"]: m["title"].split(" - ")[0] for m in pipeline.dense_retriever.metadata}

    def context(question, k):
        r = pipeline.query(question, mode="hybrid", top_k=k, generate_answer=False, verify_answer=False)
        return [c["chunk_id"] for c in r["sources"]]

    summary, rows = {}, []
    for k in (5, 10):
        got = [(it, context(it["question"], k)) for it in answerable]
        chunks = [(it, c) for it, ids in got for c in ids]
        refusals = [(it, context(it["question"], k)) for it in unanswerable]
        summary[f"top_k={k}"] = {
            "answerable": len(got),
            "refused_before_generation": sum(not ids for _, ids in got),
            "gold_in_context": sum(bool(set(it["gold_chunk_ids"]) & set(ids)) for it, ids in got),
            "max_chunks_in_context": max(len(ids) for _, ids in got),
            "chunks_in_context": len(chunks),
            "other_medicine_chunks": sum(medicine_of[c] != it["drug"] for it, c in chunks) if "drug" in answerable[0] else None,
            "unanswerable": len(unanswerable),
            "unanswerable_not_refused": sum(bool(ids) for _, ids in refusals),
        }
        rows += [{"top_k": k, "id": it["id"], "context": ids} for it, ids in got + refusals]
    date = datetime.date.today().isoformat()
    result = {"date": date, "dataset": f"retrieval_gold_{which}", "context_builder_max_chunks": DEFAULT_CONFIG.FINAL_TOP_K,
              "summary": summary, "rows": rows}
    Path(f"evaluation/results/context_depth_{which}_{date}.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
