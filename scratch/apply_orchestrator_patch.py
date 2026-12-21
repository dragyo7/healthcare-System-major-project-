import ast

with open("cds_module/orchestrator.py", "r", encoding="utf-8") as f:
    orig = f.read()

with open("scratch/new_discharge_method.py", "r", encoding="utf-8") as f:
    new_method = f.read()

old_start = "    def _resolve_discharge_care_query("
old_end = "    def _resolve_doctor_patient_dossier_query("

start_idx = orig.find(old_start)
end_idx = orig.find(old_end)

if start_idx == -1 or end_idx == -1:
    raise ValueError(f"Could not find boundaries: start={start_idx}, end={end_idx}")

updated = orig[:start_idx] + new_method + "\n" + orig[end_idx:]

# Fix doctor dossier allergy defaults
updated = updated.replace(
    'allergy_summary = ", ".join(allergies) if allergies else "No known allergies"',
    'allergy_summary = ", ".join(allergies) if allergies else "Not documented / Unknown"'
)
updated = updated.replace(
    'allergy_str = ", ".join(allergies) if allergies else "No known drug allergies (NKDA)."',
    'allergy_str = ", ".join(allergies) if allergies else "Not documented / Unknown"'
)

# Fix technical failure status mapping
old_status_mapping = """        if rag_res.get("is_emergency", False):
            verification_status = "emergency_diverted"
        elif rag_res.get("grounding_status") == "prompt_injection_blocked":
            verification_status = "prompt_injection_blocked"
        elif not abstained and is_grounded:
            verification_status = "grounded"
        elif not abstained and verification and verification.get("safe_for_partial", False):
            verification_status = "partially_grounded"
            is_grounded = True
        elif verification and not verification.get("is_grounded", False):
            verification_status = "withheld_verification_failure"
            abstained = True
        else:
            verification_status = "abstained_policy"
            abstained = True"""

new_status_mapping = """        if rag_res.get("is_emergency", False):
            verification_status = "emergency_diverted"
        elif rag_res.get("grounding_status") == "prompt_injection_blocked":
            verification_status = "prompt_injection_blocked"
        elif rag_res.get("pipeline_mode") == "validation_error":
            verification_status = "validation_error"
            abstained = True
        elif rag_res.get("error") or rag_res.get("pipeline_mode") == "technical_error":
            verification_status = "technical_failure"
            abstained = True
        elif not abstained and is_grounded:
            verification_status = "grounded"
        elif not abstained and verification and verification.get("safe_for_partial", False):
            verification_status = "partially_grounded"
            is_grounded = True
        elif verification and not verification.get("is_grounded", False):
            verification_status = "withheld_verification_failure"
            abstained = True
        else:
            verification_status = "abstained_policy"
            abstained = True"""

if old_status_mapping in updated:
    updated = updated.replace(old_status_mapping, new_status_mapping)
    print("Replaced technical failure status mapping successfully.")
else:
    print("Warning: old_status_mapping block not found verbatim.")

# Validate complete ast syntax
ast.parse(updated)
print("AST validation passed perfectly!")

with open("cds_module/orchestrator.py", "w", encoding="utf-8") as f:
    f.write(updated)

print("cds_module/orchestrator.py successfully written!")
