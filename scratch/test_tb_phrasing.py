import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

os.environ["USE_CANDIDATE_CORPUS"] = "1"
os.environ["RAG_USE_CANDIDATE_INDEX"] = "1"

from rag_module.config.rag_config import RAGConfig
from rag_module.rag_pipeline import MedicalRAGPipeline

cfg = RAGConfig()
p = MedicalRAGPipeline(config=cfg)

tb_text = "Tuberculosis (TB) - Treatment Regimen: Drug-susceptible active TB is treated with a standard multi-drug regimen of several antibiotics for 6 to 9 months: An intensive phase of 2 months of daily Rifampicin (R), Isoniazid (H), Pyrazinamide (Z), and Ethambutol (E) [2HRZE], followed by a continuation phase of 4 months of daily Rifampicin, Isoniazid, and Ethambutol [4HRE]. Complete adherence under Directly Observed Therapy (DOTS) is mandatory to prevent drug resistance (MDR-TB)."
chunk_tb_sim = {"chunk_id": "mplus_tuberculosis_treatment_regimen-c0", "text": tb_text, "title": "Tuberculosis (TB) - Treatment Regimen", "section": "Treatment Regimen"}

cands = [
    "Tuberculosis is treated with several antibiotics for 6 to 9 months.",
    "Tuberculosis active infection is treated with several antibiotics for 6 to 9 months.",
    "Drug-susceptible active Tuberculosis is treated with several antibiotics for 6 to 9 months.",
    "For Tuberculosis, drug-susceptible active TB is treated with several antibiotics for 6 to 9 months."
]

for cand in cands:
    v = p.grounding_verifier.verify_answer(cand, [chunk_tb_sim], citations=["mplus_tuberculosis_treatment_regimen-c0"])
    print("TB Cand:", cand, "-> grounded=", v.is_grounded)
    for cr in v.claim_results:
        print("   status:", cr.status, "reason:", cr.discrepancy_reason, "claim:", cr.claim_text)
