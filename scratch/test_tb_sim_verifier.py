import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

os.environ["USE_CANDIDATE_CORPUS"] = "1"
os.environ["RAG_USE_CANDIDATE_INDEX"] = "1"

from rag_module.config.rag_config import RAGConfig
from rag_module.rag_pipeline import MedicalRAGPipeline

cfg = RAGConfig()
p = MedicalRAGPipeline(config=cfg)

# TB
chunk_tb = next((m for m in p.dense_retriever.metadata if m.get("chunk_id") == "mplus_tuberculosis_treatment_regimen-c0"), None)
print("TB CHUNK:")
print("Title:", chunk_tb.get("title") if chunk_tb else "None")
print("Text:", chunk_tb.get("text") if chunk_tb else "None")

# Simvastatin
chunk_sim = next((m for m in p.dense_retriever.metadata if m.get("chunk_id") == "spl_d053fee4_simvastatin_contraindications-c0"), None)
print("\nSIMVASTATIN CONTRAINDICATIONS CHUNK:")
print("Title:", chunk_sim.get("title") if chunk_sim else "None")
print("Text:", chunk_sim.get("text") if chunk_sim else "None")
