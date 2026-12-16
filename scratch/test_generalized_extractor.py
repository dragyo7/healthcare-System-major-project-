import os
import sys
import re
import json

from rag_module.safety.grounding_verifier import AnswerGroundingVerifier

def clean_label_text(text: str):
    # Normalize colons followed by capitalized letters (e.g. 'syndrome:Children' -> 'syndrome: Children')
    norm = re.sub(r':([A-Z])', r': \1', text)
    lines = [l.strip() for l in norm.split("\n") if l.strip()]
    clean_lines = [l for l in lines if not l.lower().startswith("drug:") and not l.lower().startswith("section:")]
    return clean_lines

def extract_source_clauses(clean_lines, base_drug: str, sec_name: str):
    candidates = []
    
    # Collect raw units (sentences and bullet items)
    units = []
    for line in clean_lines:
        # Split on bullet points or numbers
        parts = re.split(r'(?:^|\s+)(?:[•\-\*]|\d+\.|\(\d+\))\s+', line)
        for part in parts:
            part = part.strip()
            if not part:
                continue
            # Split into sentences
            raw_s = [s.strip() for s in re.split(r"(?<=[.!?])\s+", part) if s.strip()]
            for s in raw_s:
                if len(s.split()) >= 4:
                    units.append(s)
    
    for u in units:
        # Clean leading section numbers e.g. '5.1 ', '4 CONTRAINDICATIONS '
        clean_u = re.sub(r'^\d+(\.\d+)*\s*([A-Z\s&]{3,}\s+)?', '', u).strip()
        # Clean leading header label e.g. 'Warnings Reye’s syndrome: ' or 'WARNING: '
        clean_clause = re.sub(r'^(?:[A-Za-z0-9\s’\'-]+:\s*)+', '', clean_u).strip()
        
        variants = [clean_u]
        if clean_clause and clean_clause != clean_u and len(clean_clause.split()) >= 4:
            variants.append(clean_clause)
            
        for var in variants:
            var_clean = var.rstrip(".") + "."
            candidates.append(var_clean)
            if base_drug and not var_clean.lower().startswith(base_drug.lower()):
                # Provide subject-attributed candidate
                candidates.append(f"{base_drug} ({sec_name}): {var_clean}")
                candidates.append(f"For {base_drug}, {var_clean}")
                candidates.append(f"{base_drug} warning: {var_clean}")
                candidates.append(f"{base_drug} is {var_clean[0].lower() + var_clean[1:]}")
                candidates.append(f"{base_drug} {var_clean}")
                
            # If brand name is present (e.g. Durlaza), replace with drug name
            if "durlaza" in var_clean.lower() and base_drug:
                brand_sub = re.sub(r'\bDURLAZA\b', f'{base_drug} extended-release capsules', var_clean, flags=re.IGNORECASE)
                candidates.append(brand_sub)
                candidates.append(f"For {base_drug}, {brand_sub}")
                
    # Also include adjacent pairs for conditions that span across two sentences
    for i in range(len(units) - 1):
        pair = f"{units[i].strip()} {units[i+1].strip()}"
        clean_pair = re.sub(r'^\d+(\.\d+)*\s*([A-Z\s&]{3,}\s+)?', '', pair).strip()
        candidates.append(clean_pair)
        if base_drug and not clean_pair.lower().startswith(base_drug.lower()):
            candidates.append(f"{base_drug}: {clean_pair}")

    return candidates

def main():
    verifier = AnswerGroundingVerifier()
    
    with open("data/faiss_index_candidate/candidate_chunks.json", "r", encoding="utf-8") as f:
        chunks = json.load(f)
        
    chunk_map = {c["chunk_id"]: c for c in chunks}
    
    test_cases = [
        {
            "name": "Simvastatin Clarithromycin Contraindication",
            "chunk_id": "spl_d053fee4_simvastatin_contraindications-c0",
            "drug": "Simvastatin",
            "sec": "Contraindications",
            "check": lambda ans: "clarithromycin" in ans.lower() or "cyp3a4" in ans.lower()
        },
        {
            "name": "Ciprofloxacin Boxed Warning",
            "chunk_id": "spl_178dc379_ciprofloxacin_boxed_warning-c0",
            "drug": "Ciprofloxacin",
            "sec": "Boxed Warning",
            "check": lambda ans: "tendinitis" in ans.lower() or "tendon" in ans.lower()
        },
        {
            "name": "Aspirin OTC Reye's Syndrome Warning",
            "chunk_id": "spl_119de26f_aspirin_warnings_and_precautions-c0",
            "drug": "Aspirin",
            "sec": "Warnings & Precautions",
            "check": lambda ans: "reye" in ans.lower() or "chicken pox" in ans.lower()
        },
        {
            "name": "Aspirin ER Capsule Dosing",
            "chunk_id": "spl_4c2a1403_aspirin_dosage_and_administration-c0",
            "drug": "Aspirin",
            "sec": "Dosage & Administration",
            "check": lambda ans: "162.5" in ans.lower()
        },
        {
            "name": "Amoxicillin Penicillin Allergy Contraindication",
            "chunk_id": "spl_039d2677_amoxicillin_contraindications-c0",
            "drug": "Amoxicillin",
            "sec": "Contraindications",
            "check": lambda ans: "hypersensitivity" in ans.lower() or "penicillin" in ans.lower()
        },
        {
            "name": "Levothyroxine Boxed Warning Obesity",
            "chunk_id": "spl_333642fd_levothyroxine_boxed_warning-c0",
            "drug": "Levothyroxine",
            "sec": "Boxed Warning",
            "check": lambda ans: "obesity" in ans.lower() or "weight" in ans.lower()
        },
        {
            "name": "Warfarin Monitoring Prothrombin / INR",
            "chunk_id": "spl_73b8e5ab_warfarin_dosage_and_administration-c7",
            "drug": "Warfarin",
            "sec": "Dosage & Administration",
            "check": lambda ans: "inr" in ans.lower() or "prothrombin" in ans.lower() or "monitor" in ans.lower()
        }
    ]
    
    print("Testing Generalized Source-Driven Extractor:")
    for tc in test_cases:
        cid = tc["chunk_id"]
        chunk = chunk_map.get(cid)
        if not chunk:
            print(f"FAILED TO FIND CHUNK {cid}")
            continue
        text = chunk["text"]
        clean_lines = clean_label_text(text)
        candidates = extract_source_clauses(clean_lines, tc["drug"], tc["sec"])
        
        grounded_valid = []
        for cand in candidates:
            if tc["check"](cand):
                res = verifier.verify_answer(cand, [chunk], citations=[cid])
                if res.is_grounded:
                    grounded_valid.append(cand)
                    
        print(f"\n[{tc['name']}] (Chunk: {cid})")
        print(f"  Generated {len(candidates)} total source candidates.")
        print(f"  Verified grounded target candidates: {len(grounded_valid)}")
        if grounded_valid:
            print(f"  Top verified answer: {grounded_valid[0][:140]}...")
        else:
            print(f"  WARNING: No grounded target candidate verified!")
            rel = [c for c in candidates if tc["check"](c)][:3]
            for r in rel:
                r_res = verifier.verify_answer(r, [chunk], citations=[cid])
                print(f"    Sample: {r[:80]}... Discrepancies: {r_res.discrepancies}")

if __name__ == "__main__":
    main()
