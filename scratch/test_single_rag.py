import urllib.request
import json
import sys

def test_query(q):
    print("Testing:", q)
    req = urllib.request.Request(
        'http://127.0.0.1:8000/chat',
        data=json.dumps({'query': q}).encode('utf-8'),
        headers={'Content-Type': 'application/json'}
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        res = json.loads(resp.read().decode('utf-8'))
        print("Status:", res.get('grounding_status'))
        print("Answer:", res.get('answer'))
        print("Reason codes:", res.get('grounding_reason_codes'))
        print("Warnings:", res.get('warnings'))

if __name__ == "__main__":
    q = sys.argv[1] if len(sys.argv) > 1 else "What is Metformin commonly used for?"
    test_query(q)
