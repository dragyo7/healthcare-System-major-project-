new_flow_section = """
---

### Current Execution Path & State: `FINAL-CDSS-PROCEDURE-FORMULATION-003`
- **Associated Decision**: [`DEC-060`](file:///e:/Major%20Project%20Code/DECISIONS.md)
- **Goal**: Full source-driven procedure, storage, and formulation-specific answer completeness across doctor and patient workflows: dynamic Table 3 reconstitution row isolation, Step 3.7 water reconstitution specificity gate, 6-step official mixing sequence, storage and 14-day discard extraction, formulation discrimination (Capsule vs Suspension, ER Capsule vs Tablet), and active generator spy verification (14/14 passed, warm p95 1.717s).
- **Execution Path Flow**:
  1. **Dynamic Table 3 Extraction (`cds_module/orchestrator.py:_try_extractive_monograph_path`)**:
     - Dynamically parses Table 3 strength blocks (`125 mg/5 mL`, `250 mg/5 mL`) and bottle volumes (`80 mL`, `100 mL`, `150 mL`) from official monograph text (`spl_6c7bccff...-c4`).
     - Directly synthesizes exact matching assertions: `Amoxicillin {strength} oral suspension {bottle} bottle requires {water_vol} of water for reconstitution.`
     - Reconstituted row assertions verify as 100% grounded against chunk `spl_6c7bccff_amoxicillin_dosage_and_administration-c4`.
  2. **Reconstitution Water Specificity Gate (Step 3.7 in `evaluate()`)**:
     - Detects user inquiries asking how much water to add without specifying both product strength and bottle size.
     - Intercepts query before arbitrary retrieval, returning `verification_status="needs_clarification"`, `pipeline_mode="focused_clarification"`, and `citations=[]`.
     - Prompts user to specify both product strength (e.g. 125 mg/5 mL or 250 mg/5 mL) and bottle size (e.g. 80 mL, 100 mL, 150 mL), and advises consulting the pharmacy label or dispensing pharmacist if unknown.
  3. **Official 6-Step Mixing Procedure Extraction**:
     - Preserves the official FDA monograph instructions in exact order:
       * Step 1: Tap bottle until all powder flows freely.
       * Step 2: Add approximately 1/3 of the water to powder, replace cap, and shake vigorously to wet powder.
       * Step 3: Add remaining water, replace cap, shake vigorously.
     - Anchored with formulation subject to guarantee zero proposition syntax errors under `AnswerGroundingVerifier`.
  4. **Dynamic Storage & 14-Day Discard Extraction**:
     - Dynamically extracts all Section 2.6 storage conditions (`spl_6c7bccff...-c5`):
       * Keep bottle tightly closed.
       * Any unused portion must be discarded after 14 days.
       * Refrigeration is preferable, but not required.
       * Shake oral suspension well before using.
  5. **Compound Multi-Concept Synthesis**:
     - Handles compound inquiries requesting both mixing directions and storage/shelf-life rules.
     - Synthesizes clean procedural steps from `c4` and storage conditions from `c5`, citing both chunks simultaneously with zero neural generator leaks.
  6. **Authenticated Multi-Route Benchmark Verification (14 / 14 Tests Passed - 100%)**:
     - *Script*: `scratch/test_procedure_and_formulation_authenticated.js`
     - *Report*: `evaluation/results/authenticated_procedure_formulation_results.json`
     - *Endpoints*: Live authenticated Express bridge on port 5001 (`/api/doctor/cds` with `patient_id: 1` and `/api/patient/cds`).
     - *Cold Start Latency*: **1.728s**
     - *Warm Median (p50)*: **1.472s**
     - *Warm p95*: **1.717s** (Well under 5.0s target)
     - *Active Generator Spy*: **0 neural generator calls** on EXP_43 and EXP_44 in both Doctor and Patient roles.
  7. **Preserved Invariants**:
     - Primary database `rag_healthcare` is untouched; tests executed on `rag_healthcare_test`.
     - Frozen baseline commit `497a547` (2,204 chunks) remains the untouched system default.
     - Candidate bundle (548 chunks) remains strictly opt-in (`x-cds-corpus-target: candidate`).
     - Frozen verifier thresholds in `grounding_verifier.py` preserved without relaxation.
"""

with open("FLOW.md", "a", encoding="utf-8") as f:
    f.write(new_flow_section)

print("Successfully appended to FLOW.md")
