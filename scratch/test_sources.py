import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

os.environ["USE_CANDIDATE_CORPUS"] = "1"
os.environ["RAG_USE_CANDIDATE_INDEX"] = "1"

from rag_module.config.rag_config import RAGConfig
from rag_module.rag_pipeline import MedicalRAGPipeline
from cds_module.orchestrator import CDSOrchestrator

cfg = RAGConfig()
p = MedicalRAGPipeline(config=cfg)
orch = CDSOrchestrator(rag_pipeline=p)

rag_probe = p.query(
    user_query="How is pneumonia diagnosed and how is severity assessed?",
    mode="hybrid",
    top_k=3,
    generate_answer=False,
    verify_answer=False,
    audience="patient",
    patient_context={"age": 58, "gender": "male", "conditions": [], "allergies": [], "current_medications": []}
)

top_src = rag_probe.get("sources", [])[0]
print("TOP_SRC KEYS:", list(top_src.keys()))
print("TOP_SRC title:", top_src.get("title"))
print("TOP_SRC section:", top_src.get("section"))
print("TOP_SRC chunk_id:", top_src.get("chunk_id"))
cid = top_src.get("chunk_id")
full_chunk = orch._get_chunk_metadata_by_id(cid, pipeline=p)
print("FULL CHUNK FOUND?", full_chunk is not None)
if full_chunk:
    print("FULL CHUNK section:", full_chunk.get("section"))
    print("FULL CHUNK title:", full_chunk.get("title"))

# Test how sec_name should be resolved
if full_chunk:
    s_from_chunk = full_chunk.get("section")
    print("s_from_chunk:", s_from_chunk)

title = top_src.get("title", "")
if " - " in title:
    s_from_title = title.split(" - ", 1)[1].strip()
    print("s_from_title:", s_from_title)

