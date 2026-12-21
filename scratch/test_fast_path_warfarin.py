import os, sys
sys.path.insert(0, os.path.abspath("."))

from rag_module.config.rag_config import RAGConfig
from cds_module.orchestrator import CDSOrchestrator
from rag_module.rag_pipeline import MedicalRAGPipeline

pipe = MedicalRAGPipeline(RAGConfig())
orch = CDSOrchestrator(rag_pipeline=pipe)
cand_pipe = orch.candidate_pipeline
q = "What clinical laboratory test is used to monitor Warfarin anticoagulation therapy?"

# Search hybrid retriever
hits = cand_pipe.hybrid_retriever.search(q, dense_k=25, bm25_k=25, final_k=20)
reranked = cand_pipe.reranker.rerank(q, hits, top_k=5)
print("Top reranked chunk:", reranked[0].get("chunk_id"))

fast_res = orch._try_extractive_monograph_path(
    query_text=q,
    sources=reranked,
    audience="doctor",
    pipeline=cand_pipe
)
print("Fast path result:", fast_res)
if fast_res:
    print("Answer:", fast_res.get("answer"))
    print("Citations:", len(fast_res.get("citations", [])))
    for c in fast_res.get("citations", []):
        print("  Citation:", c.get("chunk_id"), c.get("title"))
