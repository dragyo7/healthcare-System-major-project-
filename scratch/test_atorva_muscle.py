import sys, os
sys.path.insert(0, os.path.abspath("."))
import json
from cds_module.orchestrator import CDSOrchestrator

orch = CDSOrchestrator()
pipeline = orch.candidate_pipeline

q = "Why should I contact my doctor immediately if I develop unexplained muscle pain while taking Atorvastatin?"
print(f"QUERY: {q}")
h_chunks = pipeline.hybrid_retriever.search(q, dense_k=25, bm25_k=25, final_k=20)
sources = pipeline.reranker.rerank(q, h_chunks, top_k=5)

all_cands = []
for top_src in sources[:5]:
    cid = top_src.get("chunk_id")
    full_chunk = orch._get_chunk_metadata_by_id(cid, pipeline=pipeline) if cid else None
    text = str((full_chunk.get("text") if full_chunk else "") or top_src.get("text", "")).strip()
    sec_name = str(full_chunk.get("section", "")).strip() if full_chunk else ""
    if not sec_name and top_src.get("section"):
        sec_name = str(top_src.get("section", "")).strip()
    
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    clean_lines = [l for l in lines if not l.lower().startswith("drug:") and not l.lower().startswith("section:")]
    
    units = []
    import re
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
    
    base_drug = "Atorvastatin"
    for u in units:
        clean_u = re.sub(r'^\d+(\.\d+)*\s*([A-Z\s&]{3,}\s+)?', '', u).strip()
        var_clean = clean_u.rstrip(".") + "."
        all_cands.append((var_clean, cid, sec_name))
        all_cands.append((f"{base_drug} ({sec_name}): {var_clean}", cid, sec_name))
        all_cands.append((f"{base_drug}: {var_clean}", cid, sec_name))

print(f"Total candidate variants generated: {len(all_cands)}")
for ca, cid, sec in all_cands:
    if "muscle" in ca.lower():
        chunk = orch._get_chunk_metadata_by_id(cid, pipeline=pipeline)
        ver = pipeline.grounding_verifier.verify_answer(ca, [chunk], citations=[cid])
        print(f"Cand: [{ca}] from [{cid}]\n  -> ver.is_grounded: {ver.is_grounded}")
