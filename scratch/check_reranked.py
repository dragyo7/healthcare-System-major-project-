import os, sys
sys.path.insert(0, os.path.abspath("."))

from rag_module.config.rag_config import RAGConfig
from cds_module.orchestrator import CDSOrchestrator
from rag_module.rag_pipeline import MedicalRAGPipeline

pipe = MedicalRAGPipeline(RAGConfig())
orch = CDSOrchestrator(rag_pipeline=pipe)
cand_pipe = orch.candidate_pipeline
q = "What clinical laboratory test is used to monitor Warfarin anticoagulation therapy?"

query_analysis = cand_pipe.query_analyzer.analyze(q)
retrieved = cand_pipe.hybrid_retriever.search(q, dense_k=20, bm25_k=20, final_k=20)
print(f"Hybrid retrieved: {len(retrieved)} chunks")

reranked = cand_pipe.reranker.rerank(q, retrieved, top_k=5)
print(f"Reranked: {len(reranked)} chunks")
for i, c in enumerate(reranked):
    print(f"  {i+1}: score={c.get('score')} dense_score={c.get('dense_score')} fused_score={c.get('fused_score')} cid={c.get('chunk_id')}")

should_abs, msg = cand_pipe.guardrails.check_abstention(reranked)
print(f"check_abstention: should_abs={should_abs}")
print(f"msg: {msg}")
