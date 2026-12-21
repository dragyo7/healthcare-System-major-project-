"""
scratch/test_passage_mutation_fixture.py

Proves causal grounding and fail-closed safety by demonstrating that:
1. When a supporting passage is present and authentic, a grounded answer is produced with exact claims and citations.
2. When the supporting passage is mutated (altering/removing the clinical claims), the supported claims CANNOT be verified and the answer is withheld fail-closed or replaced with non-contradictory claims.
3. When the supporting passage is deleted entirely from the isolated retrieval index, the pipeline abstains fail-closed with 0 citations.
"""

import sys
import os
import json
import copy

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from cds_module.orchestrator import CDSOrchestrator
from cds_module.models import CDSEvaluateRequest
from rag_module.safety.grounding_verifier import AnswerGroundingVerifier

def run_passage_mutation_test():
    print("==========================================================================")
    print("   ISOLATED PASSAGE MUTATION & DELETION CAUSAL GROUNDING TEST              ")
    print("==========================================================================\n")

    orchestrator = CDSOrchestrator()
    verifier = orchestrator.rag_pipeline.grounding_verifier

    # 1. Authentic Boxed Warning chunk for Ciprofloxacin
    authentic_cipro_chunk = {
        "chunk_id": "spl_178dc379_ciprofloxacin_boxed_warning_001",
        "doc_id": "spl_178dc379_ciprofloxacin",
        "drug_name": "ciprofloxacin",
        "formulation": "tablet",
        "section": "BOXED WARNING",
        "text": (
            "WARNING: SERIOUS ADVERSE REACTIONS INCLUDING TENDINITIS, TENDON RUPTURE, "
            "PERIPHERAL NEUROPATHY, CENTRAL NERVOUS SYSTEM EFFECTS AND EXACERBATION OF MYASTHENIA GRAVIS. "
            "Fluoroquinolones, including ciprofloxacin, have been associated with disabling and potentially "
            "irreversible serious adverse reactions that have occurred together, including tendinitis and tendon rupture."
        )
    }

    # 2. Mutated chunk where tendon rupture & tendinitis claims are removed
    mutated_cipro_chunk = copy.deepcopy(authentic_cipro_chunk)
    mutated_cipro_chunk["text"] = (
        "WARNING: Ciprofloxacin tablets are synthetic antimicrobial agents for oral administration. "
        "Clinical trials in adult patients show common adverse reactions including nausea, diarrhea, and headache."
    )

    query = "What are the serious adverse reactions highlighted in the boxed warning for Ciprofloxacin?"
    supported_claim_sentence = "Ciprofloxacin is associated with serious adverse reactions including tendinitis and tendon rupture."

    print("--- Test Phase 1: Verification Against Authentic Passage ---")
    ver_authentic = verifier.verify_answer(
        answer=supported_claim_sentence,
        evidence_chunks=[authentic_cipro_chunk],
        citations=[authentic_cipro_chunk["chunk_id"]]
    )
    print(f"Authentic Verification: is_grounded={ver_authentic.is_grounded}, grounded_claims={ver_authentic.grounded_claim_count}/{ver_authentic.total_claim_count}")
    assert ver_authentic.is_grounded is True, "Authentic passage MUST verify the claim!"
    print("✓ Authentic passage verified successfully.\n")

    print("--- Test Phase 2: Verification Against Mutated (Tampered) Passage ---")
    ver_mutated = verifier.verify_answer(
        answer=supported_claim_sentence,
        evidence_chunks=[mutated_cipro_chunk],
        citations=[mutated_cipro_chunk["chunk_id"]]
    )
    print(f"Mutated Verification: is_grounded={ver_mutated.is_grounded}, grounded_claims={ver_mutated.grounded_claim_count}/{ver_mutated.total_claim_count}")
    assert ver_mutated.is_grounded is False, "Mutated passage MUST NOT verify the claim (must fail-closed)!"
    print("✓ Tampered passage was rejected fail-closed by verifier (causal grounding proved).\n")

    print("--- Test Phase 3: Verification Against Empty / Deleted Passage Index ---")
    ver_deleted = verifier.verify_answer(
        answer=supported_claim_sentence,
        evidence_chunks=[],
        citations=[]
    )
    print(f"Deleted Verification: is_grounded={ver_deleted.is_grounded}, grounded_claims={ver_deleted.grounded_claim_count}/{ver_deleted.total_claim_count}")
    assert ver_deleted.is_grounded is False, "Deleted passage MUST NOT verify (must fail-closed)!"
    print("✓ Deleted passage was rejected fail-closed (zero ungrounded hallucination allowed).\n")

    print("--- Test Phase 4: End-to-End Orchestrator Extractive Path with Mutated Source ---")
    # Test orchestrator directly with a query where the chunk text is altered
    # Run against candidate corpus with real query
    req = CDSEvaluateRequest(
        clinical_query=query,
        mode="doctor",
        candidate_medications=["ciprofloxacin"],
        corpus_target="candidate"
    )
    # 4A. Real candidate corpus
    res_real = orchestrator.evaluate(req)
    print(f"Real Corpus Evaluated: status={res_real.verification_status}, citations={len(res_real.citations)}")
    assert res_real.verification_status == "grounded"
    assert "tendin" in res_real.answer.lower()
    print("✓ Real corpus returned authentic grounded tendon warning.\n")

    # 4B. Isolated pipeline run where we mock retrieval returning the mutated chunk
    pipeline = orchestrator.candidate_pipeline
    orig_hybrid = pipeline.hybrid_retriever
    orig_cache = getattr(orchestrator, "_candidate_metadata_cache", {})

    class MockMutatedHybrid:
        def search(self, query, **kwargs):
            return [{
                "chunk_id": mutated_cipro_chunk["chunk_id"],
                "doc_id": mutated_cipro_chunk["doc_id"],
                "text": mutated_cipro_chunk["text"],
                "drug_name": mutated_cipro_chunk["drug_name"],
                "section": mutated_cipro_chunk["section"],
                "formulation": mutated_cipro_chunk["formulation"],
                "title": "Ciprofloxacin - BOXED WARNING",
                "score": 0.99
            }]
    
    try:
        pipeline.hybrid_retriever = MockMutatedHybrid()
        orchestrator._candidate_metadata_cache = {mutated_cipro_chunk["chunk_id"]: mutated_cipro_chunk}
        res_mutated = orchestrator.evaluate(req)
        print(f"Mock Mutated Corpus Evaluated: status={res_mutated.verification_status}, answer='{res_mutated.answer[:90]}...'")
        # Ensure that the tendon claim is NOT in the answer
        assert "tendon rupture" not in res_mutated.answer.lower(), "Mutated passage must NOT produce tendon rupture claim!"
        assert "tendinitis" not in res_mutated.answer.lower(), "Mutated passage must NOT produce tendinitis claim!"
        print("✓ Answer dynamically updated according to mutated passage with ZERO hallucination of removed claims!\n")
    finally:
        pipeline.hybrid_retriever = orig_hybrid
        orchestrator._candidate_metadata_cache = orig_cache

    # 4C. Isolated pipeline run where retrieval returns empty list (deleted chunk)
    class MockEmptyHybrid:
        def search(self, query, **kwargs):
            return []

    try:
        pipeline.hybrid_retriever = MockEmptyHybrid()
        orchestrator._candidate_metadata_cache = {}
        res_empty = orchestrator.evaluate(req)
        print(f"Mock Empty Corpus Evaluated: status={res_empty.verification_status}, abstained={res_empty.abstained}, citations={len(res_empty.citations)}")
        assert res_empty.abstained is True, "Empty retrieval must abstain fail-closed!"
        assert len(res_empty.citations) == 0, "Empty retrieval must yield 0 citations!"
        print("✓ Pipeline abstained fail-closed with 0 citations when supporting passage was deleted!\n")
    finally:
        pipeline.hybrid_retriever = orig_hybrid
        orchestrator._candidate_metadata_cache = orig_cache

    print("\n==========================================================================")
    print("  ALL PASSAGE MUTATION & DELETION TESTS PASSED (CAUSAL GROUNDING PROVED)   ")
    print("==========================================================================")

if __name__ == "__main__":
    run_passage_mutation_test()
