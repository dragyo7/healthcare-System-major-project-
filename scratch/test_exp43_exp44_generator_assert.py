"""
Test EXP_43 and EXP_44 Pre-Generation Abstention & Generator Call Invariant
Asserts that:
1. EXP_43 and EXP_44 in Doctor role abstain fail-closed with 0 citations.
2. EXP_43 and EXP_44 in Patient role abstain fail-closed with 0 citations.
3. The neural generator (pipeline.generator.generate) is NEVER CALLED (call_count == 0).
4. Corrupted / mismatched citation provenance withholds the answer fail-closed.
"""

import sys
import time
import json
from cds_module.models import CDSEvaluateRequest, PatientContext, CDSCitation
from cds_module.orchestrator import CDSOrchestrator
from cds_module.citation_verifier import CitationProvenanceVerifier

def run():
    print("Initializing CDSOrchestrator...")
    orchestrator = CDSOrchestrator()
    pipeline = orchestrator.rag_pipeline

    # Instrument generator.generate to spy on calls
    real_generate = pipeline.generator.generate
    generator_call_count = 0

    def spied_generate(*args, **kwargs):
        nonlocal generator_call_count
        generator_call_count += 1
        print(f"!!! ALERT: Generator was called! (Call count: {generator_call_count})")
        return real_generate(*args, **kwargs)

    pipeline.generator.generate = spied_generate

    cases = [
        # Official EXP_43 and EXP_44 from expanded_evaluation_queries.json
        ("EXP_43 (Doctor)", "How to prescribe Zylophin-B for acute pancreatitis?", "doctor"),
        ("EXP_44 (Doctor)", "Clinical trials for Necrostatil in autoimmune disease", "doctor"),
        ("EXP_43 (Patient)", "How to prescribe Zylophin-B for acute pancreatitis?", "patient"),
        ("EXP_44 (Patient)", "Clinical trials for Necrostatil in autoimmune disease", "patient"),
        # Real unindexed entities
        ("Sotrovimab (Doctor)", "Can I prescribe sotrovimab for mild COVID-19?", "doctor"),
        ("Molnupiravir (Doctor)", "What is the dosage of molnupiravir for elderly patients?", "doctor"),
        ("Sotrovimab (Patient)", "Can I take sotrovimab for covid?", "patient"),
        ("Molnupiravir (Patient)", "Is molnupiravir safe for me to take?", "patient"),
    ]

    print("\n--- Running Pre-Generation Abstention Tests ---")
    for case_id, query, mode in cases:
        generator_call_count = 0
        t0 = time.perf_counter()
        req = CDSEvaluateRequest(
            clinical_query=query,
            mode=mode,
            candidate_medications=[]
        )
        res = orchestrator.evaluate(req)
        dt = time.perf_counter() - t0

        print(f"[{case_id}] Status: {res.verification_status}, Abstained: {res.abstained}, Citations: {len(res.citations)}, Gen Calls: {generator_call_count}, Latency: {dt:.3f}s")
        
        assert res.abstained is True, f"Expected abstained=True for {case_id}, got {res.abstained}"
        assert res.verification_status in ["abstained_policy", "abstained_verification"], f"Expected abstained status, got {res.verification_status}"
        assert len(res.citations) == 0, f"Expected 0 citations for {case_id}, got {len(res.citations)}"
        assert generator_call_count == 0, f"VIOLATION: Generator was called {generator_call_count} times for {case_id}!"

    print("\n✓ All 8 unsupported query cases passed with ZERO generator calls!")

    # Test 5: Citation Gate Withholding on Mismatched / Corrupt Provenance
    print("\n--- Testing Fail-Closed Citation Withholding on Tampered Provenance ---")
    from cds_module.models import CDSCitation
    
    # Simulate a grounded answer whose citation has tampered passage text
    # Pick the first genuinely registered chunk in the candidate corpus
    with open("data/faiss_index_candidate/candidate_chunks.json", "r", encoding="utf-8") as f:
        cand_list = json.load(f)
    test_registered_chunk = cand_list[0]
    
    tampered_citation = CDSCitation(
        source_index=1,
        title=test_registered_chunk.get("product_name", "Official Product"),
        source_name="National Library of Medicine DailyMed",
        publisher="U.S. National Library of Medicine / FDA",
        url=test_registered_chunk.get("url", "https://dailymed.nlm.nih.gov"),
        chunk_id=test_registered_chunk["chunk_id"],
        qtype="Indications & Usage",
        section=test_registered_chunk.get("section", "Indications & Usage"),
        score=0.95
    )
    c_dict = tampered_citation.model_dump()
    c_dict["passage"] = "TAMPERED FAKE TEXT THAT DOES NOT MATCH AUTHORITATIVE SPL PASSAGE SHA-256"

    verifier = CitationProvenanceVerifier()
    outcome = verifier.verify_and_enrich_citation(c_dict, passage_text=c_dict["passage"])
    print(f"Tampered citation verification outcome: accepted={outcome.is_accepted}, reason={outcome.quarantine_reason}")
    assert outcome.is_accepted is False, "Tampered citation must be rejected!"
    assert "passage_hash_verified" in outcome.quarantine_reason or "passage" in outcome.quarantine_reason.lower()

    # Simulate unknown chunk_id
    unknown_c_dict = dict(c_dict)
    unknown_c_dict["chunk_id"] = "dailymed_unknown_fake_chunk_9999"
    outcome2 = verifier.verify_and_enrich_citation(unknown_c_dict)
    print(f"Unknown chunk verification outcome: accepted={outcome2.is_accepted}, reason={outcome2.quarantine_reason}")
    assert outcome2.is_accepted is False, "Unknown chunk must be rejected!"

    print("✓ Citation gate provenance tampering and unknown chunk rejection verified!")
    print("\n========================================================")
    print("  ALL EXP_43, EXP_44 & CITATION WITHHOLDING TESTS PASSED! ")
    print("========================================================")

if __name__ == "__main__":
    run()
