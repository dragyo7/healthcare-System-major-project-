import os
os.environ["USE_CANDIDATE_CORPUS"] = "1"
os.environ["RAG_USE_CANDIDATE_INDEX"] = "1"

from rag_module.config.rag_config import RAGConfig
from rag_module.rag_pipeline import MedicalRAGPipeline
from cds_module.orchestrator import CDSOrchestrator
from cds_module.models import CDSEvaluateRequest

config = RAGConfig()
pipeline = MedicalRAGPipeline(config=config)
orchestrator = CDSOrchestrator(rag_pipeline=pipeline)

query = "What is the recommended dose and administration for Aspirin extended-release capsules?"
active_pipeline = orchestrator.candidate_pipeline or pipeline

h_chunks = active_pipeline.hybrid_retriever.search(query, dense_k=25, bm25_k=25, final_k=20)
print(f"Hybrid search returned {len(h_chunks)} chunks:")
for i, c in enumerate(h_chunks[:10]):
    print(f"[{i}] {c.get('chunk_id')} | {c.get('title')} | score: {c.get('score')} | dense: {c.get('dense_score')}")

extractive_res = orchestrator._try_extractive_monograph_path(
    query_text=query,
    sources=h_chunks[:5],
    audience="doctor",
    pipeline=active_pipeline
)

print("\nExtractive result:")
if extractive_res:
    print("Answer:", extractive_res.get("answer"))
    print("Citations:", [c.get("chunk_id") for c in extractive_res.get("citations", [])])
else:
    print("None")
