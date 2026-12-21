import sys, os
sys.path.insert(0, os.path.abspath("."))
import json
from cds_module.orchestrator import CDSOrchestrator

orch = CDSOrchestrator()
pipeline = orch.candidate_pipeline

queries = [
    ("What are the directions for mixing and preparing Amoxicillin powder for oral suspension?", ["suspension", "water"]),
    ("Can I keep the mixed liquid in the refrigerator after preparing Amoxicillin?", ["refrigerat"]),
    ("Why should I contact my doctor immediately if I develop unexplained muscle pain while taking Atorvastatin?", ["muscle"])
]

for q, expected in queries:
    print(f"\n=======================================================")
    print(f"QUERY: {q}")
    h_chunks = pipeline.hybrid_retriever.search(q, dense_k=25, bm25_k=25, final_k=20)
    sources = pipeline.reranker.rerank(q, h_chunks, top_k=5)
    
    res = orch._try_extractive_monograph_path(q, sources, audience="patient" if "doctor" in q or "refrigerator" in q else "doctor", pipeline=pipeline)
    if res:
        ans = res['answer']
        claims_met = [exp in ans.lower() for exp in expected]
        print(f"STATUS: {res['grounding_status']}")
        print(f"ANSWER: {ans}")
        print(f"CLAIMS MET: {all(claims_met)} ({expected})")
    else:
        print("FAILED: returned None")
