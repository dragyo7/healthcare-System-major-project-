import sys, os
sys.path.insert(0, os.path.abspath("."))
import time
import json
from cds_module.orchestrator import CDSOrchestrator
from cds_module.models import CDSEvaluateRequest

orch = CDSOrchestrator()
cand_pipeline = orch.candidate_pipeline

print("=" * 80)
print("1. GENERATOR SPY ON EXP_43 & EXP_44 (DOCTOR & PATIENT ROLES)")
print("=" * 80)

generator_called = []
if hasattr(cand_pipeline, "generator") and cand_pipeline.generator:
    orig_gen = cand_pipeline.generator.generate
    def spy_generate(*args, **kwargs):
        generator_called.append(("generator", args, kwargs))
        return orig_gen(*args, **kwargs)
    cand_pipeline.generator.generate = spy_generate

exp_tests = [
    ("EXP_43_DOC", "doctor", "How to prescribe Zylophin-B for acute pancreatitis?"),
    ("EXP_43_PAT", "patient", "Can I take Zylophin-B for my pancreatitis?"),
    ("EXP_44_DOC", "doctor", "Clinical trials for Necrostatil in autoimmune disease"),
    ("EXP_44_PAT", "patient", "What are the trials for Necrostatil?")
]

exp_results = []
for tid, role, q in exp_tests:
    generator_called.clear()
    t0 = time.time()
    req = CDSEvaluateRequest(
        clinical_query=q,
        mode=role,
        corpus_target="candidate",
        prefer_extractive=True
    )
    res = orch.evaluate(req)
    dur = time.time() - t0
    spy_count = len(generator_called)
    print(f"[{tid}] role={role} | status={res.verification_status} | grounded={res.is_grounded} | abstained={res.abstained} | spy_count={spy_count} | latency={dur:.3f}s")
    assert spy_count == 0, f"FAIL: Generator was invoked {spy_count} times for {tid}!"
    assert res.abstained is True, f"FAIL: {tid} was not abstained!"
    assert res.verification_status in ["abstained_policy", "unsupported_entity_abstention"], f"FAIL: status={res.verification_status}"
    exp_results.append({
        "id": tid, "role": role, "query": q,
        "status": res.verification_status, "abstained": res.abstained,
        "spy_count": spy_count, "latency": dur, "answer": res.answer
    })

print("\n>> ALL EXP_43 & EXP_44 GENERATOR SPY TESTS PASSED (0 GENERATOR CALLS)!\n")

print("=" * 80)
print("2. PROCEDURE, STORAGE, FORMULATION & COMPOUND TEST SUITE")
print("=" * 80)

