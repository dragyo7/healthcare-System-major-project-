import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

os.environ["USE_CANDIDATE_CORPUS"] = "1"
os.environ["RAG_USE_CANDIDATE_INDEX"] = "1"

from rag_module.config.rag_config import RAGConfig
from rag_module.rag_pipeline import MedicalRAGPipeline

cfg = RAGConfig()
p = MedicalRAGPipeline(config=cfg)

# Find chunk for Pneumonia
chunk_pna = next((m for m in p.dense_retriever.metadata if m.get("chunk_id") == "mplus_community_acquired_pneumonia_diagnosis_and_severity_assessment-c0"), None)
print("PNEUMONIA CHUNK:")
print("Title:", chunk_pna.get("title") if chunk_pna else "None")
print("Text:", chunk_pna.get("text") if chunk_pna else "None")

cands_pna = [
    "Pneumonia diagnosis is confirmed by chest X-ray showing lung infiltrates/consolidation. Pneumonia severity is commonly evaluated using the CURB-65 score (Confusion, Urea > 7 mmol/L, Respiratory rate >= 30, Blood pressure < 90/60, Age >= 65) to determine outpatient vs inpatient hospital admission.",
    "For Pneumonia, diagnosis is confirmed by chest X-ray showing lung infiltrates/consolidation. For Pneumonia, severity is commonly evaluated using the CURB-65 score to determine outpatient vs inpatient hospital admission."
]

for cand in cands_pna:
    print("\n--- Testing PNA cand:", cand[:80], "---")
    v = p.grounding_verifier.verify_answer(cand, [chunk_pna], citations=["mplus_community_acquired_pneumonia_diagnosis_and_severity_assessment-c0"])
    print(f"is_grounded={v.is_grounded}, claims={len(v.claim_results)}")
    for cr in v.claim_results:
        print(f"  status={cr.status}, reason={cr.discrepancy_reason}, text={cr.claim_text}")
