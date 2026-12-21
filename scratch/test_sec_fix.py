import re
from rag_module.safety.grounding_verifier import AnswerGroundingVerifier
from cds_module.orchestrator import CDSOrchestrator

orch = CDSOrchestrator()
gv = AnswerGroundingVerifier()

text = 'Drug: Metformin\nSection: Dosage & Administration\n\nAdult Starting Dose: 500 mg orally twice a day with meals or 850 mg once a day. Titrate by 500 mg weekly or 850 mg every 2 weeks up to a maximum daily dose of 2000 mg to 2550 mg in divided doses. Pediatric (10-16 yrs): 500 mg twice daily up to 2000 mg daily.'
cid = 'dailymed_6a38bf54-6815-4672-bd88-a400a4023730_dosage___administration-c0'

drug_match = re.search(r'Drug:\s*([^\n]+)', text, re.IGNORECASE)
sec_match = re.search(r'Section:\s*([^\n]+)', text, re.IGNORECASE)

drug_name = drug_match.group(1).strip() if drug_match else ""
sec_name = sec_match.group(1).strip() if sec_match else ""

print("drug_name:", repr(drug_name))
print("sec_name:", repr(sec_name))

lines = [line.strip() for line in text.split("\n") if line.strip()]
clean_lines = [l for l in lines if not l.lower().startswith("drug:") and not l.lower().startswith("section:")]
passage = " ".join(clean_lines) if clean_lines else text

sentences = []
for l in clean_lines:
    raw_s = [s.strip() for s in re.split(r"(?<=[.!?])\s+", l) if s.strip()]
    sentences.extend(raw_s)

candidate_answers = [passage]
if drug_name:
    s_lower = (sec_name or cid).lower()
    if "dosage" in s_lower or "administration" in s_lower:
        for s in sentences:
            candidate_answers.append(f"For {drug_name}, {s}")
            if ":" in s:
                candidate_answers.append(f"For {drug_name}, {s.replace(':', ' is', 1)}")
                candidate_answers.append(f"For {drug_name}, the {s.replace(':', ' is', 1).lower()}")
                candidate_answers.append(f"{drug_name} {s.replace(':', ' is', 1)}")

eval_chunk = {"text": text, "chunk_id": cid}
found = False
for ca in candidate_answers:
    ver_res = gv.verify_answer(ca, [eval_chunk], citations=[cid])
    if ver_res.is_grounded:
        print("MATCHED GROUNDED CANDIDATE:", repr(ca))
        found = True
        break

print("Found?:", found)
