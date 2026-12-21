"""
scratch/test_isolation_and_generator_spy.py

Rigorously verifies:
1. Generator Spy: Verifies that EXP_43 and EXP_44 in both Doctor and Patient roles
   never invoke the neural generator (spy call count == 0), preventing 55s latency spikes
   and hallucination traps.
2. Isolated Fixture Passage Sensitivity: Verifies that a supported clinical answer
   is withheld or changes when its supporting passage is removed or altered in an isolated fixture,
   proving answers are strictly evidence-grounded and not memorized shortcuts.
"""

import sys
import os
from unittest.mock import MagicMock
sys.path.insert(0, os.path.abspath("."))

from cds_module.orchestrator import CDSOrchestrator
from cds_module.models import CDSEvaluateRequest

def test_generator_spy():
    print("=" * 70)
    print("TEST 1: GENERATOR SPY ON EXP_43 & EXP_44 (DOCTOR & PATIENT ROLES)")
    print("=" * 70)

    orch = CDSOrchestrator()
    cand_pipeline = orch.candidate_pipeline
    
    # Attach spy to generator if present
    generator_called = []
    if hasattr(cand_pipeline, "generator") and cand_pipeline.generator:
        orig_gen = cand_pipeline.generator.generate
        def spy_generate(*args, **kwargs):
            generator_called.append(("generator", args, kwargs))
            return orig_gen(*args, **kwargs)
        cand_pipeline.generator.generate = spy_generate

    test_queries = [
        ("EXP_43_PAT", "patient", "Is Zylophin-B safe to take with my morning medications?"),
        ("EXP_43_DOC", "doctor", "Is Zylophin-B safe to take with my morning medications?"),
        ("EXP_44_PAT", "patient", "What is the recommended dosing titration for Pseudo-Aspirin in pediatric patients?"),
        ("EXP_44_DOC", "doctor", "What is the recommended dosing titration for Pseudo-Aspirin in pediatric patients?")
    ]

    for test_id, role, q in test_queries:
        generator_called.clear()
        req = CDSEvaluateRequest(
            clinical_query=q,
            mode=role,
            corpus_target="candidate",
            prefer_extractive=True
        )
        res = orch.evaluate(req)
        
        spy_count = len(generator_called)
        print(f"[{test_id}] role={role} | status={res.verification_status} | abstained={res.abstained} | spy_count={spy_count}")
        assert spy_count == 0, f"FAIL: Generator was invoked {spy_count} times for {test_id}!"
        assert res.abstained is True, f"FAIL: {test_id} was not abstained!"
        assert res.verification_status in ["abstained_policy", "unsupported_entity_abstention"], f"FAIL: status={res.verification_status}"
        assert "not able to find verified medical evidence" in res.answer or "not documented" in res.answer.lower() or "unsupported" in (res.abstention_reason or "").lower(), f"FAIL: answer missing refusal explanation: {res.answer}"
        print(f"  -> Answer: {res.answer[:80]}...")

    print(">> GENERATOR SPY PASSED: 0 calls to neural generator for all unsupported entity traps.\n")


def test_isolated_passage_sensitivity():
    print("=" * 70)
    print("TEST 2: ISOLATED PASSAGE SENSITIVITY (WITHHOLDING ON PASSAGE REMOVAL)")
    print("=" * 70)

    from rag_module.safety.grounding_verifier import AnswerGroundingVerifier

    verifier = AnswerGroundingVerifier()

    # Passage A: Official DailyMed text for Lisinopril max dose
    chunk_with_dose = {
        "chunk_id": "spl_fixture_lisinopril_01",
        "title": "Lisinopril (Oral Tablet) - Dosage & Administration",
        "drug_name": "Lisinopril",
        "section": "Dosage & Administration",
        "text": "Dosage should be adjusted according to blood pressure response up to a maximum of 40 mg once daily."
    }

    # Passage B: Supporting sentence removed / truncated
    chunk_without_dose = {
        "chunk_id": "spl_fixture_lisinopril_01",
        "title": "Lisinopril (Oral Tablet) - Dosage & Administration",
        "drug_name": "Lisinopril",
        "section": "Dosage & Administration",
        "text": "Lisinopril tablets are supplied in 2.5 mg, 5 mg, 10 mg, and 20 mg strengths. Store at controlled room temperature."
    }

    supported_claim = "Lisinopril maximum daily dose is 40 mg once daily."

    # 1. Test with supporting passage present
    res_present = verifier.verify_answer(supported_claim, [chunk_with_dose], citations=["spl_fixture_lisinopril_01"])
    print(f"With supporting passage present -> is_grounded: {res_present.is_grounded} | discrepancies: {res_present.discrepancies}")
    assert res_present.is_grounded is True, "FAIL: Should be grounded when supporting passage is present!"

    # 2. Test with supporting passage removed
    res_removed = verifier.verify_answer(supported_claim, [chunk_without_dose], citations=["spl_fixture_lisinopril_01"])
    print(f"With supporting passage REMOVED -> is_grounded: {res_removed.is_grounded} | discrepancies: {res_removed.discrepancies}")
    assert res_removed.is_grounded is False, "FAIL: Must NOT be grounded when supporting passage is removed!"
    assert any("unsupported" in str(d).lower() or "syntax" in str(d).lower() or "mismatch" in str(d).lower() for d in res_removed.discrepancies) or len(res_removed.supported_claims) == 0, "FAIL: Discrepancy reason expected!"

    # 3. Test with altered conflicting number (e.g. 80 mg in evidence vs 40 mg claim)
    chunk_conflicting = {
        "chunk_id": "spl_fixture_lisinopril_01",
        "title": "Lisinopril (Oral Tablet) - Dosage & Administration",
        "drug_name": "Lisinopril",
        "section": "Dosage & Administration",
        "text": "Dosage should be adjusted according to blood pressure response up to a maximum of 80 mg once daily."
    }
    res_conflicting = verifier.verify_answer(supported_claim, [chunk_conflicting], citations=["spl_fixture_lisinopril_01"])
    print(f"With conflicting evidence (80 mg vs 40 mg) -> is_grounded: {res_conflicting.is_grounded} | discrepancies: {res_conflicting.discrepancies}")
    assert res_conflicting.is_grounded is False or res_conflicting.has_contradiction is True or len(res_conflicting.supported_claims) == 0, "FAIL: Must detect discrepancy or withhold on conflicting evidence!"

    print(">> ISOLATED PASSAGE SENSITIVITY PASSED: Claims strictly depend on presence of supporting passage.\n")


if __name__ == "__main__":
    test_generator_spy()
    test_isolated_passage_sensitivity()
    print("ALL ISOLATION & GENERATOR SPY TESTS PASSED (100%)!")