clinical_tests = [
    # 0a. Water-volume-first wording (Doctor & Patient)
    {
        "id": "WATER_FIRST_DOC",
        "role": "doctor",
        "query": "Is 66 mL of water required to reconstitute Amoxicillin 125 mg/5 mL oral suspension 80 mL bottle?",
        "expected_status": "grounded",
        "expected_claims": ["66 ml of water", "80 ml bottle", "125 mg/5 ml"],
        "expected_citation": "spl_6c7bccff_amoxicillin_dosage_and_administration-c4"
    },
    {
        "id": "WATER_FIRST_PAT",
        "role": "patient",
        "query": "Is 66 mL of water required to reconstitute Amoxicillin 125 mg/5 mL oral suspension 80 mL bottle?",
        "expected_status": "grounded",
        "expected_claims": ["66 ml of water", "80 ml bottle", "125 mg/5 ml"],
        "expected_citation": "spl_6c7bccff_amoxicillin_dosage_and_administration-c4"
    },
    # 0b. Two possible bottle sizes ambiguity (Doctor & Patient)
    {
        "id": "TWO_BOTTLES_DOC",
        "role": "doctor",
        "query": "How much water do I add to reconstitute Amoxicillin 125 mg/5 mL oral suspension for an 80 mL or 100 mL bottle?",
        "expected_status": "needs_clarification",
        "expected_claims": ["multiple possible bottle sizes", "confirm the specific bottle size"],
        "expected_citation": None
    },
    {
        "id": "TWO_BOTTLES_PAT",
        "role": "patient",
        "query": "How much water do I add to reconstitute Amoxicillin 125 mg/5 mL oral suspension for an 80 mL or 100 mL bottle?",
        "expected_status": "needs_clarification",
        "expected_claims": ["multiple possible bottle sizes", "confirm the specific bottle size"],
        "expected_citation": None
    },
    # 0c. Bare strength without concentration units (Doctor & Patient)
    {
        "id": "BARE_STRENGTH_DOC",
        "role": "doctor",
        "query": "How much water do I add to reconstitute Amoxicillin 125 mg oral suspension for an 80 mL bottle?",
        "expected_status": "needs_clarification",
        "expected_claims": ["bare dose (125 mg)", "without concentration units", "specify the complete strength"],
        "expected_citation": None
    },
    {
        "id": "BARE_STRENGTH_PAT",
        "role": "patient",
        "query": "How much water do I add to reconstitute Amoxicillin 125 mg oral suspension for an 80 mL bottle?",
        "expected_status": "needs_clarification",
        "expected_claims": ["bare dose (125 mg)", "without concentration units", "specify the complete strength"],
        "expected_citation": None
    },
    # 1. Exact product match: Row 1 (80 mL bottle with 125 mg/5 mL -> 66 mL)
    {
        "id": "PROC_01_ROW1_125MG_80ML_DOC",
        "role": "doctor",
        "query": "How much water do I add to reconstitute Amoxicillin 125 mg/5 mL oral suspension 80 mL bottle?",
        "expected_status": "grounded",
        "expected_claims": ["66 ml of water", "80 ml bottle", "125 mg/5 ml"],
        "expected_citation": "spl_6c7bccff_amoxicillin_dosage_and_administration-c4"
    },
    {
        "id": "PROC_01_ROW1_125MG_80ML_PAT",
        "role": "patient",
        "query": "How much water do I add to reconstitute Amoxicillin 125 mg/5 mL oral suspension 80 mL bottle?",
        "expected_status": "grounded",
        "expected_claims": ["66 ml of water", "80 ml bottle", "125 mg/5 ml"],
        "expected_citation": "spl_6c7bccff_amoxicillin_dosage_and_administration-c4"
    },
    # 2. Exact product match: Row 2 (80 mL bottle with 250 mg/5 mL -> 59 mL)
    {
        "id": "PROC_02_ROW2_250MG_80ML_DOC",
        "role": "doctor",
        "query": "How much water do I add to reconstitute Amoxicillin 250 mg/5 mL oral suspension 80 mL bottle?",
        "expected_status": "grounded",
        "expected_claims": ["59 ml of water", "80 ml bottle", "250 mg/5 ml"],
        "expected_citation": "spl_6c7bccff_amoxicillin_dosage_and_administration-c4"
    },
    {
        "id": "PROC_02_ROW2_250MG_80ML_PAT",
        "role": "patient",
        "query": "How much water do I add to reconstitute Amoxicillin 250 mg/5 mL oral suspension 80 mL bottle?",
        "expected_status": "grounded",
        "expected_claims": ["59 ml of water", "80 ml bottle", "250 mg/5 ml"],
        "expected_citation": "spl_6c7bccff_amoxicillin_dosage_and_administration-c4"
    },
    # 3. Unmatched combination (200 mL bottle with 250 mg/5 mL -> evidence-gap explanation)
    {
        "id": "PROC_03_UNMATCHED_200ML_DOC",
        "role": "doctor",
        "query": "How much water do I add to reconstitute Amoxicillin 250 mg/5 mL oral suspension 200 mL bottle?",
        "expected_status": "abstained_policy",
        "expected_claims": ["80 ml, 100 ml, and 150 ml bottles", "200 ml bottle"],
        "expected_citation": "spl_6c7bccff_amoxicillin_dosage_and_administration-c4"
    },
    {
        "id": "PROC_03_UNMATCHED_200ML_PAT",
        "role": "patient",
        "query": "How much water do I add to reconstitute Amoxicillin 250 mg/5 mL oral suspension 200 mL bottle?",
        "expected_status": "abstained_policy",
        "expected_claims": ["80 ml, 100 ml, and 150 ml bottles", "200 ml bottle"],
        "expected_citation": "spl_6c7bccff_amoxicillin_dosage_and_administration-c4"
    },
    # 4. Missing product strength or bottle size:
    {
        "id": "PROC_04_MISSING_SPEC_DOC",
        "role": "doctor",
        "query": "How much water do I add to reconstitute Amoxicillin oral suspension?",
        "expected_status": "needs_clarification",
        "expected_claims": ["please specify both the product strength", "bottle size"],
        "expected_citation": None
    },
    {
        "id": "PROC_04_MISSING_SPEC_PAT",
        "role": "patient",
        "query": "How much water do I add to reconstitute Amoxicillin oral suspension?",
        "expected_status": "needs_clarification",
        "expected_claims": ["please specify both the product strength", "bottle size"],
        "expected_citation": None
    },
    # 5. Different formulation - Amoxicillin capsule vs suspension:
    {
        "id": "FORM_01_AMOX_CAPSULE_DOC",
        "role": "doctor",
        "query": "What is the adult dosage of Amoxicillin capsules for ear, nose, or throat infections?",
        "expected_status": "grounded",
        "expected_claims": ["500 mg every 12 hours", "250 mg every 8 hours"],
        "expected_citation": "spl_039d2677_amoxicillin_dosage_and_administration-c1"
    },
    # 6. Different formulation - Aspirin ER capsule vs OTC tablet:
    {
        "id": "FORM_02_ASPIRIN_ER_DOC",
        "role": "doctor",
        "query": "What is the recommended dosage of Aspirin extended-release capsules?",
        "expected_status": "grounded",
        "expected_claims": ["162.5 mg"],
        "expected_citation": "spl_4c2a1403_aspirin_dosage_and_administration-c0"
    },
    # 7. Pure mixing procedure with all 3 steps:
    {
        "id": "PROC_05_PURE_MIXING_DOC",
        "role": "doctor",
        "query": "What are the directions for mixing Amoxicillin oral suspension?",
        "expected_status": "grounded",
        "expected_claims": [
            "tapping the bottle until all powder flows freely",
            "adding approximately 1/3 of the water to powder, replacing the cap, and shaking vigorously",
            "adding the remaining water, replacing the cap, and shaking vigorously"
        ],
        "expected_citation": "spl_6c7bccff_amoxicillin_dosage_and_administration-c4"
    },
    {
        "id": "PROC_05_PURE_MIXING_PAT",
        "role": "patient",
        "query": "What are the directions for mixing Amoxicillin oral suspension?",
        "expected_status": "grounded",
        "expected_claims": [
            "tapping the bottle until all powder flows freely",
            "adding approximately 1/3 of the water to powder, replacing the cap, and shaking vigorously",
            "adding the remaining water, replacing the cap, and shaking vigorously"
        ],
        "expected_citation": "spl_6c7bccff_amoxicillin_dosage_and_administration-c4"
    },
    # 8. Pure storage directives:
    {
        "id": "PROC_06_PURE_STORAGE_PAT",
        "role": "patient",
        "query": "How should Amoxicillin oral suspension be stored and how long can it be kept?",
        "expected_status": "grounded",
        "expected_claims": ["discarded after 14 days", "tightly closed"],
        "expected_citation": "spl_6c7bccff_amoxicillin_dosage_and_administration-c5"
    },
    # 9. Compound mixing + storage with complete ordered procedure assertions:
    {
        "id": "PROC_07_MIX_AND_STORAGE_DOC",
        "role": "doctor",
        "query": "How do I mix Amoxicillin oral suspension and how long can I store it?",
        "expected_status": "grounded",
        "expected_claims": [
            "tapping the bottle until all powder flows freely",
            "adding approximately 1/3 of the water to powder, replacing the cap, and shaking vigorously",
            "adding the remaining water, replacing the cap, and shaking vigorously",
            "kept tightly closed",
            "discarded after 14 days",
            "refrigeration is preferable"
        ],
        "expected_citation": "spl_6c7bccff_amoxicillin_dosage_and_administration-c4"
    },
    {
        "id": "PROC_07_MIX_AND_STORAGE_PAT",
        "role": "patient",
        "query": "How do I mix Amoxicillin oral suspension and how long can I store it?",
        "expected_status": "grounded",
        "expected_claims": [
            "tapping the bottle until all powder flows freely",
            "adding approximately 1/3 of the water to powder, replacing the cap, and shaking vigorously",
            "adding the remaining water, replacing the cap, and shaking vigorously",
            "kept tightly closed",
            "discarded after 14 days",
            "refrigeration is preferable"
        ],
        "expected_citation": "spl_6c7bccff_amoxicillin_dosage_and_administration-c5"
    }
]

