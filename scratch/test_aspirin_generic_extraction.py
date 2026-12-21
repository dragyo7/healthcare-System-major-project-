import re
from rag_module.safety.grounding_verifier import AnswerGroundingVerifier

chunk_text = (
    "Aspirin (OTC Oral Tablet) - Warnings & Precautions: Warnings Reye’s syndrome:Children and teenagers "
    "who have or are recovering from chicken pox or flu-like symptoms should not use this product. "
    "When using this product, if changes in behavior with nausea and vomiting occur, consult a doctor "
    "because these symptoms could be an early sign of Reye's syndrome, a rare but serious illness. "
    "Allergy alert: Aspirin may cause a severe allergic reaction... Stomach bleeding warning: "
    "This product contains an NSAID, which may cause severe stomach bleeding..."
)

eval_chunk = {
    "chunk_id": "spl_119de26f_aspirin_warnings_and_precautions-c0",
    "text": chunk_text,
    "section": "Warnings & Precautions",
    "drug_name": "Aspirin",
    "title": "Aspirin (OTC Oral Tablet) - Warnings & Precautions"
}

# Generic extraction logic without hardcoded strings
norm_text = re.sub(r':([A-Z])', r': \1', chunk_text)
lines = [line.strip() for line in norm_text.split("\n") if line.strip()]
clean_lines = [l for l in lines if not l.lower().startswith("drug:") and not l.lower().startswith("section:")]

sentences = []
for l in clean_lines:
    raw_s = [s.strip() for s in re.split(r"(?<=[.!?])\s+", l) if s.strip()]
    for s in raw_s:
        if s and s[-1] in ".!?":
            cleaned = re.sub(r'^\d+(\.\d+)*\s*([A-Z\s&]{3,}\s+)?', '', s).strip()
            if len(cleaned.split()) >= 4:
                sentences.append(cleaned)

candidate_answers = []
base_drug = "Aspirin"
for s in sentences:
    clean_s = s.strip()
    if clean_s:
        candidate_answers.append(f"{base_drug} warning: {clean_s}")
        candidate_answers.append(clean_s)
        # Strip sub-heading e.g. 'Warnings Reye's syndrome: '
        clean_clause = re.sub(r'^(?:[A-Za-z\s’\'-]+:\s*)+', '', clean_s).strip()
        if clean_clause and clean_clause != clean_s and len(clean_clause.split()) >= 4:
            candidate_answers.append(f"{base_drug} warning: {clean_clause}")
            candidate_answers.append(clean_clause)

verifier = AnswerGroundingVerifier()
print(f"Generated {len(candidate_answers)} generic label candidates:")
for i, ans in enumerate(candidate_answers):
    vres = verifier.verify_answer(ans, [eval_chunk])
    print(f"\n[{i}] Answer: {ans}")
    print(f"    is_grounded: {vres.is_grounded}, grounded: {vres.grounded_claim_count}/{vres.total_claim_count}")
    if not vres.is_grounded:
        print(f"    Discrepancies: {vres.discrepancies}")
