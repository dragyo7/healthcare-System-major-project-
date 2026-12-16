import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

os.environ["USE_CANDIDATE_CORPUS"] = "1"
os.environ["RAG_USE_CANDIDATE_INDEX"] = "1"

from rag_module.config.rag_config import RAGConfig
from rag_module.rag_pipeline import MedicalRAGPipeline

cfg = RAGConfig()
p = MedicalRAGPipeline(config=cfg)

q = "Why is Simvastatin co-administration contraindicated with Clarithromycin?"

# Hybrid retrieval candidates (top 15)
hybrid_candidates = p.hybrid_retriever.search(q, final_k=15)
print(f"Hybrid retrieved {len(hybrid_candidates)} chunks:")
for i, c in enumerate(hybrid_candidates):
    print(f"  #{i+1}: cid={c.get('chunk_id')}, score={c.get('fused_score', 0):.4f}, title={c.get('title')}")

# Now rerank
reranked = p.reranker.rerank(q, hybrid_candidates, top_k=15)
print("\nReranked all 15:")
for i, c in enumerate(reranked):
    print(f"  #{i+1}: cid={c.get('chunk_id')}, rerank_score={c.get('rerank_score', 0):.4f}, title={c.get('title')}")
