import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

os.environ["USE_CANDIDATE_CORPUS"] = "1"
os.environ["RAG_USE_CANDIDATE_INDEX"] = "1"

from rag_module.config.rag_config import RAGConfig
from rag_module.rag_pipeline import MedicalRAGPipeline

cfg = RAGConfig()
p = MedicalRAGPipeline(config=cfg)

chunk = next((m for m in p.dense_retriever.metadata if m.get("chunk_id") == "spl_333642fd_levothyroxine_boxed_warning-c0"), None)

cands = [
    "Levothyroxine has a boxed warning: In euthyroid patients, doses within daily requirements are ineffective for weight reduction.",
    "Levothyroxine has a boxed warning: In euthyroid patients, levothyroxine doses within the range of daily hormonal requirements are ineffective for weight reduction, and larger doses may produce serious or even life-threatening manifestations of toxicity.",
    "Levothyroxine has a boxed warning: Doses within daily requirements are ineffective for weight reduction, and larger levothyroxine doses may produce life-threatening manifestations of toxicity."
]

for cand in cands:
    v = p.grounding_verifier.verify_answer(
        cand,
        [chunk],
        citations=["spl_333642fd_levothyroxine_boxed_warning-c0"]
    )
    print("\n---")
    print("Cand:", cand)
    print("is_grounded:", v.is_grounded, "claims:", len(v.claim_results))
    for cr in v.claim_results:
        print("  status:", cr.status, "reason:", cr.discrepancy_reason, "claim:", cr.claim_text)
