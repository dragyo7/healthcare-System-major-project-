import re
import ast

file_path = "cds_module/orchestrator.py"
with open(file_path, "r", encoding="utf-8") as f:
    code = f.read()

# 1. Fix conversational reference resolution bug (latter/second selecting first drug)
old_ref_logic = """            if re.search(r"\\b(?:second|latter)\\b", q_lower):
                if len(ordered_drugs) >= 2:
                    antecedent_drug = ordered_drugs[1]
                elif ordered_drugs:
                    antecedent_drug = ordered_drugs[0]
            elif re.search(r"\\b(?:first|former)\\b", q_lower):
                if ordered_drugs:
                    antecedent_drug = ordered_drugs[0]
            else:
                if ordered_drugs:
                    antecedent_drug = ordered_drugs[0]"""

new_ref_logic = """            if re.search(r"\\b(?:second|latter)\\b", q_lower):
                if len(ordered_drugs) >= 2:
                    antecedent_drug = ordered_drugs[1]
                else:
                    # Do NOT silently fall back to first medicine when second is explicitly requested
                    antecedent_drug = None
            elif re.search(r"\\b(?:first|former)\\b", q_lower):
                if ordered_drugs:
                    antecedent_drug = ordered_drugs[0]
            else:
                if ordered_drugs:
                    antecedent_drug = ordered_drugs[0]"""

if old_ref_logic in code:
    code = code.replace(old_ref_logic, new_ref_logic, 1)
    print("Fixed: conversational reference resolution for second/latter.")
else:
    print("Warning: old_ref_logic not found exactly.")

# 2. Fix passing resolved retrieval_query to _resolve_discharge_care_query
old_call = """        if request.mode == "patient" and request.patient_context:
            discharge_res = self._resolve_discharge_care_query(
                query_text=query_text,
                patient_context=request.patient_context,
                effective_lang=effective_lang,
                detected_lang=detected_info["language"],
                canon_info=canon_info,
                detected_interactions=detected_interactions,
                safety_alerts=safety_alerts
            )"""

new_call = """        if request.mode == "patient" and request.patient_context:
            discharge_res = self._resolve_discharge_care_query(
                query_text=retrieval_query or query_text,
                patient_context=request.patient_context,
                effective_lang=effective_lang,
                detected_lang=detected_info["language"],
                canon_info=canon_info,
                detected_interactions=detected_interactions,
                safety_alerts=safety_alerts
            )"""

if old_call in code:
    code = code.replace(old_call, new_call, 1)
    print("Fixed: passed resolved retrieval_query to _resolve_discharge_care_query.")
else:
    print("Warning: old_call not found exactly.")

# Verify AST
ast.parse(code)
with open(file_path, "w", encoding="utf-8") as f:
    f.write(code)
print("AST validation passed and base fixes saved.")
