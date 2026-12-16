import sys, os
sys.path.insert(0, os.path.abspath("."))
import json
from rag_module.safety.grounding_verifier import AnswerGroundingVerifier

v = AnswerGroundingVerifier()
chunks = json.load(open("data/faiss_index_candidate/candidate_chunks.json", encoding="utf-8"))
c4 = [c for c in chunks if c["chunk_id"] == "spl_6c7bccff_amoxicillin_dosage_and_administration-c4"][0]
c5 = [c for c in chunks if c["chunk_id"] == "spl_6c7bccff_amoxicillin_dosage_and_administration-c5"][0]

print("=== TESTING RECONSTITUTION PROCEDURE PROPOSITIONS ===")

# Test individual step sentences and combinations:
test_propositions = [
    # Reconstitution steps with Amoxicillin anchoring
    "Amoxicillin oral suspension is prepared by tapping the bottle until all powder flows freely.",
    "Amoxicillin oral suspension is prepared by adding approximately 1/3 of the water to powder, replacing the cap, and shaking vigorously.",
    "Amoxicillin oral suspension requires adding the remaining water and shaking vigorously.",
    "The total amount of water required for Amoxicillin reconstitution depends on bottle size and strength.",
    # Reconstitution table rows
    "For 125 mg/5 mL Amoxicillin oral suspension, an 80 mL bottle requires 66 mL of water.",
    "For 125 mg/5 mL Amoxicillin oral suspension, a 100 mL bottle requires 83 mL of water.",
    "For 125 mg/5 mL Amoxicillin oral suspension, a 150 mL bottle requires 125 mL of water.",
    "For 250 mg/5 mL Amoxicillin oral suspension, an 80 mL bottle requires 59 mL of water.",
    "For 250 mg/5 mL Amoxicillin oral suspension, a 100 mL bottle requires 73 mL of water.",
    "For 250 mg/5 mL Amoxicillin oral suspension, a 150 mL bottle requires 110 mL of water.",
    # Storage propositions
    "Amoxicillin oral suspension should be kept with the bottle tightly closed.",
    "Amoxicillin oral suspension: Refrigeration is preferable, but not required.",
    "Any unused portion of reconstituted Amoxicillin suspension must be discarded after 14 days.",
    "Amoxicillin oral suspension must be discarded after 14 days.",
    "Amoxicillin oral suspension should be shaken well before using."
]

for p in test_propositions:
    ver_c4 = v.verify_answer(p, [c4], citations=["spl_6c7bccff_amoxicillin_dosage_and_administration-c4"])
    ver_c5 = v.verify_answer(p, [c5], citations=["spl_6c7bccff_amoxicillin_dosage_and_administration-c5"])
    is_g = ver_c4.is_grounded or ver_c5.is_grounded
    which_chunk = "C4" if ver_c4.is_grounded else ("C5" if ver_c5.is_grounded else "NONE")
    disc = ver_c4.discrepancies if not is_g else []
    print(f"[{which_chunk}] is_grounded: {is_g} | {p[:75]}... | disc: {disc}")
