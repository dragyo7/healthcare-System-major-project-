import sys, os
sys.path.insert(0, os.path.abspath("."))
import json
from cds_module.orchestrator import CDSOrchestrator
from cds_module.models import CDSEvaluateRequest

orch = CDSOrchestrator()
q = "How do I mix Amoxicillin oral suspension and how long can I store it?"
req = CDSEvaluateRequest(clinical_query=q, mode="patient", corpus_target="candidate", prefer_extractive=True)

# Debug the candidate generation inside _try_extractive_monograph_path
retrieval = orch.candidate_pipeline.retrieve(q, k=10)
sources = retrieval.get("sources", [])
print("Retrieved sources count:", len(sources))
for i, s in enumerate(sources[:5]):
    print(f"[{i}] {s.get('chunk_id')} | {s.get('section')}")

res = orch.evaluate(req)
print("\nEvaluation answer:")
print(res.answer)
