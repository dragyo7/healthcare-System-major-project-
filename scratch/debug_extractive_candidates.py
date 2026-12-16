import sys, os
sys.path.insert(0, os.path.abspath("."))
import json
from cds_module.orchestrator import CDSOrchestrator

orch = CDSOrchestrator()
pipeline = orch.candidate_pipeline

for q in [
    "Can I keep the mixed liquid in the refrigerator after preparing Amoxicillin?",
    "Why should I contact my doctor immediately if I develop unexplained muscle pain while taking Atorvastatin?"
]:
    print(f"\n=======================================================")
    print(f"QUERY: {q}")
    h_chunks = pipeline.hybrid_retriever.search(q, dense_k=25, bm25_k=25, final_k=20)
    sources = pipeline.reranker.rerank(q, h_chunks, top_k=5)
    
    # Run the exact logic of _try_extractive_monograph_path but print top 10 candidates and verifier results
    eval_pipeline = pipeline
    q_lower = q.lower()
    
    # We can call the internal method by temporarily attaching a debug print or by re-executing
    # Let's inspect what candidates are formed:
    for s in sources[:3]:
        cid = s.get("chunk_id")
        full_chunk = orch._get_chunk_metadata_by_id(cid, pipeline=eval_pipeline)
        text = str((full_chunk.get("text") if full_chunk else "") or s.get("text", "")).strip()
        print(f"Source {cid}: {text[:150]}...")
