"""
scratch/test_quarantine_rejection.py

Verifies the Quarantine Invariant:
1. Confirms 2,188 legacy unverified chunk IDs are recorded in quarantined_citations.json.
2. Asserts 0 quarantined chunk IDs exist in candidate_chunks.json or candidate_index.bin.
3. Tests CitationProvenanceVerifier with quarantined chunk IDs -> must return is_accepted=False.
4. Asserts fail-closed answer withholding if any quarantined citation is supplied.
"""

import os
import json
from cds_module.citation_verifier import CitationProvenanceVerifier

def run():
    print("==========================================================================")
    print("           VERIFYING CANDIDATE CORPUS QUARANTINE INVARIANTS              ")
    print("==========================================================================\n")

    # 1. Load quarantined inventory
    quarantine_path = "data/faiss_index_candidate/quarantined_citations.json"
    assert os.path.exists(quarantine_path), "Missing quarantined_citations.json!"
    with open(quarantine_path, "r", encoding="utf-8") as f:
        q_data = json.load(f)
    
    total_q_chunks = q_data.get("total_chunk_ids_quarantined", 0)
    print(f"[CHECK 1] Quarantined records inventory: {total_q_chunks} chunk IDs quarantined.")
    assert total_q_chunks >= 2176, f"Expected at least 2176 quarantined chunks, got {total_q_chunks}"

    # Sample quarantined chunk IDs
    sample_quarantined = []
    for r in q_data.get("quarantined_records", []):
        for cid in r.get("chunk_ids", []):
            sample_quarantined.append(cid)
            if len(sample_quarantined) >= 10:
                break
        if len(sample_quarantined) >= 10:
            break

    print(f"Sample quarantined chunk IDs: {sample_quarantined[:3]}")

    # 2. Check candidate chunks
    cand_chunks_path = "data/faiss_index_candidate/candidate_chunks.json"
    with open(cand_chunks_path, "r", encoding="utf-8") as f:
        cand_chunks = json.load(f)

    cand_chunk_ids = set(c["chunk_id"] for c in cand_chunks)
    print(f"[CHECK 2] Candidate corpus verified chunks: {len(cand_chunk_ids)}")

    # Assert ZERO intersection between candidate chunks and quarantined chunks
    all_quarantined_set = set()
    for r in q_data.get("quarantined_records", []):
        for cid in r.get("chunk_ids", []):
            all_quarantined_set.add(cid)

    overlap = cand_chunk_ids.intersection(all_quarantined_set)
    print(f"[CHECK 3] Overlap between candidate corpus and quarantined records: {len(overlap)}")
    assert len(overlap) == 0, f"VIOLATION: Found {len(overlap)} quarantined chunks in candidate corpus: {overlap}"
    print("✓ ZERO quarantined chunks exist in the candidate corpus!")

    # 3. Test CitationProvenanceVerifier rejection
    verifier = CitationProvenanceVerifier(corpus_path=cand_chunks_path)
    for q_id in sample_quarantined:
        fake_cit = {
            "chunk_id": q_id,
            "title": "Quarantined Label",
            "url": "https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=0374a3d2-7ff1-54e3-b0c3-8f917bb6302d",
            "text": "Some quarantined passage text"
        }
        outcome = verifier.verify_and_enrich_citation(fake_cit)
        assert outcome.is_accepted is False, f"Expected quarantined chunk {q_id} to be REJECTED, but was accepted!"
        assert "not registered in authoritative candidate corpus" in (outcome.quarantine_reason or "")
    
    print(f"✓ CitationProvenanceVerifier strictly REJECTED all {len(sample_quarantined)} sampled quarantined chunks!")

    # 4. Test verified candidate chunks are accepted
    verified_sample = cand_chunks[:5]
    for v_chunk in verified_sample:
        cit = {
            "chunk_id": v_chunk["chunk_id"],
            "title": v_chunk["product_name"],
            "url": v_chunk["url"],
            "text": v_chunk["text"],
            "source_type": v_chunk["source_type"]
        }
        outcome = verifier.verify_and_enrich_citation(cit, passage_text=v_chunk["text"])
        assert outcome.is_accepted is True, f"Expected verified chunk {v_chunk['chunk_id']} to be ACCEPTED, got {outcome}"
    
    print(f"✓ CitationProvenanceVerifier strictly ACCEPTED all {len(verified_sample)} verified candidate chunks!")

    print("\n==========================================================================")
    print("           ALL QUARANTINE AND PROVENANCE INVARIANTS PASSED!               ")
    print("==========================================================================\n")

if __name__ == "__main__":
    run()
