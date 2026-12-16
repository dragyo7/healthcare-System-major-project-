import sys, os
sys.path.insert(0, os.path.abspath("."))
import json
from rag_module.safety.grounding_verifier import AnswerGroundingVerifier

v = AnswerGroundingVerifier()
chunks = json.load(open("data/faiss_index_candidate/candidate_chunks.json", encoding="utf-8"))
c4 = [c for c in chunks if c["chunk_id"] == "spl_6c7bccff_amoxicillin_dosage_and_administration-c4"][0]
c5 = [c for c in chunks if c["chunk_id"] == "spl_6c7bccff_amoxicillin_dosage_and_administration-c5"][0]

print("=== CHECKING CHUNK c4 & c5 METADATA & TEXT ===")
print("c4 id:", c4["chunk_id"], "title:", c4.get("title"))
print("c5 id:", c5["chunk_id"], "title:", c5.get("title"))

# Let's test procedural transformation variants:
test_steps = [
    # Step 1:
    ("c4", "Amoxicillin oral suspension is prepared by tapping the bottle until all powder flows freely."),
    ("c4", "Amoxicillin for oral suspension is prepared by tapping the bottle until all powder flows freely."),
    # Step 2:
    ("c4", "Amoxicillin oral suspension requires measuring the total amount of water."),
    ("c4", "The total amount of water for Amoxicillin oral suspension is measured prior to mixing."),
    # Step 3:
    ("c4", "Amoxicillin oral suspension is prepared by adding approximately 1/3 of the water to powder."),
    ("c4", "Approximately 1/3 of the water is added to Amoxicillin powder."),
    # Step 4:
    ("c4", "The cap is replaced and Amoxicillin oral suspension is shaken vigorously to wet powder."),
    ("c4", "Amoxicillin oral suspension is shaken vigorously to wet powder after replacing the cap."),
    ("c4", "Amoxicillin oral suspension is shaken vigorously after replacing cap to wet powder."),
    # Step 5:
    ("c4", "The remaining water is added to Amoxicillin oral suspension."),
    ("c4", "Amoxicillin oral suspension is prepared by adding the remaining water."),
    # Step 6:
    ("c4", "The cap is replaced and Amoxicillin oral suspension is shaken vigorously."),
    ("c4", "Amoxicillin oral suspension is shaken vigorously after replacing cap."),
    
    # Combined procedure:
    ("c4", "Amoxicillin oral suspension is prepared by tapping the bottle until all powder flows freely. Amoxicillin oral suspension is prepared by adding approximately 1/3 of the water to powder, replacing the cap, and shaking vigorously to wet powder. Amoxicillin oral suspension is prepared by adding the remaining water, replacing the cap, and shaking vigorously."),
    
    # Specific Table 3 matches:
    ("c4", "Amoxicillin 125 mg/5 mL oral suspension 80 mL bottle requires 66 mL of water for reconstitution."),
    ("c4", "Amoxicillin 125 mg/5 mL oral suspension 100 mL bottle requires 83 mL of water for reconstitution."),
    ("c4", "Amoxicillin 125 mg/5 mL oral suspension 150 mL bottle requires 125 mL of water for reconstitution."),
    ("c4", "Amoxicillin 250 mg/5 mL oral suspension 80 mL bottle requires 59 mL of water for reconstitution."),
    ("c4", "Amoxicillin 250 mg/5 mL oral suspension 100 mL bottle requires 73 mL of water for reconstitution."),
    ("c4", "Amoxicillin 250 mg/5 mL oral suspension 150 mL bottle requires 110 mL of water for reconstitution."),

    # Storage conditions (C5):
    ("c5", "Amoxicillin oral suspension is kept with the bottle tightly closed."),
    ("c5", "Amoxicillin oral suspension is kept tightly closed."),
    ("c5", "Amoxicillin oral suspension is discarded after 14 days."),
    ("c5", "Any unused portion of reconstituted Amoxicillin suspension must be discarded after 14 days."),
    ("c5", "Amoxicillin oral suspension: Refrigeration is preferable, but not required."),
    ("c5", "Refrigeration of Amoxicillin oral suspension is preferable, but not required."),
    ("c5", "Amoxicillin oral suspension is shaken well before using."),
    
    # Combined storage:
    ("c5", "Amoxicillin oral suspension is kept tightly closed. Amoxicillin oral suspension is discarded after 14 days. Refrigeration of Amoxicillin oral suspension is preferable, but not required. Amoxicillin oral suspension is shaken well before using."),
    
    # Combined mixing + storage (C4 + C5):
    ("both", "Amoxicillin oral suspension is prepared by tapping the bottle until all powder flows freely. Amoxicillin oral suspension is kept tightly closed. Amoxicillin oral suspension is discarded after 14 days.")
]

for target, sent in test_steps:
    if target == "c4":
        chunks_eval = [c4]
        cids = ["spl_6c7bccff_amoxicillin_dosage_and_administration-c4"]
    elif target == "c5":
        chunks_eval = [c5]
        cids = ["spl_6c7bccff_amoxicillin_dosage_and_administration-c5"]
    else:
        chunks_eval = [c4, c5]
        cids = ["spl_6c7bccff_amoxicillin_dosage_and_administration-c4", "spl_6c7bccff_amoxicillin_dosage_and_administration-c5"]
        
    res = v.verify_answer(sent, chunks_eval, citations=cids)
    print(f"[{target.upper()}] grounded={res.is_grounded} | disc={res.discrepancies} | sent: {sent[:80]}...")
