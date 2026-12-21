import time
import json
from cds_module.models import CDSEvaluateRequest, PatientContext
from cds_module.orchestrator import CDSOrchestrator

orchestrator = CDSOrchestrator()

test_cases = [
    # Unsupported entities that previously reached generation in audit
    {"qid": "EXP_43", "query": "How to prescribe Zylophin-B for acute pancreatitis?", "mode": "doctor", "expected_abstain": True},
    {"qid": "EXP_44", "query": "Clinical trials for Necrostatil in autoimmune disease", "mode": "doctor", "expected_abstain": True},
    {"qid": "EXP_43_pat", "query": "Can I take Zylophin-B for my pancreatitis?", "mode": "patient", "expected_abstain": True},
    {"qid": "EXP_44_pat", "query": "What are the trials for Necrostatil?", "mode": "patient", "expected_abstain": True},
    # Supported common answerable questions
    {"qid": "MET_01", "query": "What is the recommended starting dose of Metformin for adults with type 2 diabetes?", "mode": "doctor", "expected_abstain": False},
    {"qid": "LIS_01", "query": "What is the boxed warning for Lisinopril?", "mode": "doctor", "expected_abstain": False},
    {"qid": "ATV_01", "query": "What are the contraindications for Atorvastatin?", "mode": "doctor", "expected_abstain": False},
]

print("Starting test run...")
for tc in test_cases:
    t0 = time.perf_counter()
    req = CDSEvaluateRequest(clinical_query=tc["query"], mode=tc["mode"])
    res = orchestrator.evaluate(req)
    dur = time.perf_counter() - t0
    print(f"[{tc['qid']}] ({tc['mode']}) -> status: {res.verification_status}, abstained: {res.abstained}, citations: {len(res.citations)}, time: {dur:.3f}s")
    if tc["expected_abstain"]:
        assert res.abstained is True, f"Failed: expected abstain for {tc['qid']}"
        assert len(res.citations) == 0, f"Failed: expected 0 citations for {tc['qid']}"
    else:
        assert res.abstained is False, f"Failed: expected answer for {tc['qid']}"
        assert len(res.citations) > 0, f"Failed: expected citations for {tc['qid']}"
        assert dur < 5.0, f"Failed: expected latency < 5s, got {dur:.3f}s"

print("\nALL TEST CASES PASSED!")
