from cds_module.orchestrator import CDSOrchestrator
from cds_module.models import CDSEvaluateRequest

orch = CDSOrchestrator()
req = CDSEvaluateRequest(clinical_query='What is the recommended starting dose of Metformin for adults with type 2 diabetes?', mode='doctor')
probe = orch.rag_pipeline.query(user_query=req.clinical_query, mode=req.retrieval_mode, top_k=req.top_k, generate_answer=False, verify_answer=False)
sources = probe.get('sources', [])
top_src = sources[0]
cid = top_src.get('chunk_id')
full_chunk = orch._get_chunk_metadata_by_id(cid)
print("CID:", cid)
print("full_chunk is None?:", full_chunk is None)
if full_chunk:
    print("full_chunk text:\n", repr(full_chunk.get("text")))

# Let's inspect what _try_extractive_monograph_path does line-by-line
import re
text = str((full_chunk.get("text") if full_chunk else "") or top_src.get("text", "")).strip()
title = str(top_src.get("title", ""))

drug_match = re.search(r'^Drug:\s*([^\n]+)', text, re.IGNORECASE)
drug_name = drug_match.group(1).strip() if drug_match else ""
if not drug_name and title:
    drug_name = title.split(" - ")[0].strip()

sec_match = re.search(r'^Section:\s*([^\n]+)', text, re.IGNORECASE)
sec_name = sec_match.group(1).strip() if sec_match else str(top_src.get("section", ""))

print("Extracted drug_name:", repr(drug_name))
print("Extracted sec_name:", repr(sec_name))

lines = [line.strip() for line in text.split("\n") if line.strip()]
clean_lines = [l for l in lines if not l.lower().startswith("drug:") and not l.lower().startswith("section:")]
passage = " ".join(clean_lines) if clean_lines else text

sentences = []
for l in clean_lines:
    raw_s = [s.strip() for s in re.split(r"(?<=[.!?])\s+", l) if s.strip()]
    sentences.extend(raw_s)

print("Sentences count:", len(sentences))
for s in sentences:
    print(" S:", repr(s))

candidate_answers = [passage]
if drug_name:
    s_lower = sec_name.lower()
    if "dosage" in s_lower or "administration" in s_lower:
        for s in sentences:
            candidate_answers.append(f"For {drug_name}, {s}")
            if ":" in s:
                candidate_answers.append(f"For {drug_name}, {s.replace(':', ' is', 1)}")
                candidate_answers.append(f"For {drug_name}, the {s.replace(':', ' is', 1).lower()}")
                candidate_answers.append(f"{drug_name} {s.replace(':', ' is', 1)}")

eval_chunk = full_chunk if full_chunk else {"text": text, "chunk_id": cid}
for ca in candidate_answers:
    try:
        ver_res = orch.rag_pipeline.grounding_verifier.verify_answer(ca, [eval_chunk], citations=[cid])
        print("Candidate:", repr(ca[:60]), "-> is_grounded:", ver_res.is_grounded, "failed:", ver_res.failed_claims, "discrepancies:", ver_res.discrepancies)
    except Exception as e:
        print("Error:", e)
