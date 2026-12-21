import requests
import re
import xml.etree.ElementTree as ET

url = 'https://dailymed.nlm.nih.gov/dailymed/services/v2/spls/d053fee4-b797-4a82-8865-0b4d08b14990.xml'
res = requests.get(url, timeout=15)
root = ET.fromstring(res.content)
ns = {'hl7': 'urn:hl7-org:v3'}
sections = root.findall('.//hl7:section', ns)

SECTION_MAPPINGS = {
    '34066-1': 'Boxed Warning',
    '34067-9': 'Indications & Usage',
    '34068-7': 'Dosage & Administration',
    '34070-3': 'Contraindications',
    '43685-7': 'Warnings & Precautions',
    '34084-4': 'Adverse Reactions',
    '34073-7': 'Drug Interactions',
    '34088-5': 'Overdosage',
    '34090-1': 'Clinical Pharmacology'
}

canonical_sections = {}
fallback_sections = {}
for sec in sections:
    c = sec.find('hl7:code', ns)
    t = sec.find('hl7:title', ns)
    code = c.get('code') if c is not None else None
    title_text = t.text.strip().upper() if t is not None and t.text else ''
    
    if code in SECTION_MAPPINGS:
        sec_name = SECTION_MAPPINGS[code]
        if sec_name not in canonical_sections:
            canonical_sections[sec_name] = sec
    elif title_text:
        for loinc_code, name in SECTION_MAPPINGS.items():
            if re.search(rf'^(?:\d+\s+)?{re.escape(name.upper())}$', title_text) or title_text == name.upper():
                if name not in fallback_sections:
                    fallback_sections[name] = sec
                break

final_sections_map = {}
for name in SECTION_MAPPINGS.values():
    if name in canonical_sections:
        final_sections_map[name] = canonical_sections[name]
    elif name in fallback_sections:
        final_sections_map[name] = fallback_sections[name]

print('Mapped sections for Simvastatin:')
for name, s in sorted(final_sections_map.items()):
    clean_txt = ' '.join(''.join(s.itertext()).split())
    if name in ['Drug Interactions', 'Contraindications']:
        print(f"\nSection: {name} (length {len(clean_txt.split())} words)")
        words = clean_txt.split()
        idx = 0
        p_idx = 0
        while idx < len(words):
            chunk_words = words[idx:idx + 200]
            p_text = " ".join(chunk_words)
            print(f"  Chunk #{p_idx} ({len(chunk_words)} words): {p_text[:120]}...")
            if "clarithromycin" in p_text.lower():
                print(f"    --> CONTAINS CLARITHROMYCIN! Full chunk:\n{p_text}\n")
            if idx + 200 >= len(words):
                break
            idx += (200 - 25)
            p_idx += 1
