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

# Run orch._try_extractive_monograph_path directly
res = orch._try_extractive_monograph_path(q, sources, audience="patient", pipeline=pipeline)
print("Extractive path returned:", res['answer'] if res else None)
