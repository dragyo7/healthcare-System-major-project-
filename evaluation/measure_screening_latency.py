"""How long does medication screening take? Re-measures the FINAL_GOAL "sub-15ms" claim (DEC-098).

    python evaluation/measure_screening_latency.py [runs]

Two numbers, both on this machine:
  in_process: CDSOrchestrator.screen_prescription() called directly (rules + allergy classes + label quotes)
  http:       POST http://127.0.0.1:8000/cds/screen-prescription (needs the gateway running)
Writes evaluation/results/screening_latency_<date>.json. Times are wall-clock milliseconds.
"""
import datetime
import json
import platform
import statistics
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cds_module.models import PrescriptionScreenRequest  # noqa: E402
from cds_module.orchestrator import CDSOrchestrator  # noqa: E402

CASES = [
    {"name": "interaction (atorvastatin + clarithromycin)", "allergies": [], "active_medications": ["Atorvastatin"],
     "candidate_medications": ["Clarithromycin"]},
    {"name": "allergy class (penicillin allergy, amoxicillin)", "allergies": ["Penicillin"], "active_medications": [],
     "candidate_medications": ["Amoxicillin"]},
    {"name": "no match (two unrelated drugs)", "allergies": [], "active_medications": ["Metformin"],
     "candidate_medications": ["Cetirizine"]},
    {"name": "five drugs", "allergies": ["Sulfa"], "active_medications": ["Warfarin", "Metformin", "Amlodipine"],
     "candidate_medications": ["Ibuprofen", "Omeprazole"]},
]


def summary(ms):
    ms = sorted(ms)
    return {"runs": len(ms), "median_ms": round(statistics.median(ms), 2),
            "p95_ms": round(ms[int(0.95 * (len(ms) - 1))], 2), "max_ms": round(ms[-1], 2)}


def main():
    runs = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    cds = CDSOrchestrator(rag_pipeline=None)
    result = {"date": datetime.date.today().isoformat(), "machine": platform.platform(), "python": platform.python_version(),
              "runs_per_case": runs, "cases": []}
    for case in CASES:
        body = {k: v for k, v in case.items() if k != "name"}
        req = PrescriptionScreenRequest(**body)
        cds.screen_prescription(req)  # warm-up (loads rules and labels once)
        local = []
        for _ in range(runs):
            t = time.perf_counter()
            out = cds.screen_prescription(req)
            local.append((time.perf_counter() - t) * 1000)
        row = {"case": case["name"], "screen_status": out.screen_status, "in_process": summary(local)}
        try:
            data = json.dumps(body).encode()
            http = []
            for i in range(runs + 1):
                r = urllib.request.Request("http://127.0.0.1:8000/cds/screen-prescription", data=data,
                                           headers={"Content-Type": "application/json"})
                t = time.perf_counter()
                urllib.request.urlopen(r, timeout=10).read()
                if i:  # first call is warm-up
                    http.append((time.perf_counter() - t) * 1000)
            row["http"] = summary(http)
        except OSError as e:
            row["http"] = f"not measured: {e}"
        result["cases"].append(row)
        print(row)
    out = Path(f"evaluation/results/screening_latency_{result['date']}.json")
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
