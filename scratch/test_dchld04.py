import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

os.environ["USE_CANDIDATE_CORPUS"] = "1"
os.environ["RAG_USE_CANDIDATE_INDEX"] = "1"

from rag_module.config.rag_config import RAGConfig
from rag_module.rag_pipeline import MedicalRAGPipeline
from cds_module.orchestrator import CDSOrchestrator
from cds_module.models import CDSEvaluateRequest, PatientContext

cfg = RAGConfig()
p = MedicalRAGPipeline(config=cfg)
orch = CDSOrchestrator(rag_pipeline=p)

req = CDSEvaluateRequest(
    clinical_query="Why is Simvastatin co-administration contraindicated with Clarithromycin?",
    mode="doctor",
    candidate_medications=[]
)

resp = orch.evaluate(req)
print("ANSWER:", resp.answer)
print("PIPELINE_MODE:", resp.pipeline_mode)
print("IS_GROUNDED:", resp.is_grounded)
print("CITATIONS:", [c.chunk_id for c in resp.citations])
