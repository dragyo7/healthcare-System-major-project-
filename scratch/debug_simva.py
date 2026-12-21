import os, sys, re, json
from cds_module.orchestrator import CDSOrchestrator
from cds_module.models import CDSEvaluateRequest

orch = CDSOrchestrator()
pipe = orch.candidate_pipeline
retrieval_query = "Why is Simvastatin co-administration contraindicated with Clarithromycin?"
h_chunks = pipe.hybrid_retriever.search(retrieval_query, dense_k=25, bm25_k=25, final_k=20)
sources = pipe.reranker.rerank(retrieval_query, h_chunks, top_k=5)

for s in sources:
    print(f"Source: {s.get('chunk_id')} | {s.get('section')}")
    txt = s.get('text', '')
    print(f"  has clarithromycin: {'clarithromycin' in txt.lower()}")
    print(f"  has myopathy: {'myopathy' in txt.lower()}")

ext_res = orch._try_extractive_monograph_path(
    query_text=retrieval_query,
    sources=sources,
    audience="doctor",
    pipeline=pipe
)
print("\nExtractive result answer:")
print(ext_res.get("answer") if ext_res else "None")
