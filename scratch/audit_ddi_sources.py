import json

rules = json.load(open('data/rules/medication_interactions/medication_interactions.json', encoding='utf-8'))['rules']
spl = json.load(open('data/knowledge_bases/dailymed/dailymed_essential_spl.json', encoding='utf-8'))
spl_by_setid = {item.get('set_id'): item for item in spl if 'set_id' in item}
spl_by_name = {item.get('drug_name', '').lower(): item for item in spl}

print(f"Total local SPL documents: {len(spl)}")
print(f"Total DDI rules: {len(rules)}")

for r in rules:
    print('='*70)
    print(f"Rule: {r['rule_id']} | {r['drug_a']} + {r['drug_b']} | Severity: {r['severity']}")
    setid = r.get('source_url', '').split('setid=')[-1]
    print(f"Rule SetID: {setid}")
    match_setid = spl_by_setid.get(setid)
    if match_setid:
        print(f"Found in local SPL by SetID: {match_setid.get('drug_name')}")
        secs = match_setid.get('sections', {})
        print(f"Sections present: {list(secs.keys())}")
        found_passages = []
        for sec_name, sec_text in secs.items():
            if any(d in sec_text.lower() for d in [r['drug_a'].lower(), r['drug_b'].lower()]):
                found_passages.append((sec_name, sec_text))
        if found_passages:
            for sname, stext in found_passages:
                print(f"\n--- Section '{sname}' snippet ---")
                print(stext[:300].strip())
        else:
            print("No section directly mentions the interacting drug in text!")
    else:
        print(f"SetID {setid} NOT in local SPL.")
        for d in [r['drug_a'], r['drug_b']]:
            if d in spl_by_name:
                print(f"  Note: Drug '{d}' is present in local SPL under SetID: {spl_by_name[d].get('set_id')}")
