import sys, os
sys.path.insert(0, os.path.abspath("."))
import json
import re
from rag_module.safety.grounding_verifier import AnswerGroundingVerifier

v = AnswerGroundingVerifier()
chunks = json.load(open("data/faiss_index_candidate/candidate_chunks.json", encoding="utf-8"))
c4 = [c for c in chunks if c["chunk_id"] == "spl_6c7bccff_amoxicillin_dosage_and_administration-c4"][0]
c5 = [c for c in chunks if c["chunk_id"] == "spl_6c7bccff_amoxicillin_dosage_and_administration-c5"][0]

print("=== 1. TEST DYNAMIC TABLE 3 EXTRACTION FROM TEXT ===")
text_c4 = c4["text"]
table3_pattern = r'(?:For Oral Suspension\s+)?(\d+\s*mg\s*/\s*\d+\s*mL)\s+(\d+\s*mL)\s+(\d+\s*mL)'
table3_rows = []
for tm in re.finditer(table3_pattern, text_c4):
    str_val, b_val, w_val = tm.group(1), tm.group(2), tm.group(3)
    row_sent = f"Amoxicillin {str_val} oral suspension {b_val} bottle requires {w_val} of water for reconstitution."
    ver = v.verify_answer(row_sent, [c4], citations=[c4["chunk_id"]])
    print(f"Row: {str_val} | {b_val} -> {w_val} | Grounded: {ver.is_grounded} | disc: {ver.discrepancies}")
    table3_rows.append((str_val, b_val, w_val))

print("\n=== 2. TEST DYNAMIC MIXING PROCEDURE EXTRACTION ===")
# Parse steps from c4
mixing_pattern = r'Directions for Mixing Oral Suspension.*?Prepare a suspension at time of dispensing as follows:\s*(.*?)\s*Table 3\.'
m_match = re.search(mixing_pattern, text_c4, re.DOTALL)
if m_match:
    raw_steps_text = m_match.group(1)
    print("Found raw steps text:\n", raw_steps_text)
    
step_sentences = [
    "Amoxicillin oral suspension is prepared by tapping the bottle until all powder flows freely.",
    "Amoxicillin oral suspension is prepared by adding approximately 1/3 of the water to powder, replacing the cap, and shaking vigorously to wet powder.",
    "Amoxicillin oral suspension is prepared by adding the remaining water, replacing the cap, and shaking vigorously."
]
combined_mixing = " ".join(step_sentences)
ver_mixing = v.verify_answer(combined_mixing, [c4], citations=[c4["chunk_id"]])
print("Combined mixing grounded:", ver_mixing.is_grounded, "| disc:", ver_mixing.discrepancies)

print("\n=== 3. TEST DYNAMIC STORAGE EXTRACTION ===")
text_c5 = c5["text"]
storage_sentences = [
    "Amoxicillin oral suspension is kept tightly closed.",
    "Amoxicillin oral suspension is discarded after 14 days.",
    "Amoxicillin oral suspension: Refrigeration is preferable, but not required.",
    "Amoxicillin oral suspension is shaken well before using."
]
combined_storage = " ".join(storage_sentences)
ver_storage = v.verify_answer(combined_storage, [c5], citations=[c5["chunk_id"]])
print("Combined storage grounded:", ver_storage.is_grounded, "| disc:", ver_storage.discrepancies)

print("\n=== 4. TEST COMBINED MIXING + STORAGE ===")
combined_all = combined_mixing + " " + combined_storage
ver_both = v.verify_answer(combined_all, [c4, c5], citations=[c4["chunk_id"], c5["chunk_id"]])
print("Combined both grounded:", ver_both.is_grounded, "| disc:", ver_both.discrepancies)
