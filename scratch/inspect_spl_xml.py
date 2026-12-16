import xml.etree.ElementTree as ET
import requests
import re

url = "https://dailymed.nlm.nih.gov/dailymed/services/v2/spls/0ff1ba75-3c86-4baf-a6b1-1bb883839866.xml"
r = requests.get(url, timeout=10)
root = ET.fromstring(r.content)

# Namespace map for HL7 v3
ns = {'hl7': 'urn:hl7-org:v3'}

print("Root tag:", root.tag)

# Find document title
title_elem = root.find('.//hl7:title', ns)
doc_title = title_elem.text if title_elem is not None else "Unknown Title"
print("Document Title:", doc_title)

# Find sections
sections = root.findall('.//hl7:section', ns)
print(f"Total sections found: {len(sections)}")

extracted = []
for sec in sections:
    t = sec.find('hl7:title', ns)
    c = sec.find('hl7:code', ns)
    code_val = c.get('code') if c is not None else None
    disp_name = c.get('displayName') if c is not None else None
    
    # Extract plain text from section (stripping tags)
    sec_text = "".join(sec.itertext()).strip()
    sec_title = t.text.strip() if t is not None and t.text else (disp_name or "Untitled Section")
    
    # Filter to major clinical sections
    if any(k in sec_title.upper() for k in ["INDICATION", "DOSAGE", "CONTRAINDICATION", "WARNING", "BOXED", "ADVERSE", "INTERACTION", "OVERDOSAGE", "CLINICAL PHARMACOLOGY"]):
        clean_text = re.sub(r'\s+', ' ', sec_text)
        print(f"Section: {sec_title} | Code: {code_val} | Text Length: {len(clean_text)} chars")
        extracted.append({
            "title": sec_title,
            "code": code_val,
            "text": clean_text[:200] + "..."
        })
