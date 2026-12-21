import requests
import xml.etree.ElementTree as ET
import re
from rag_module.safety.grounding_verifier import AnswerGroundingVerifier

url = 'https://dailymed.nlm.nih.gov/dailymed/services/v2/spls/119de26f-cce5-401c-81fa-775ebebf6c6f.xml'
res = requests.get(url, timeout=15)
root = ET.fromstring(res.content)
ns = {'hl7': 'urn:hl7-org:v3'}

sec_text = ""
for s in root.findall('.//hl7:section', ns):
    c = s.find('hl7:code', ns)
    if c is not None and c.get('code') == '34071-1':
        sec_text = re.sub(r'\s+', ' ', ''.join(s.itertext())).strip()
        break

print("Extracted warnings section text length:", len(sec_text))

eval_chunk = {
    "chunk_id": "spl_119de26f_aspirin_warnings_and_precautions-c0",
    "text": f"Aspirin (OTC Oral Tablet) - Warnings & Precautions: {sec_text}",
    "section": "Warnings & Precautions",
    "drug_name": "Aspirin"
}

verifier = AnswerGroundingVerifier()

test_answers = [
    # Verbatim or near-verbatim sentences from chunk
    "Aspirin warning: Children and teenagers who have or are recovering from chicken pox or flu-like symptoms should not use this product.",
    "Children and teenagers who have or are recovering from chicken pox or flu-like symptoms should not use this product because of the risk of Reye's syndrome.",
    "According to the FDA warning, children and teenagers who have or are recovering from chicken pox or flu-like symptoms should not use this product.",
    "Aspirin is not recommended for children and teenagers recovering from chicken pox or flu-like symptoms due to the risk of Reye's syndrome.",
    "When using this product, if changes in behavior with nausea and vomiting occur, consult a doctor because these symptoms could be an early sign of Reye's syndrome, a rare but serious illness.",
    "Aspirin Warnings: Children and teenagers who have or are recovering from chicken pox or flu-like symptoms should not use this product. When using this product, if changes in behavior with nausea and vomiting occur, consult a doctor because these symptoms could be an early sign of Reye's syndrome, a rare but serious illness."
]

for ans in test_answers:
    vres = verifier.verify_answer(ans, [eval_chunk])
    print(f"\n--- Answer: {ans[:70]}... ---")
    print(f"is_grounded: {vres.is_grounded}, grounded: {vres.grounded_claim_count}/{vres.total_claim_count}")
    if not vres.is_grounded:
        print("Failed claims:", vres.failed_claims)
        print("Discrepancies:", vres.discrepancies)
