import sys, os
sys.path.insert(0, os.path.abspath("."))
import json
from cds_module.orchestrator import CDSOrchestrator

orch = CDSOrchestrator()
pipeline = orch.candidate_pipeline

q = "Why should I contact my doctor immediately if I develop unexplained muscle pain while taking Atorvastatin?"
h_chunks = pipeline.hybrid_retriever.search(q, dense_k=25, bm25_k=25, final_k=20)
sources = pipeline.reranker.rerank(q, h_chunks, top_k=5)

# Let's inspect ordered_sources in _try_extractive_monograph_path:
explicit_query_drugs = ["atorvastatin"]
ordered_sources = []
for s in sources:
    cid = str(s.get("chunk_id", "")).lower()
    stxt = str(s.get("text", "")).lower()
    stitle = str(s.get("title", "")).lower()
    s_drug = str(s.get("drug_name") or "").lower()
    if not s_drug and " - " in stitle:
        s_drug = stitle.split(" - ")[0].strip().lower()
    if s_drug and not any(qd in s_drug for qd in explicit_query_drugs):
        continue
    if not s_drug and not any(qd in cid or qd in stitle or qd in stxt for qd in explicit_query_drugs):
        continue
    ordered_sources.append(s)

print(f"Ordered sources count: {len(ordered_sources)}")
for s in ordered_sources:
    cid = s.get("chunk_id")
    full_chunk = orch._get_chunk_metadata_by_id(cid, pipeline=pipeline) if cid else None
    text = str((full_chunk.get("text") if full_chunk else "") or s.get("text", "")).strip()
    title = str(s.get("title", ""))
    sec_name = str(full_chunk.get("section", "")).strip() if full_chunk else ""
    print(f"  Source: {cid}, sec_name: '{sec_name}', text len: {len(text)}")
    print(f"  'myopathy' in text.lower(): {'myopathy' in text.lower()}")
    print(f"  'muscle pain' in text.lower(): {'muscle pain' in text.lower()}")
