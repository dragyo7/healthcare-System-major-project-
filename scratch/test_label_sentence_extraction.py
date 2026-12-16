import re
from rag_module.safety.grounding_verifier import AnswerGroundingVerifier

text = (
    "Aspirin (OTC Oral Tablet) - Warnings & Precautions: Warnings Reye’s syndrome:Children and teenagers "
    "who have or are recovering from chicken pox or flu-like symptoms should not use this product. "
    "When using this product, if changes in behavior with nausea and vomiting occur, consult a doctor "
    "because these symptoms could be an early sign of Reye's syndrome, a rare but serious illness. "
    "Allergy alert: Aspirin may cause a severe allergic reaction... Stomach bleeding warning: "
    "This product contains an NSAID, which may cause severe stomach bleeding..."
)

eval_chunk = {
    "chunk_id": "spl_119de26f_aspirin_warnings_and_precautions-c0",
    "text": text,
    "section": "Warnings & Precautions",
    "drug_name": "Aspirin"
}

# Generic extraction logic:
# 1. Normalize colons followed by capitalized letters e.g. 'syndrome:Children' -> 'syndrome: Children'
norm_text = re.sub(r':([A-Z])', r': \1', text)
# 2. Split on sentence boundaries
raw_sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", norm_text) if s.strip()]

extracted_candidates = []
for s in raw_sentences:
    # Strip label prefixes like 'Warnings Reye’s syndrome: ', '5.1 ', 'Allergy alert: '
    cleaned = re.sub(r'^(?:[A-Za-z\s’\'-]+:\s*)+', '', s).strip()
    # Strip numeric section headers e.g. '5.1 Disabling...'
    cleaned = re.sub(r'^\d+(\.\d+)*\s*', '', cleaned).strip()
    if len(cleaned.split()) >= 4:
        extracted_candidates.append(cleaned)

print("Extracted candidates directly from label:")
for i, c in enumerate(extracted_candidates):
    print(f"[{i}] {c}")

verifier = AnswerGroundingVerifier()
print("\nVerifier evaluation on directly extracted label sentences:")
for c in extracted_candidates:
    vres = verifier.verify_answer(c, [eval_chunk])
    print(f"\nText: {c[:80]}...")
    print(f"is_grounded: {vres.is_grounded}, grounded: {vres.grounded_claim_count}/{vres.total_claim_count}")
    if not vres.is_grounded:
        print("Discrepancies:", vres.discrepancies)
