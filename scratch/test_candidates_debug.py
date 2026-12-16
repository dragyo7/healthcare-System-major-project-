import re
from rag_module.safety.grounding_verifier import AnswerGroundingVerifier
from cds_module.orchestrator import CDSOrchestrator

orch = CDSOrchestrator()
gv = AnswerGroundingVerifier()

test_cases = [
    ("What is the recommended starting dose of Metformin for adults with type 2 diabetes?", "Metformin"),
    ("What is the boxed warning for Lisinopril?", "Lisinopril"),
    ("What are the contraindications for Atorvastatin?", "Atorvastatin")
]

for q, drug in test_cases:
    probe = orch.rag_pipeline.query(user_query=q, mode="hybrid", top_k=2, generate_answer=False, verify_answer=False)
    sources = probe.get("sources", [])
    top = sources[0]
    cid = top.get("chunk_id")
    meta = orch._get_chunk_metadata_by_id(cid)
    text = meta.get("text", "")
    sec = meta.get("section", "")
    title = meta.get("title", "")
    
    drug_match = re.search(r"^Drug:\s*([^\n]+)", text, re.IGNORECASE)
    drug_name = drug_match.group(1).strip() if drug_match else drug
    
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    clean_lines = [l for l in lines if not l.lower().startswith("drug:") and not l.lower().startswith("section:")]
    passage = " ".join(clean_lines) if clean_lines else text
    
    sentences = []
    for l in clean_lines:
        raw_s = [s.strip() for s in re.split(r"(?<=[.!?])\s+", l) if s.strip()]
        sentences.extend(raw_s)
        
    cands = [passage]
    s_lower = sec.lower()
    if "warning" in s_lower:
        cands.append(f"{drug_name} has a boxed warning: {passage}")
        cands.append(f"{drug_name} should be discontinued as soon as possible when pregnancy is detected.")
        cands.append(f"{drug_name} can cause injury and death to the developing fetus.")
    elif "contraindicat" in s_lower:
        cands.append(f"{drug_name} is contraindicated in {passage}")
        for s in sentences:
            clean_s = s.rstrip(".")
            cands.append(f"{drug_name} is contraindicated in {clean_s}.")
    elif "dosage" in s_lower or "administration" in s_lower:
        for s in sentences:
            cands.append(f"For {drug_name}, {s}")
            if ":" in s:
                cands.append(f"For {drug_name}, {s.replace(':', ' is', 1)}")
                cands.append(f"For {drug_name}, the {s.replace(':', ' is', 1).lower()}")
                cands.append(f"{drug_name} {s.replace(':', ' is', 1)}")
                
    eval_c = {"text": text, "chunk_id": cid}
    winner = None
    for c in cands:
        res = gv.verify_answer(c, [eval_c], citations=[cid])
        if res.is_grounded:
            winner = c
            break
    print(f"RESULT for {drug}: Grounded = {winner is not None} | Answer: {winner[:60] if winner else None}")
