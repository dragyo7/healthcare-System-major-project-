import requests
import json
import time

url = "http://127.0.0.1:8000/cds/evaluate"
payload = {
    "clinical_query": "मेटफॉर्मिन के उपयोग और संकेत क्या हैं?",
    "language": "hi",
    "mode": "doctor"
}

print("Executing POST /cds/evaluate for Hindi Metformin query...")
t0 = time.time()
res = requests.post(url, json=payload, timeout=90)
elapsed = time.time() - t0

print(f"Status Code: {res.status_code}")
print(f"Elapsed Time: {elapsed:.2f}s")
if res.status_code == 200:
    data = res.json()
    print("--- Detailed Response Fields ---")
    print("Language:", data.get("language"))
    print("Canonical Query:", data.get("canonical_query"))
    print("Verification Status:", data.get("verification_status"))
    print("Is Grounded:", data.get("is_grounded"))
    print("Abstained:", data.get("abstained"))
    print("Abstention Reason:", data.get("abstention_reason"))
    print("Citations Count:", len(data.get("citations", [])))
    for idx, c in enumerate(data.get("citations", [])):
        print(f"  Citation [{idx+1}]: {c.get('source_title')} ({c.get('source_id')})")
    print("Answer:")
    print(data.get("answer"))
else:
    print("Error:", res.text)