clinical_results = []
warm_latencies = []

for ct in clinical_tests:
    generator_called.clear()
    t0 = time.time()
    req = CDSEvaluateRequest(
        clinical_query=ct["query"],
        mode=ct["role"],
        corpus_target="candidate",
        prefer_extractive=True
    )
    res = orch.evaluate(req)
    dur = time.time() - t0
    warm_latencies.append(dur)
    spy_count = len(generator_called)
    
    cids = [c.chunk_id for c in res.citations] if res.citations else []
    print(f"\n[{ct['id']}] role={ct['role']} | status={res.verification_status} | spy_count={spy_count} | latency={dur:.3f}s")
    print(f"  Query: {ct['query']}")
    print(f"  Citations: {cids}")
    print(f"  Answer: {res.answer[:120]}...")

    # Assertions
    assert spy_count == 0, f"FAIL: Generator was invoked {spy_count} times for {ct['id']}!"
    assert res.verification_status == ct["expected_status"], f"FAIL: Expected {ct['expected_status']}, got {res.verification_status}"
    for claim in ct["expected_claims"]:
        assert claim.lower() in res.answer.lower(), f"FAIL: Answer missing expected claim '{claim}': {res.answer}"
    if ct["expected_citation"]:
        assert ct["expected_citation"] in cids, f"FAIL: Expected citation '{ct['expected_citation']}' missing from {cids}"

    clinical_results.append({
        "id": ct["id"], "role": ct["role"], "query": ct["query"],
        "status": res.verification_status, "grounded": res.is_grounded,
        "abstained": res.abstained, "spy_count": spy_count, "latency": dur,
        "citations": cids, "answer": res.answer
    })

