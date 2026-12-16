import sys, os
sys.path.insert(0, os.path.abspath("."))
import json
from cds_module.orchestrator import CDSOrchestrator
from cds_module.models import CDSEvaluateRequest

orch = CDSOrchestrator()
q = "How do I mix Amoxicillin oral suspension and how long can I store it?"
req = CDSEvaluateRequest(clinical_query=q, mode="patient", corpus_target="candidate", prefer_extractive=True)

# Run retrieve_and_evaluate steps
rag_res = orch.candidate_pipeline.query(q)
sources = rag_res.get("sources", [])
print(f"Retrieved {len(sources)} sources:")
for s in sources:
    print(s.get("chunk_id"), "|", s.get("title"))

res = orch._try_extractive_monograph_path(q, sources, audience="patient", pipeline=orch.candidate_pipeline)
if res:
    print("\nResult Answer:\n", res["answer"])
    print("Verification:\n", res["verification"]["is_grounded"])
else:
    print("Returned None!")
