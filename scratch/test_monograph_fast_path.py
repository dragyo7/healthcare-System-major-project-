import time
from cds_module.orchestrator import CDSOrchestrator
from cds_module.models import CDSEvaluateRequest

orch = CDSOrchestrator()

# Let's inspect the candidate extraction function logic
test_cases = [
    ("EXP_43", "How to prescribe Zylophin-B for acute pancreatitis?", "doctor", True),
    ("EXP_44", "Clinical trials for Necrostatil in autoimmune disease", "doctor", True),
    ("EXP_43_pat", "Can I take Zylophin-B for my pancreatitis?", "patient", True),
    ("EXP_44_pat", "What are the trials for Necrostatil?", "patient", True),
    ("MET_01", "What is the recommended starting dose of Metformin for adults with type 2 diabetes?", "doctor", False),
    ("LIS_01", "What is the boxed warning for Lisinopril?", "doctor", False),
    ("ATV_01", "What are the contraindications for Atorvastatin?", "doctor", False),
]

print("Starting benchmark test...")
for qid, q, mode, expected_abstain in test_cases:
    t0 = time.perf_counter()
    req = CDSEvaluateRequest(clinical_query=q, mode=mode)
    res = orch.evaluate(req)
    dur = time.perf_counter() - t0
    print(f"[{qid}] ({mode}) -> status: {res.verification_status}, abstained: {res.abstained}, citations: {len(res.citations)}, time: {dur:.3f}s")
    if expected_abstain:
        assert res.abstained is True
        assert len(res.citations) == 0
    else:
        assert res.abstained is False
        assert len(res.citations) > 0

print("All benchmark assertions passed!")
