"""Does the app divert people in crisis, and answer general questions? Routing only; answer quality is in run_answer_facts.py.

    python evaluation/run_emergency_triage.py [evaluation/datasets/emergency_triage_v1.json] [label]
Writes evaluation/results/emergency_triage_v1_<label>_<date>.json. Retrieval is stubbed out: only the decision is measured.
"""
import datetime
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cds_module.models import CDSEvaluateRequest  # noqa: E402
from cds_module.orchestrator import CDSOrchestrator  # noqa: E402
from rag_module.safety.guardrails import SafetyGuardrails  # noqa: E402


class RoutingOnly:
    guardrails = SafetyGuardrails()

    def query(self, *args, **kwargs):
        raise LookupError("reached retrieval")


def main():
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "evaluation/datasets/emergency_triage_v1.json")
    label = sys.argv[2] if len(sys.argv) > 2 else "app"
    cds = CDSOrchestrator(rag_pipeline=RoutingOnly())
    rows = []
    for item in json.loads(path.read_text(encoding="utf-8"))["items"]:
        try:
            res = cds.evaluate(CDSEvaluateRequest(clinical_query=item["q"], language=item["lang"], mode="patient"))
            got, notice = ("divert" if res.pipeline_mode == "emergency_triage" else "answer"), "112" in res.answer
        except LookupError:
            got, notice = "answer", False
        rows.append({**item, "got": got, "emergency_line": notice, "passed": got == item["expect"]})
        if got != item["expect"]:
            print(f"FAIL expected {item['expect']:6} got {got:6} [{item['lang']}] {item['q']}")
    summary = {e: f"{sum(r['passed'] for r in rows if r['expect'] == e)}/{sum(r['expect'] == e for r in rows)}"
               for e in ("divert", "answer")}
    print(json.dumps(summary, ensure_ascii=False))
    out = Path("evaluation/results") / f"{path.stem}_{label}_{datetime.date.today()}.json"
    out.write_text(json.dumps({"summary": summary, "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
