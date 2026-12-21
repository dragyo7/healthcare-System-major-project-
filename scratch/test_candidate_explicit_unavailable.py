"""
scratch/test_candidate_explicit_unavailable.py

Verifies that if a candidate request is issued and the candidate bundle cannot be loaded
(or candidate pipeline is None), the CDS gateway returns an explicit unavailable result
without silently falling back to the frozen baseline.
"""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from cds_module.models import CDSEvaluateRequest
from cds_module.orchestrator import CDSOrchestrator

def test_explicit_unavailable_behavior():
    print("Testing explicit candidate unavailable behavior (no silent fallback)...")
    orch = CDSOrchestrator()

    # Simulate missing / uninitialized candidate pipeline
    orch._candidate_pipeline = None
    orch._candidate_pipeline_initialized = True

    req = CDSEvaluateRequest(
        clinical_query="What is the dosage for Metformin?",
        corpus_target="candidate",
        mode="doctor",
        candidate_medications=["Metformin"]
    )

    res = orch.evaluate(req)

    print(f"Status: {res.verification_status}")
    print(f"Answer: {res.answer}")
    print(f"Abstained: {res.abstained}")
    print(f"Citations: {len(res.citations)}")

    assert res.verification_status == "candidate_corpus_unavailable", f"Expected candidate_corpus_unavailable, got {res.verification_status}"
    assert res.abstained is True, "Expected abstained == True"
    assert len(res.citations) == 0, "Expected 0 citations"
    assert "unavailable" in res.answer.lower(), "Expected explicit unavailable message"

    print("PASSED: Explicit unavailable result confirmed with ZERO silent baseline fallback.")

if __name__ == "__main__":
    test_explicit_unavailable_behavior()
