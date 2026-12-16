import requests

set_ids = {
    'Metformin': '0ff1ba75-3c86-4baf-a6b1-1bb883839866',
    'Lisinopril': '463308ef-16cb-41d8-8d29-6aae2c5a7b0f',
    'Atorvastatin': '271409d0-5500-4ed0-8730-5a93226a2191',
    'Amlodipine': '3e0fbf93-cc64-4fa5-b586-c2020614c884',
    'Omeprazole': '504b8282-d93f-454f-9f93-84cb8a9105d7',
    'Levothyroxine': '333642fd-93ae-4dc0-9c83-6d6b163c1c74',
    'Losartan': '1b285c10-f468-4d87-b36d-79047f686c58'
}

for drug, sid in set_ids.items():
    url = f"https://dailymed.nlm.nih.gov/dailymed/services/v2/spls/{sid}.xml"
    try:
        r = requests.get(url, timeout=10)
        ct = r.headers.get("Content-Type", "")
        print(f"{drug} ({sid}): HTTP {r.status_code} | Bytes: {len(r.content)} | Content-Type: {ct}")
    except Exception as e:
        print(f"{drug}: Error {e}")
