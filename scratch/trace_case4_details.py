import sys, os
sys.path.insert(0, os.path.abspath("."))
from cds_module.orchestrator import CDSOrchestrator

orch = CDSOrchestrator()
active_pipeline = orch.candidate_pipeline
q = "How do I mix Amoxicillin oral suspension and how long can I store it?"

h_chunks = active_pipeline.hybrid_retriever.search(q, dense_k=25, bm25_k=25, final_k=20)
sources = active_pipeline.reranker.rerank(q, h_chunks, top_k=5)
print("Sources:")
for s in sources:
    print(s.get("chunk_id"))

# Trace _try_extractive_monograph_path
# Let's inspect all_candidate_items inside _try_extractive_monograph_path
res = orch._try_extractive_monograph_path(q, sources, audience="patient", pipeline=active_pipeline)
print("Returned answer:\n", res["answer"] if res else "None")
