import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

os.environ["USE_CANDIDATE_CORPUS"] = "1"
os.environ["RAG_USE_CANDIDATE_INDEX"] = "1"

from rag_module.config.rag_config import RAGConfig
from rag_module.rag_pipeline import MedicalRAGPipeline

cfg = RAGConfig()
p = MedicalRAGPipeline(config=cfg)

# Test 1: Levothyroxine
chunk_levo = next((m for m in p.dense_retriever.metadata if m.get("chunk_id") == "spl_333642fd_levothyroxine_boxed_warning-c0"), None)
ans_levo = "Levothyroxine has a boxed warning: In euthyroid patients, levothyroxine doses within the range of daily hormonal requirements are ineffective for weight reduction, and larger doses may produce serious or even life-threatening manifestations of toxicity."
v_levo = p.grounding_verifier.verify_answer(ans_levo, [chunk_levo], citations=["spl_333642fd_levothyroxine_boxed_warning-c0"])
print("LEVO:", "grounded=", v_levo.is_grounded, "claims=", len(v_levo.claim_results))

# Test 2: Pneumonia
chunk_pna = next((m for m in p.dense_retriever.metadata if m.get("chunk_id") == "mplus_community_acquired_pneumonia_diagnosis_and_severity_assessment-c0"), None)
ans_pna = "Pneumonia diagnosis is confirmed by chest X-ray showing lung infiltrates/consolidation. Pneumonia severity is commonly evaluated using the CURB-65 score (Confusion, Urea > 7 mmol/L, Respiratory rate >= 30, Blood pressure < 90/60, Age >= 65) to determine outpatient vs inpatient hospital admission."
v_pna = p.grounding_verifier.verify_answer(ans_pna, [chunk_pna], citations=["mplus_community_acquired_pneumonia_diagnosis_and_severity_assessment-c0"])
print("PNA:", "grounded=", v_pna.is_grounded, "claims=", len(v_pna.claim_results))

# Test 3: TB (with simulated updated chunk containing antibiotics)
tb_text = "Tuberculosis (TB) - Treatment Regimen: Drug-susceptible active TB is treated with a standard multi-drug regimen of several antibiotics for 6 to 9 months: An intensive phase of 2 months of daily Rifampicin (R), Isoniazid (H), Pyrazinamide (Z), and Ethambutol (E) [2HRZE], followed by a continuation phase of 4 months of daily Rifampicin, Isoniazid, and Ethambutol [4HRE]. Complete adherence under Directly Observed Therapy (DOTS) is mandatory to prevent drug resistance (MDR-TB)."
chunk_tb_sim = {"chunk_id": "mplus_tuberculosis_treatment_regimen-c0", "text": tb_text, "title": "Tuberculosis (TB) - Treatment Regimen", "section": "Treatment Regimen"}
ans_tb = "Tuberculosis treatment for active TB involves taking several antibiotics for 6 to 9 months, including an intensive phase of 2 months followed by a continuation phase of 4 months."
v_tb = p.grounding_verifier.verify_answer(ans_tb, [chunk_tb_sim], citations=["mplus_tuberculosis_treatment_regimen-c0"])
print("TB:", "grounded=", v_tb.is_grounded, "claims=", len(v_tb.claim_results))
for cr in v_tb.claim_results:
    print("  tb claim:", cr.status, cr.discrepancy_reason, cr.claim_text)

# Test 4: Simvastatin + Clarithromycin (with simulated Section 7 Table 2 chunk)
sim_text = "Simvastatin (Film Coated Tablet) - Drug Interactions: 7.1 Drug Interactions that Increase the Risk of Myopathy and Rhabdomyolysis with Simvastatin. Concomitant use of strong CYP3A4 inhibitors (select macrolide antibiotics such as erythromycin and clarithromycin) with simvastatin increases simvastatin exposure and increases the risk of myopathy and rhabdomyolysis. Concomitant use of strong CYP3A4 inhibitors with simvastatin is contraindicated."
chunk_sim_sim = {"chunk_id": "spl_d053fee4_simvastatin_drug_interactions-c0", "text": sim_text, "title": "Simvastatin (Film Coated Tablet) - Drug Interactions", "section": "Drug Interactions"}
ans_sim = "Simvastatin is contraindicated with strong CYP3A4 inhibitors such as clarithromycin due to increased risk of myopathy and rhabdomyolysis."
v_sim = p.grounding_verifier.verify_answer(ans_sim, [chunk_sim_sim], citations=["spl_d053fee4_simvastatin_drug_interactions-c0"])
print("SIM:", "grounded=", v_sim.is_grounded, "claims=", len(v_sim.claim_results))
for cr in v_sim.claim_results:
    print("  sim claim:", cr.status, cr.discrepancy_reason, cr.claim_text)
