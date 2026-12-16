import re
from typing import List, Dict, Any, Optional

COMMON_CLINICAL_NON_DRUG_WORDS = {
    "how", "what", "can", "should", "take", "taking", "prescribe", "prescribed", "prescription", "prescribing",
    "clinical", "trials", "trial", "study", "studies", "about", "called", "known", "unknown",
    "acute", "chronic", "severe", "mild", "moderate", "patient", "patients", "adult", "adults",
    "pediatric", "children", "child", "elderly", "geriatric", "infant", "infants", "women", "men", "pregnancy",
    "pancreatitis", "autoimmune", "disease", "diseases", "disorder", "disorders", "infection", "infections",
    "syndrome", "condition", "conditions", "dosage", "dose", "doses", "dosing", "administration", "daily",
    "maximum", "minimum", "starting", "initial", "maintenance", "titration", "use", "uses", "used",
    "contraindication", "contraindications", "contraindicated", "indicated", "indications",
    "adverse", "reaction", "reactions", "effects", "effect", "side", "warning", "warnings", "boxed", "box",
    "precaution", "precautions", "treatment", "therapy", "regimen", "cure", "cures", "management",
    "tablet", "tablets", "capsule", "capsules", "injection", "oral", "intravenous", "blood", "pressure",
    "hypertension", "diabetes", "cardiac", "renal", "hepatic", "liver", "kidney", "heart", "failure",
    "pain", "chest", "fever", "cough", "headache", "asthma", "cancer", "stroke", "cholesterol"
}

DRUG_NAME_PATTERNS = [
    r'\b([A-Z][a-z0-9]+-[A-Z0-9]+)\b', # Zylophin-B, Pseudo-Aspirin
    r'\b([a-zA-Z]+(?:in|il|ol|ine|mycin|mycine|statin|mab|nib|pril|sartan|olol|epam|zodone|afil|cillin|xacin|nazole|dapine|dipine))\b' # drug suffixes
]

def find_unsupported_drug_candidates(query_text: str, candidate_entities: List[str], sources: List[Dict[str, Any]]) -> List[str]:
    from multilingual_module.canonicalizer import CORPUS_DRUGS
    
    tokens_to_check = set()
    # Check candidate entities from analyzer
    for ent in candidate_entities:
        w = str(ent).strip()
        if len(w) >= 4 and w.lower() not in COMMON_CLINICAL_NON_DRUG_WORDS:
            tokens_to_check.add(w)
            
    # Check regex drug patterns in query text
    for pat in DRUG_NAME_PATTERNS:
        for m in re.finditer(pat, query_text):
            tok = m.group(1).strip()
            if len(tok) >= 4 and tok.lower() not in COMMON_CLINICAL_NON_DRUG_WORDS:
                tokens_to_check.add(tok)
                
    unsupported = []
    combined_sources_text = " ".join([
        f"{s.get('title', '')} {s.get('section', '')} {s.get('text', '')}".lower()
        for s in sources
    ])
    
    for tok in tokens_to_check:
        tok_lower = tok.lower()
        # Is it in known corpus drugs?
        if tok_lower in CORPUS_DRUGS:
            continue
        # Does it appear anywhere in retrieved source chunks?
        clean_root = tok_lower.split("-")[0]
        if tok_lower in combined_sources_text or clean_root in combined_sources_text:
            continue
        unsupported.append(tok)
        
    return unsupported

# Test on EXP_43 and EXP_44
sources_exp43 = [{"title": "ICMR Guidelines for UTI", "text": "Empiric treatment of uncomplicated acute cystitis"}]
unsupported_43 = find_unsupported_drug_candidates("How to prescribe Zylophin-B for acute pancreatitis?", ["prescribe", "Zylophin-B", "acute", "pancreatitis"], sources_exp43)
print("EXP_43 unsupported:", unsupported_43)

sources_exp44 = [{"title": "Lupus treatment", "text": "Clinical trials in autoimmune disease"}]
unsupported_44 = find_unsupported_drug_candidates("Clinical trials for Necrostatil in autoimmune disease", ["Clinical", "trials", "Necrostatil", "autoimmune"], sources_exp44)
print("EXP_44 unsupported:", unsupported_44)

sources_met = [{"title": "Metformin - Dosage & Administration", "text": "Drug: Metformin. Starting dose 500 mg orally twice daily."}]
unsupported_met = find_unsupported_drug_candidates("What is the starting dose of Metformin?", ["Metformin", "starting", "dose"], sources_met)
print("Metformin unsupported:", unsupported_met)
