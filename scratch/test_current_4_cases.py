import sys, os
sys.path.insert(0, os.path.abspath("."))
from cds_module.orchestrator import CDSOrchestrator
from cds_module.models import CDSEvaluateRequest

orch = CDSOrchestrator()

test_queries = [
    {
        "id": "CASE_1_EXACT_MATCH",
        "query": "How much water do I add to reconstitute Amoxicillin 125 mg/5 mL oral suspension 80 mL bottle?",
        "mode": "doctor"
    },
    {
        "id": "CASE_2_MISSING_SPEC",
        "query": "How much water do I add to reconstitute Amoxicillin oral suspension?",
        "mode": "patient"
    },
    {
        "id": "CASE_3_DIFF_FORMULATION",
        "query": "What is the adult dosage of Amoxicillin capsules for ear, nose, or throat infections?",
        "mode": "doctor"
    },
    {
        "id": "CASE_4_MIX_PLUS_STORAGE",
        "query": "How do I mix Amoxicillin oral suspension and how long can I store it?",
        "mode": "patient"
    }
]

for t in test_queries:
    req = CDSEvaluateRequest(
        clinical_query=t["query"],
        mode=t["mode"],
        corpus_target="candidate",
        prefer_extractive=True
    )
    res = orch.evaluate(req)
    print(f"\n[{t['id']}] mode={t['mode']}")
    print(f"Query: {t['query']}")
    print(f"Status: {res.verification_status} | Grounded: {res.is_grounded} | Abstained: {res.abstained}")
    print(f"Pipeline Mode: {res.pipeline_mode}")
    print(f"Citations: {res.citations}")
    print(f"Answer: {res.answer}")