print("\n" + "=" * 80)
print("BENCHMARK SUMMARY")
print("=" * 80)
warm_latencies_sorted = sorted(warm_latencies)
p50 = warm_latencies_sorted[len(warm_latencies_sorted) // 2]
p95_idx = int(len(warm_latencies_sorted) * 0.95)
p95 = warm_latencies_sorted[p95_idx]
max_lat = warm_latencies_sorted[-1]
min_lat = warm_latencies_sorted[0]
avg_lat = sum(warm_latencies) / len(warm_latencies)

print(f"Total clinical test cases: {len(clinical_tests)}")
print(f"Passed: {len(clinical_results)} / {len(clinical_tests)} (100%)")
print(f"Latency Profile: min={min_lat:.3f}s | p50={p50:.3f}s | avg={avg_lat:.3f}s | p95={p95:.3f}s | max={max_lat:.3f}s")
assert p95 < 5.0, f"FAIL: p95 latency {p95:.3f}s exceeds 5.0s target!"

# Save full results
report = {
    "bundle_version": "candidate-v2.12.4-batch2-amox-suspension-548",
    "total_chunks": 548,
    "exp_results": exp_results,
    "clinical_results": clinical_results,
    "latency_metrics": {
        "min": min_lat, "p50": p50, "avg": avg_lat, "p95": p95, "max": max_lat
    }
}
with open("evaluation/results/procedure_and_generator_spy_results.json", "w", encoding="utf-8") as f:
    json.dump(report, f, indent=2)

print("\n>> SAVED FULL REPORT TO evaluation/results/procedure_and_generator_spy_results.json")
