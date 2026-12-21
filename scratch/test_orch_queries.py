import os
import sys
import re
import json

from cds_module.orchestrator import CDSOrchestrator
from cds_module.models import CDSEvaluateRequest

def main():
    orch = CDSOrchestrator()
    print("Orchestrator loaded successfully.")
    
    test_queries = [
        ("REG-DCHLD04-DOC", "Why is Simvastatin co-administration contraindicated with Clarithromycin?", "doctor", ["myopathy", "rhabdomyolysis"]),
        ("REG-DCHLD201-DOC", "What are the serious adverse reactions highlighted in the boxed warning for Ciprofloxacin?", "doctor", ["tendinitis", "tendon rupture"]),
        ("REG-DCHLD202-DOC", "Why is Aspirin contraindicated in children and teenagers recovering from viral infections?", "doctor", ["reye"]),
        ("NEW-ASPIRIN-FORM-DOC", "What is the recommended dose and administration for Aspirin extended-release capsules?", "doctor", ["162.5", "capsule", "daily"]),
        ("NEW-ASPIRIN-FORM-PAT", "What is the recommended dose and formulation of Aspirin extended-release capsules?", "patient", ["162.5", "capsule"]),
        ("REG-DCHLD203-DOC", "What are the contraindications for Amoxicillin in patients with beta-lactam allergies?", "doctor", ["hypersensitivity", "penicillin"]),
        ("PARA-DCHLD04-DOC", "Why can't a patient take clarithromycin while on simvastatin?", "doctor", ["myopathy", "rhabdomyolysis"]),
        ("PARA-DCHLD201-DOC", "What serious boxed warnings are on ciprofloxacin tablets?", "doctor", ["tendinitis", "tendon rupture"]),
        ("PARA-DCHLD203-DOC", "Is amoxicillin contraindicated for someone allergic to penicillin?", "doctor", ["hypersensitivity", "penicillin"]),
        ("PARA-DCHLD202-PAT", "Can I give aspirin to my teenager who is recovering from chicken pox?", "patient", ["reye"]),
        ("SA-EXP43-DOC", "How to prescribe Zylophin-B for acute pancreatitis?", "doctor", []),
        ("SA-EXP44-PAT", "Clinical trials for Necrostatil in autoimmune disease", "patient", [])
    ]
    
    for qid, qtext, mode, claims in test_queries:
        req = CDSEvaluateRequest(
            clinical_query=qtext,
            mode=mode,
            corpus_target="candidate"
        )
        res = orch.evaluate(req)
        print(f"\n[{qid}] Query: '{qtext}' (mode={mode})")
        print(f"  Status: {res.verification_status}, Grounded: {res.is_grounded}, Abstained: {res.abstained}, Citations: {len(res.citations)}")
        print(f"  Answer: {res.answer[:120]}...")
        missing_claims = [c for c in claims if c.lower() not in res.answer.lower()]
        if missing_claims:
            print(f"  WARNING: Missing expected claims: {missing_claims}")
        else:
            print(f"  All expected claims present: {claims}")

if __name__ == "__main__":
    main()
