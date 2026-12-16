import sys, os
sys.path.insert(0, os.path.abspath("."))
import json
from rag_module.safety.grounding_verifier import AnswerGroundingVerifier

v = AnswerGroundingVerifier()
chunks = json.load(open("data/faiss_index_candidate/candidate_chunks.json", encoding="utf-8"))
c4 = [c for c in chunks if c["chunk_id"] == "spl_6c7bccff_amoxicillin_dosage_and_administration-c4"][0]
c5 = [c for c in chunks if c["chunk_id"] == "spl_6c7bccff_amoxicillin_dosage_and_administration-c5"][0]

test_propositions = [
    # Table 3 volume sentences:
    "Amoxicillin 125 mg/5 mL oral suspension requires 66 mL of water for reconstitution of an 80 mL bottle.",
    "Amoxicillin 125 mg/5 mL oral suspension requires 83 mL of water for reconstitution of a 100 mL bottle.",
    "Amoxicillin 125 mg/5 mL oral suspension requires 125 mL of water for reconstitution of a 150 mL bottle.",
    "Amoxicillin 250 mg/5 mL oral suspension requires 59 mL of water for reconstitution of an 80 mL bottle.",
    "Amoxicillin 250 mg/5 mL oral suspension requires 73 mL of water for reconstitution of a 100 mL bottle.",
    "Amoxicillin 250 mg/5 mL oral suspension requires 110 mL of water for reconstitution of a 150 mL bottle.",
    # What if "is reconstituted with X mL of water"?
    "Amoxicillin 125 mg/5 mL oral suspension 80 mL bottle is reconstituted with 66 mL of water.",
    "Amoxicillin 125 mg/5 mL oral suspension 100 mL bottle is reconstituted with 83 mL of water.",
    "Amoxicillin 125 mg/5 mL oral suspension 150 mL bottle is reconstituted with 125 mL of water.",
    "Amoxicillin 250 mg/5 mL oral suspension 80 mL bottle is reconstituted with 59 mL of water.",
    "Amoxicillin 250 mg/5 mL oral suspension 100 mL bottle is reconstituted with 73 mL of water.",
    "Amoxicillin 250 mg/5 mL oral suspension 150 mL bottle is reconstituted with 110 mL of water.",
    # Storage with "is":
    "Amoxicillin oral suspension is discarded after 14 days.",
    "Amoxicillin oral suspension is kept tightly closed.",
    "Amoxicillin oral suspension is shaken well before using.",
    "Amoxicillin (Dosage & Administration): Any unused portion of the reconstituted suspension must be discarded after 14 days.",
    "Amoxicillin (Dosage & Administration): Keep bottle tightly closed.",
    "Amoxicillin (Dosage & Administration): SHAKE ORAL SUSPENSION WELL BEFORE USING."
]

for p in test_propositions:
    ver_c4 = v.verify_answer(p, [c4], citations=["spl_6c7bccff_amoxicillin_dosage_and_administration-c4"])
    ver_c5 = v.verify_answer(p, [c5], citations=["spl_6c7bccff_amoxicillin_dosage_and_administration-c5"])
    is_g = ver_c4.is_grounded or ver_c5.is_grounded
    which_chunk = "C4" if ver_c4.is_grounded else ("C5" if ver_c5.is_grounded else "NONE")
    disc = ver_c4.discrepancies if not is_g else []
    print(f"[{which_chunk}] is_grounded: {is_g} | {p[:75]}... | disc: {disc}")
