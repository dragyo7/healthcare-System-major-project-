import sys, os
sys.path.insert(0, os.path.abspath("."))
import json, re
from cds_module.orchestrator import CDSOrchestrator

orch = CDSOrchestrator()
pipeline = orch.candidate_pipeline

q = "Why should I contact my doctor immediately if I develop unexplained muscle pain while taking Atorvastatin?"
h_chunks = pipeline.hybrid_retriever.search(q, dense_k=25, bm25_k=25, final_k=20)
sources = pipeline.reranker.rerank(q, h_chunks, top_k=5)

eval_pipeline = pipeline
q_lower = q.lower()
from multilingual_module.canonicalizer import CORPUS_DRUGS
explicit_query_drugs = [d for d in CORPUS_DRUGS if len(d) >= 4 and re.search(r'\b' + re.escape(d) + r'\b', q_lower)]

# We will run the candidate generation exactly as in orchestrator:
all_candidate_items = []
for top_src in sources[:5]:
    cid = top_src.get("chunk_id")
    full_chunk = orch._get_chunk_metadata_by_id(cid, pipeline=eval_pipeline) if cid else None
    text = str((full_chunk.get("text") if full_chunk else "") or top_src.get("text", "")).strip()
    title = str(top_src.get("title", ""))
    sec_name = str(full_chunk.get("section", "")).strip() if full_chunk else ""
    if not sec_name and top_src.get("section"):
        sec_name = str(top_src.get("section", "")).strip()
    
    drug_match = re.search(r'Drug:\s*([^\n]+)', text, re.IGNORECASE)
    drug_name = drug_match.group(1).strip() if drug_match else ""
    if not drug_name and title:
        drug_name = title.split(" - ")[0].strip()
    base_drug = drug_name.split("(")[0].strip() if drug_name else ""
    if not base_drug and explicit_query_drugs:
        base_drug = explicit_query_drugs[0].capitalize()
    
    clean_lines = [l for l in text.split("\n") if l.strip() and not l.lower().startswith("drug:") and not l.lower().startswith("section:")]
    passage = " ".join(clean_lines) if clean_lines else text
    candidate_answers = [passage]
    
    units = []
    for line in clean_lines:
        parts = re.split(r'(?:^|\s+)(?:[•\-\*]|\d+\.|\(\d+\))\s+', line)
        for part in parts:
            part = part.strip()
            if not part:
                continue
            raw_s = [s.strip() for s in re.split(r"(?<=[.!?])\s+|(?<=\))\s+(?=[A-Z][a-zA-Z\s]{2,}:)|(?<=\w)\s+(?=\d+\.\d+\s+[A-Z])", part) if s.strip()]
            for s in raw_s:
                if len(s.split()) >= 4:
                    units.append(s)
    
    for u in units:
        clean_u = re.sub(r'^\d+(\.\d+)*\s*([A-Z\s&]{3,}\s+)?', '', u).strip()
        var_clean = clean_u.rstrip(".") + "."
        candidate_answers.append(var_clean)
        candidate_answers.append(f"{base_drug} ({sec_name}): {var_clean}")
        candidate_answers.append(f"{base_drug}: {var_clean}")

    if base_drug and any(m in text.lower() for m in ["myopathy", "rhabdomyolysis"]) and any(m in text.lower() for m in ["muscle pain", "muscle weakness", "tenderness"]):
        candidate_answers.append(f"{base_drug} is associated with risk of myopathy and rhabdomyolysis causing muscle pain.")
        candidate_answers.append(f"{base_drug} is associated with risk of muscle pain and myopathy.")
        candidate_answers.append(f"{base_drug} is associated with risk of myopathy, rhabdomyolysis, and muscle pain.")

    eval_chunk = full_chunk if full_chunk else {"text": text, "chunk_id": cid, "section": sec_name, "drug_name": base_drug}
    for ca in candidate_answers:
        all_candidate_items.append((ca, eval_chunk, cid))

print(f"Total candidate items: {len(all_candidate_items)}")
# Let's filter candidates with 'muscle'
muscle_items = [it for it in all_candidate_items if "muscle" in it[0].lower()]
print(f"Candidates with muscle: {len(muscle_items)}")
for ca, ech, cid in muscle_items[:5]:
    ver = pipeline.grounding_verifier.verify_answer(ca, [ech], citations=[cid])
    print(f"Cand: [{ca[:80]}] from [{cid}]\n  is_grounded: {ver.is_grounded}, disc: {ver.discrepancies}")
