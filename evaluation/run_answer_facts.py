"""
Checks answers for the facts they must contain, not for a "grounded" label.

    venv/Scripts/python evaluation/run_answer_facts.py quotes     # new quoting answerer, real corpus
    venv/Scripts/python evaluation/run_answer_facts.py app        # the app's current path, default corpus
    venv/Scripts/python evaluation/run_answer_facts.py app-real   # the app's current path, real corpus

A question passes if it is answered from the right source and every required fact is present,
or if it should be refused and is. The facts are engineering checks, not clinical review.
answer_facts_multilingual_v1.json: Hindi, Marathi and Gujarati versions of English questions, written by the
developer's AI assistant and not yet checked by native speakers.
"""
import json
import pickle
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
CORPUS = ROOT / "data" / "corpus_real"


def quoting_answerer():
    from cds_module.label_answerer import load

    answerer = load()

    def ask(q, lang="en"):
        r = answerer.answer(q)
        return r["abstained"], r["answer"], [c["title"] for c in r["quotes"]]
    return ask


def app_answerer(real: bool):
    from cds_module.models import CDSEvaluateRequest
    from cds_module.orchestrator import CDSOrchestrator

    app = CDSOrchestrator()
    if real:  # point the opt-in slot at the new corpus, in this process only
        import faiss
        from cds_module.citation_verifier import CitationProvenanceVerifier
        from rag_module.rag_pipeline import MedicalRAGPipeline
        from rag_module.retrieval.bm25_retriever import BM25Retriever
        from rag_module.retrieval.dense_retriever import DenseRetriever
        with open(CORPUS / "candidate_meta.pkl", "rb") as f:
            meta = pickle.load(f)
        app._candidate_pipeline = MedicalRAGPipeline(
            dense_retriever=DenseRetriever(index=faiss.read_index(str(CORPUS / "candidate_index.bin")), metadata=meta),
            bm25_retriever=BM25Retriever.load(CORPUS / "candidate_bm25.pkl"))
        app._candidate_pipeline_initialized = True
        app._candidate_verifier = CitationProvenanceVerifier(str(CORPUS / "candidate_chunks.json"), include_baseline=False)

    def ask(q, lang="en"):
        r = app.evaluate(CDSEvaluateRequest(clinical_query=q, mode="doctor", language=lang,
                                            corpus_target="candidate" if real else "baseline"))
        return r.abstained, r.answer, [c.title for c in r.citations]
    return ask


def passes(case: dict, abstained: bool, answer: str, titles: list[str]) -> bool:
    if case.get("abstain"):
        return abstained
    if abstained:
        return bool(case.get("or_abstain"))
    sources = [case["source"]] + ([case["also_source"]] if "also_source" in case else [])
    return (all(any(re.search(s, t, re.I) for t in titles) for s in sources)
            and all(re.search(m, answer, re.I) for m in case["must"]))


def main():
    target = sys.argv[1]
    data = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "evaluation" / "datasets" / "answer_facts_v1.json"
    ask = quoting_answerer() if target == "quotes" else app_answerer(target == "app-real")
    rows = []
    for case in json.loads(data.read_text(encoding="utf-8")):
        start = time.time()
        abstained, answer, titles = ask(case["q"], case.get("lang", "en"))
        rows.append({**case, "passed": passes(case, abstained, answer, titles), "abstained": abstained,
                     "answer": answer, "titles": titles, "seconds": round(time.time() - start, 2)})
    answerable = [r for r in rows if not r.get("abstain")]
    refuse = [r for r in rows if r.get("abstain")]
    summary = {
        "target": target, "dataset": data.name,
        "answerable_passed": f"{sum(r['passed'] for r in answerable)}/{len(answerable)}",
        "answered_but_failed": sum(not r["passed"] and not r["abstained"] for r in answerable),
        "wrongly_refused": sum(not r["passed"] and r["abstained"] for r in answerable),
        "correctly_refused": f"{sum(r['passed'] for r in refuse)}/{len(refuse)}",
        "median_seconds": sorted(r["seconds"] for r in rows)[len(rows) // 2],
    }
    out = ROOT / "evaluation" / "results" / f"{data.stem}_{target}_{time.strftime('%Y-%m-%d')}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"summary": summary, "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    for r in rows:
        if not r["passed"]:
            print(f"FAIL {r['q']}\n   cites {r['titles'][:2]}\n   {' '.join(r['answer'].split())[:260]}")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
