import sys, os
sys.path.insert(0, os.path.abspath("."))
import json, re
from cds_module.orchestrator import CDSOrchestrator

orch = CDSOrchestrator()
pipeline = orch.candidate_pipeline

q = "Why should I contact my doctor immediately if I develop unexplained muscle pain while taking Atorvastatin?"
h_chunks = pipeline.hybrid_retriever.search(q, dense_k=25, bm25_k=25, final_k=20)
sources = pipeline.reranker.rerank(q, h_chunks, top_k=5)

# Let's inspect the sort order of all_candidate_items in _try_extractive_monograph_path
# Let's see what orch._try_extractive_monograph_path does:
# We can print all_candidate_items with their scores and whether they are in the top 40:
