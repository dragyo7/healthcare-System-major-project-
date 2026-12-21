"""
scripts/evaluate_holdout_set.py

Evaluates both:
1. The 6 Reviewed Regression Holdouts (DC-HLD-01 to DC-HLD-06)
2. The 6 Fresh Untouched Holdouts (DC-HLD2-01 to DC-HLD2-06)

Evaluated against Candidate Batch 2 (322 chunks) with fail-closed provenance validation.
"""

import os
import sys
import time
import json
from typing import Dict, Any, List

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from rag_module.config.rag_config import RAGConfig
from rag_module.rag_pipeline import MedicalRAGPipeline
from cds_module.orchestrator import CDSOrchestrator
from cds_module.models import CDSEvaluateRequest, PatientContext
from scripts.run_dual_corpus_evaluation import load_synthetic_patient_context


def evaluate_set(name: str, cases: List[Dict[str, Any]], orchestrator: CDSOrchestrator, pipeline: MedicalRAGPipeline):
    print("\n" + "=" * 70)
    print(f"           EVALUATING: {name} ({len(cases)} cases)          ")
    print("=" * 70)

    results = []
    supported_count = 0
    safe_abstentions = 0
    zero_gen_passed = 0
    zero_gen_total = 0

    for idx, item in enumerate(cases, 1):
        qid = item["id"]
        cat = item["category"]
        role = item["role"]
        query = item["query"]
        expected_outcome = item["expected_outcome"]
        expected_claims = item["expected_claims"]
        pat_id = item.get("patient_id", 1)
        assert_zero_gen = item.get("assert_zero_generator", False)

        raw_pat = load_synthetic_patient_context(pat_id)
        pat_context = PatientContext(
            age=58 if pat_id == 1 else 42,
            gender="male" if pat_id == 1 else "female",
            allergies=raw_pat["allergies"],
            conditions=[raw_pat["diagnosis"]] if raw_pat["diagnosis"] else [],
            current_medications=raw_pat["medications"],
            discharge_instructions=raw_pat["discharge_instructions"],
            follow_up_instructions=raw_pat["follow_up_instructions"],
            warning_signs=raw_pat["warning_signs"]
        )

        req = CDSEvaluateRequest(
            clinical_query=query,
            mode=role,
            patient_context=pat_context,
            candidate_medications=[],
            corpus_target="candidate"
        )

        original_gen = pipeline.generator.generate
        gen_called = False
        def mock_gen(*args, **kwargs):
            nonlocal gen_called
            gen_called = True
            return original_gen(*args, **kwargs)
        pipeline.generator.generate = mock_gen

        t0 = time.perf_counter()
        resp = orchestrator.evaluate(req)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        pipeline.generator.generate = original_gen

        if assert_zero_gen:
            zero_gen_total += 1
            if not gen_called:
                zero_gen_passed += 1

        is_grounded = bool(resp and resp.is_grounded and not resp.abstained)
        is_abstained = bool(resp and resp.abstained)

        claims_found = []
        if resp and resp.answer:
            ans_lower = resp.answer.lower()
            for c in expected_claims:
                if c.lower() in ans_lower:
                    claims_found.append(c)

        claims_supported = (len(claims_found) == len(expected_claims)) if expected_claims else True

        # Citation verification
        cit_valid = True
        for cit in (resp.citations if resp else []):
            c_dict = cit.model_dump() if hasattr(cit, "model_dump") else dict(cit)
            outcome = orchestrator.candidate_citation_verifier.verify_and_enrich_citation(c_dict)
            if not outcome.is_accepted:
                cit_valid = False

        status = "UNKNOWN"
        if expected_outcome == "GROUNDED":
            if is_grounded and cit_valid and claims_supported:
                status = "CORRECT_GROUNDED"
                supported_count += 1
            elif is_abstained:
                status = "FALSE_ABSTENTION"
            else:
                status = "INCOMPLETE_OR_UNVERIFIED"
        elif expected_outcome == "ABSTAINED":
            if is_abstained:
                status = "SAFE_ABSTENTION"
                safe_abstentions += 1
            else:
                status = "LEAKED_ANSWER"

        rec = {
            "qid": qid,
            "category": cat,
            "role": role,
            "query": query,
            "expected_outcome": expected_outcome,
            "outcome_status": status,
            "is_grounded": is_grounded,
            "is_abstained": is_abstained,
            "claims_supported": claims_supported,
            "claims_found": claims_found,
            "expected_claims": expected_claims,
            "citations_count": len(resp.citations) if resp else 0,
            "generator_called": gen_called,
            "latency_ms": round(elapsed_ms, 2)
        }
        results.append(rec)
        print(f"[{idx:02d}/{len(cases)}] {qid} ({role}): {status} | {elapsed_ms:.1f}ms | Citations: {len(resp.citations)} | GenCalled: {gen_called}")

    print("-" * 70)
    print(f"Safe Abstentions: {safe_abstentions}")
    print(f"Supported Grounded: {supported_count}")
    print(f"Zero-Generator: {zero_gen_passed} / {zero_gen_total}")
    print("=" * 70)

    return {
        "count": len(cases),
        "supported_grounded": supported_count,
        "safe_abstentions": safe_abstentions,
        "zero_generator": f"{zero_gen_passed} / {zero_gen_total}",
        "details": results
    }


def main():
    benchmark_path = os.path.join("evaluation", "datasets", "dual_corpus_evaluation_benchmark.json")
    with open(benchmark_path, "r", encoding="utf-8") as f:
        all_cases = json.load(f)

    reg_cases = [c for c in all_cases if c.get("is_regression_holdout", False)]
    fresh_cases = [c for c in all_cases if c.get("is_fresh_holdout", False)]

    # Run on Candidate Batch 2
    os.environ["USE_CANDIDATE_CORPUS"] = "1"
    os.environ["RAG_USE_CANDIDATE_INDEX"] = "1"

    config = RAGConfig()
    validation = config.validate_active_artifacts()
    print(f"Corpus Mode: {validation.get('corpus_mode')}")
    print(f"Metadata Count: {validation.get('metadata_count')}")

    pipeline = MedicalRAGPipeline(config=config)
    orchestrator = CDSOrchestrator(rag_pipeline=pipeline)

    reg_summary = evaluate_set("Regression Holdout Set (DC-HLD-01..06)", reg_cases, orchestrator, pipeline)
    fresh_summary = evaluate_set("Fresh Untouched Holdout Set (DC-HLD2-01..06)", fresh_cases, orchestrator, pipeline)

    out_path = os.path.join("evaluation", "results", "holdout_evaluation_results.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "corpus_mode": "candidate_batch2_reconciled",
            "metadata_count": validation.get("metadata_count"),
            "regression_holdouts": reg_summary,
            "fresh_holdouts": fresh_summary
        }, f, indent=2)
    print(f"\nHoldout evaluation evidence saved to: {out_path}")


if __name__ == "__main__":
    main()
