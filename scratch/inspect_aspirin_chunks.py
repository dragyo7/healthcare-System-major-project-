import json
import re

with open('data/faiss_index_candidate/candidate_chunks.json', 'r', encoding='utf-8') as f:
    chunks = json.load(f)

aspirin_chunks = [c for c in chunks if 'aspirin' in c['drug_name'].lower()]
print(f"Total Aspirin Chunks: {len(aspirin_chunks)}")
for c in aspirin_chunks:
    print(f"\nID: {c['chunk_id']}")
    print(f"Title: {c['title']}")
    print(f"Formulation: {c.get('formulation')}")
    print(f"Section: {c.get('section')}")
    print(f"Text Preview: {c['text'][:180]}...")
