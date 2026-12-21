import json

rules = json.load(open('data/rules/medication_interactions/medication_interactions.json', encoding='utf-8'))['rules']
spl = json.load(open('data/knowledge_bases/dailymed/dailymed_essential_spl.json', encoding='utf-8'))
spl_by_name = {item['drug_name'].lower(): item for item in spl}
chunks = json.load(open('data/normalized/expanded_production_chunks.json', encoding='utf-8'))

for r in rules:
    print('======================================================================')
    print(f"RULE: {r['rule_id']} | {r['drug_a']} + {r['drug_b']} | Severity: {r['severity']}")
    print(f"Rule Finding: {r['finding']}")
    print(f"Rule Clinical Action: {r['clinical_action']}")
    print(f"Rule Source Doc / Section: {r.get('source_document_id')} / {r.get('source_section')}")
    print(f"Rule URL / SetID: {r.get('source_url')}")
    
    da = r['drug_a'].lower()
    db = r['drug_b'].lower()
    
    matched_spl = False
    for drug in [da, db]:
        if drug in spl_by_name:
            doc = spl_by_name[drug]
            for sname, stext in doc.get('sections', {}).items():
                other = db if drug == da else da
                if other in stext.lower() or ('aspirin' in stext.lower() and other == 'aspirin') or ('nsaid' in stext.lower() and other in ['ibuprofen', 'aspirin']):
                    print(f"\n[SPL: {doc['drug_name']} -> {sname}]:\n\"{stext.strip()}\"")
                    matched_spl = True
    if not matched_spl:
        print("\nNo direct SPL mention in dailymed_essential_spl.json!")

    # Also search production chunks
    found_chunks = []
    for c in chunks:
        t = c.get('text', '')
        if da in t.lower() and db in t.lower():
            found_chunks.append((c.get('chunk_id'), c.get('title'), t))
    if found_chunks:
        print(f"\nMatched {len(found_chunks)} Production Chunks:")
        for cid, title, text in found_chunks[:2]:
            print(f"  Chunk: {cid} ({title})")
            print(f"  Text snippet: {text.strip()[:250]}...")
