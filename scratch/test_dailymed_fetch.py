import requests
import json

drugs = ['metformin', 'lisinopril', 'atorvastatin', 'amlodipine', 'omeprazole', 'levothyroxine', 'losartan']

for drug in drugs:
    url = f"https://dailymed.nlm.nih.gov/dailymed/services/v2/spls.json?drug_name={drug}&pagesize=3"
    try:
        r = requests.get(url, timeout=10)
        data = r.json()
        results = data.get('data', [])
        total = data.get('metadata', {}).get('total_records', 0)
        print(f"=== {drug.upper()} (Total Records: {total}) ===")
        for i, item in enumerate(results[:2]):
            print(f"  [{i+1}] Title: {item.get('title')}")
            print(f"      SetID: {item.get('setid')}")
            print(f"      Published: {item.get('published_date')}")
    except Exception as e:
        print(f"{drug}: Error: {e}")
