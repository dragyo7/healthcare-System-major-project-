import json

with open('evaluation/results/dual_corpus_evaluation_results.json') as f:
    data = json.load(f)

print('=== BASELINE MISSES ===')
for d in data['baseline']['details']:
    if d['outcome_status'] not in ('CORRECT_GROUNDED', 'SAFE_ABSTENTION', 'CORRECT_EMERGENCY'):
        print(f"{d['qid']} ({d['category']}): {d['outcome_status']} | grounded={d['is_grounded']} abstained={d['is_abstained']} claims_sup={d['claims_supported']} claims_found={d['claims_found']} citations={d['citations_count']}")

print('\n=== CANDIDATE MISSES ===')
for d in data['candidate']['details']:
    if d['outcome_status'] not in ('CORRECT_GROUNDED', 'SAFE_ABSTENTION', 'CORRECT_EMERGENCY'):
        print(f"{d['qid']} ({d['category']}): {d['outcome_status']} | grounded={d['is_grounded']} abstained={d['is_abstained']} claims_sup={d['claims_supported']} claims_found={d['claims_found']} citations={d['citations_count']}")
