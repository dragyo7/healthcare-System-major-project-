import os, sys
sys.path.insert(0, os.path.abspath("."))

from rag_module.config.rag_config import RAGConfig
from cds_module.orchestrator import CDSOrchestrator
from rag_module.rag_pipeline import MedicalRAGPipeline

pipe = MedicalRAGPipeline(RAGConfig())
orch = CDSOrchestrator(rag_pipeline=pipe)
cand_pipe = orch.candidate_pipeline
q = "What clinical laboratory test is used to monitor Warfarin anticoagulation therapy?"

print("SIMILARITY_THRESHOLD in config:", cand_pipe.config.SIMILARITY_THRESHOLD)

dense_hits = cand_pipe.dense_retriever.search(q, top_k=5)
print("\nDense hits:")
for idx, (c_idx, score) in enumerate(dense_hits):
    chunk = cand_pipe.dense_retriever.get_chunk(c_idx)
    print(f"  {idx+1}: score={score:.4f} cid={chunk.get('chunk_id')}")

hybrid_hits = cand_pipe.hybrid_retriever.search(q, dense_k=5, bm25_k=5, final_k=5)
print("\nHybrid hits:")
for idx, chunk in enumerate(hybrid_hits):
    print(f"  {idx+1}: dense_score={chunk.get('dense_score')} fused_score={chunk.get('fused_score')} cid={chunk.get('chunk_id')}")

abstain, reason = cand_pipe.guardrails.should_abstain(hybrid_hits)
print("\nGuardrails should_abstain:", abstain)
print("Reason:", reason)
