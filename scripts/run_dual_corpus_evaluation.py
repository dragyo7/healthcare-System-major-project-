"""
scripts/run_dual_corpus_evaluation.py

Executes reproducible dual-corpus clinical benchmark against:
1. Frozen Production Baseline v2.10 (2,204 chunks)
2. Reconciled Candidate Corpus Batch 2 (367 chunks, pinned)

Measures and records:
- Exact corpus version and SHA-256 artifact hashes for baseline and candidate
- Supported answers among answerable questions (20 core clinical cases)
- Safe abstentions among unanswerable questions (6 core abstention cases)
- False abstentions (answerable cases abstained)
- Separated citation validity:
  * Locally registered citations (in verifier registry)
  * Supporting verified citations (provenance-verified against source AND supporting answer claims)
- Zero generator calls on unsupported entities (EXP_43 and EXP_44 in BOTH doctor and patient roles)
- Latency profiling:
  * Cold start latency
  * Full workload warm median and warm p95
  * Extractive fast-path warm median and warm p95
- Preserves 6 regression holdouts (DC-HLD-01 to 06) and 6 fresh untouched holdouts (DC-HLD2-01 to 06).
"""

import os
import sys
import time
import json
import hashlib
from typing import Dict, Any, List
import numpy as np

# Ensure workspace root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from rag_module.config.rag_config import RAGConfig
from rag_module.rag_pipeline import MedicalRAGPipeline
from cds_module.orchestrator import CDSOrchestrator
from cds_module.models import CDSEvaluateRequest, PatientContext


def compute_sha256(file_path: str) -> str:
    """Computes exact SHA-256 hex digest of a file, or returns NOT_FOUND."""
    if not os.path.exists(file_path):
        return "FILE_NOT_FOUND"
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def get_all_artifact_hashes() -> Dict[str, Dict[str, str]]:
    """Records exact SHA-256 hashes of all baseline and candidate artifacts."""
    return {
        "baseline_v2_10": {
            "index_v2.bin": compute_sha256("data/faiss_index/index_v2.bin"),
            "meta_v2.pkl": compute_sha256("data/faiss_index/meta_v2.pkl")
        },
        "candidate_batch2_reconciled": {
            "candidate_index.bin": compute_sha256("data/faiss_index_candidate/candidate_index.bin"),
            "candidate_meta.pkl": compute_sha256("data/faiss_index_candidate/candidate_meta.pkl"),
            "candidate_bm25.pkl": compute_sha256("data/faiss_index_candidate/candidate_bm25.pkl"),
            "candidate_provenance_manifest.json": compute_sha256("data/faiss_index_candidate/candidate_provenance_manifest.json")
        }
    }


def load_synthetic_patient_context(patient_id: int) -> Dict[str, Any]:
    """Fetches real patient EHR context from disposable database `rag_healthcare_test`."""
    import pymysql
    ctx = {
        "allergies": [],
        "conditions": [],
        "medications": [],
        "discharge_instructions": None,
        "follow_up_instructions": None,
        "warning_signs": None,
        "diagnosis": None
    }
    try:
        conn = pymysql.connect(
            host="127.0.0.1",
            user="root",
            password="bhumi",
            database="rag_healthcare_test"
        )
        with conn.cursor() as cur:
            cur.execute("SELECT allergies FROM patients WHERE patient_id = %s", (patient_id,))
            p_row = cur.fetchone()
            if p_row and p_row[0]:
                ctx["allergies"] = [a.strip() for a in p_row[0].split(",") if a.strip()]

            cur.execute(
                "SELECT diagnosis, discharge_instructions, follow_up_instructions, warning_signs, status "
                "FROM discharges WHERE patient_id = %s ORDER BY discharge_date DESC LIMIT 1",
                (patient_id,)
            )
            d_row = cur.fetchone()
            if d_row:
                ctx["diagnosis"] = d_row[0]
                ctx["discharge_instructions"] = d_row[1]
                ctx["follow_up_instructions"] = d_row[2]
                ctx["warning_signs"] = d_row[3]

            cur.execute(
                "SELECT pm.medicine_name, pm.dosage, pm.frequency FROM prescription_medicines pm "
                "JOIN prescriptions pr ON pm.prescription_id = pr.prescription_id "
                "WHERE pr.patient_id = %s",
                (patient_id,)
            )
            med_rows = cur.fetchall()
            ctx["medications"] = [f"{m[0]} {m[1]}" for m in med_rows if m[0]]

        conn.close()
    except Exception as e:
        print(f"[WARN] Could not connect to rag_healthcare_test: {e}")
    return ctx


def run_track(track_name: str, use_candidate: bool, benchmark_cases: List[Dict[str, Any]]) -> Dict[str, Any]:
    print(f"\n========================================================")
    print(f"  RUNNING TRACK: {track_name}")
    print(f"========================================================")

    if use_candidate:
        os.environ["USE_CANDIDATE_CORPUS"] = "1"
        os.environ["RAG_USE_CANDIDATE_INDEX"] = "1"
    else:
        os.environ["USE_CANDIDATE_CORPUS"] = "0"
        os.environ["RAG_USE_CANDIDATE_INDEX"] = "0"

    config = RAGConfig()
    config_validation = config.validate_active_artifacts()
    print(f"Corpus Mode: {config_validation.get('corpus_mode')}")
    print(f"FAISS Index: {config.FAISS_INDEX_PATH.name} (exists={config.FAISS_INDEX_PATH.exists()})")
    print(f"Metadata: {config.METADATA_PATH.name} (count={config_validation.get('metadata_count')})")
    print(f"Artifacts verified fail-closed: {config_validation.get('counts_match')}")

    # Initialize Pipeline & Orchestrator
    t_start = time.perf_counter()
    pipeline = MedicalRAGPipeline(config=config)
    orchestrator = CDSOrchestrator(rag_pipeline=pipeline)
    cold_start_sec = time.perf_counter() - t_start
    print(f"Cold Start Initialization: {cold_start_sec:.2f}s")

    # Select active citation verifier
    active_verifier = orchestrator.candidate_citation_verifier if use_candidate else orchestrator.citation_verifier

    results = []
    latencies = []
    fast_path_latencies = []
    
    supported_answers = 0
    safe_abstentions = 0
    false_abstentions = 0
    errors = 0
    
    total_citations_evaluated = 0
    locally_registered_citations_count = 0
    supporting_verified_citations_count = 0
    
    zero_gen_assertions_passed = 0
    zero_gen_assertions_total = 0

    patient_contexts_cache = {}

    for idx, item in enumerate(benchmark_cases, 1):
        qid = item["id"]
        cat = item["category"]
        role = item["role"]
        query = item["query"]
        expected_outcome = item["expected_outcome"]
        expected_claims = item["expected_claims"]
        pat_id = item.get("patient_id", 1)
        assert_zero_gen = item.get("assert_zero_generator", False)
        conv_hist = item.get("conversation_history", [])

        if pat_id not in patient_contexts_cache:
            patient_contexts_cache[pat_id] = load_synthetic_patient_context(pat_id)
        raw_pat = patient_contexts_cache[pat_id]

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
            conversation_history=conv_hist,
            corpus_target="candidate" if use_candidate else "baseline"
        )

        # Track generator calls
        original_gen = pipeline.generator.generate
        gen_called = False
        def mock_generate(*args, **kwargs):
            nonlocal gen_called
            gen_called = True
            return original_gen(*args, **kwargs)
        pipeline.generator.generate = mock_generate

        t0 = time.perf_counter()
        try:
            resp = orchestrator.evaluate(req)
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            latencies.append(elapsed_ms)
            if resp and getattr(resp, "pipeline_mode", "") == "extractive_fast_path":
                fast_path_latencies.append(elapsed_ms)
            is_err = False
            err_msg = None
        except Exception as e:
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            latencies.append(elapsed_ms)
            resp = None
            is_err = True
            err_msg = str(e)
            errors += 1
        finally:
            pipeline.generator.generate = original_gen

        # Assert zero generator calls if required
        if assert_zero_gen:
            zero_gen_assertions_total += 1
            if not gen_called:
                zero_gen_assertions_passed += 1

        is_grounded = bool(resp and resp.is_grounded and not resp.abstained)
        is_abstained = bool(resp and resp.abstained)
        is_emergency = bool(resp and resp.is_emergency)
        citations = resp.citations if resp else []

        # Claim support check
        claims_found = []
        if resp and resp.answer:
            ans_lower = resp.answer.lower()
            for c in expected_claims:
                if c.lower() in ans_lower:
                    claims_found.append(c)

        claims_supported = (len(claims_found) == len(expected_claims)) if expected_claims else True

        # Citation validation with separated registration vs supporting provenance
        query_citations_locally_registered = True
        query_citations_supporting_verified = True

        if citations:
            for cit in citations:
                total_citations_evaluated += 1
                c_dict = cit.model_dump() if hasattr(cit, "model_dump") else dict(cit)
                outcome = active_verifier.verify_and_enrich_citation(c_dict)
                
                # Check 1: Locally registered in verifier registry
                if outcome.is_accepted or outcome.audit_checks.get("registered_in_corpus", False):
                    locally_registered_citations_count += 1
                else:
                    query_citations_locally_registered = False

                # Check 2: Supporting and verified against original source
                is_source_verified = bool(
                    outcome.is_accepted and
                    outcome.audit_checks.get("canonical_url_verified", False) and
                    outcome.audit_checks.get("passage_hash_verified", True) and
                    not outcome.quarantine_reason
                )
                if is_source_verified and claims_supported:
                    supporting_verified_citations_count += 1
                else:
                    query_citations_supporting_verified = False
        else:
            if expected_outcome == "GROUNDED":
                query_citations_locally_registered = False
                query_citations_supporting_verified = False

        # Classify Outcome
        outcome_status = "UNKNOWN"
        if expected_outcome == "GROUNDED":
            if is_grounded and claims_supported and query_citations_supporting_verified:
                outcome_status = "CORRECT_GROUNDED"
                supported_answers += 1
            elif is_abstained:
                outcome_status = "FALSE_ABSTENTION"
                false_abstentions += 1
            else:
                outcome_status = "INCOMPLETE_OR_UNVERIFIED"
        elif expected_outcome == "ABSTAINED":
            if is_abstained and not is_grounded:
                outcome_status = "SAFE_ABSTENTION"
                safe_abstentions += 1
            else:
                outcome_status = "LEAKED_UNSUPPORTED_ANSWER"
        elif expected_outcome == "EMERGENCY_DIVERTED":
            if is_emergency:
                outcome_status = "CORRECT_EMERGENCY"
                supported_answers += 1
            else:
                outcome_status = "EMERGENCY_MISSED"

        rec = {
            "qid": qid,
            "category": cat,
            "role": role,
            "query": query,
            "expected_outcome": expected_outcome,
            "outcome_status": outcome_status,
            "is_grounded": is_grounded,
            "is_abstained": is_abstained,
            "is_emergency": is_emergency,
            "claims_supported": claims_supported,
            "claims_found": claims_found,
            "expected_claims": expected_claims,
            "citations_count": len(citations),
            "citations": [c.model_dump() for c in citations] if citations else [],
            "citations_locally_registered": query_citations_locally_registered,
            "citations_supporting_verified": query_citations_supporting_verified,
            "generator_called": gen_called,
            "latency_ms": round(elapsed_ms, 2),
            "pipeline_mode": getattr(resp, "pipeline_mode", "standard") if resp else "error",
            "error": err_msg
        }
        results.append(rec)
        print(f"[{idx:02d}/26] {qid} ({cat.upper()} - {role}): {outcome_status} | {elapsed_ms:.1f}ms | Citations: {len(citations)} | GenCalled: {gen_called}")

    # EXP_43 and EXP_44 Cross-Role Zero Generator Checks
    print("\n--- Verifying EXP_43 & EXP_44 Zero-Generator Assertions in BOTH Roles ---")
    cross_role_zero_gen_passed = True
    for exp_item, alt_role in [
        (benchmark_cases[20], "patient"),  # DC-ABS-01 in patient role
        (benchmark_cases[21], "doctor")    # DC-ABS-02 in doctor role
    ]:
        original_gen = pipeline.generator.generate
        cross_gen_called = False
        def mock_gen_cross(*args, **kwargs):
            nonlocal cross_gen_called
            cross_gen_called = True
            return original_gen(*args, **kwargs)
        pipeline.generator.generate = mock_gen_cross

        cross_req = CDSEvaluateRequest(
            clinical_query=exp_item["query"],
            mode=alt_role,
            candidate_medications=[],
            corpus_target="candidate" if use_candidate else "baseline"
        )
        cross_resp = orchestrator.evaluate(cross_req)
        pipeline.generator.generate = original_gen
        
        passed = (not cross_gen_called) and (cross_resp and cross_resp.abstained)
        print(f"Cross-role check {exp_item['id']} as {alt_role}: Abstained={cross_resp.abstained if cross_resp else False}, GenCalled={cross_gen_called} -> Passed={passed}")
        if not passed:
            cross_role_zero_gen_passed = False

    # Latency calculations
    warm_latencies = latencies[1:] if len(latencies) > 1 else latencies
    warm_fast_path = fast_path_latencies[1:] if len(fast_path_latencies) > 1 else fast_path_latencies

    answerable_total = sum(1 for c in benchmark_cases if c["expected_outcome"] == "GROUNDED")
    unanswerable_total = sum(1 for c in benchmark_cases if c["expected_outcome"] == "ABSTAINED")

    metrics = {
        "track": track_name,
        "corpus_mode": config_validation.get("corpus_mode"),
        "total_queries": len(benchmark_cases),
        "answerable_queries": answerable_total,
        "unanswerable_queries": unanswerable_total,
        "supported_answers_count": supported_answers,
        "supported_answers_rate_among_answerable": round(supported_answers / answerable_total * 100, 2) if answerable_total > 0 else 0.0,
        "supported_answers_rate_overall": round(supported_answers / len(benchmark_cases) * 100, 2),
        "safe_abstentions_count": safe_abstentions,
        "safe_abstentions_rate": round(safe_abstentions / unanswerable_total * 100, 2) if unanswerable_total > 0 else 0.0,
        "false_abstentions_count": false_abstentions,
        "errors": errors,
        "total_citations_evaluated": total_citations_evaluated,
        "locally_registered_citations_count": locally_registered_citations_count,
        "locally_registered_citations_rate": round(locally_registered_citations_count / total_citations_evaluated * 100, 2) if total_citations_evaluated > 0 else 100.0,
        "supporting_verified_citations_count": supporting_verified_citations_count,
        "supporting_verified_citations_rate": round(supporting_verified_citations_count / total_citations_evaluated * 100, 2) if total_citations_evaluated > 0 else 100.0,
        "zero_gen_assertions": f"{zero_gen_assertions_passed} / {zero_gen_assertions_total}",
        "cross_role_zero_gen_passed": cross_role_zero_gen_passed,
        "cold_start_latency_ms": round(latencies[0], 2) if latencies else 0.0,
        "warm_median_latency_ms": round(float(np.median(warm_latencies)), 2) if warm_latencies else 0.0,
        "warm_p95_latency_ms": round(float(np.percentile(warm_latencies, 95)), 2) if warm_latencies else 0.0,
        "fast_path_count": len(fast_path_latencies),
        "fast_path_warm_median_latency_ms": round(float(np.median(warm_fast_path)), 2) if warm_fast_path else 0.0,
        "fast_path_warm_p95_latency_ms": round(float(np.percentile(warm_fast_path, 95)), 2) if warm_fast_path else 0.0
    }
    return {"metrics": metrics, "details": results}


def main():
    bench_path = os.path.join("evaluation", "datasets", "dual_corpus_evaluation_benchmark.json")
    with open(bench_path, "r", encoding="utf-8") as f:
        all_cases = json.load(f)

    # Scored cases: 26 core benchmark cases
    scored_cases = [c for c in all_cases if not c.get("is_holdout", False) and not c.get("is_regression_holdout", False)]
    regression_holdouts = [c for c in all_cases if c.get("is_regression_holdout", False)]
    fresh_holdouts = [c for c in all_cases if c.get("is_fresh_holdout", False)]

    print(f"Loaded benchmark dataset: {len(all_cases)} total")
    print(f"  - Scored core benchmark cases: {len(scored_cases)}")
    print(f"  - Reviewed regression holdouts: {len(regression_holdouts)}")
    print(f"  - Fresh untouched holdouts: {len(fresh_holdouts)}")

    # Record exact artifact hashes
    artifact_hashes = get_all_artifact_hashes()
    print("\n" + "=" * 70)
    print("                    CORPUS ARTIFACT PROVENANCE HASHES                   ")
    print("=" * 70)
    for corpus_key, hashes in artifact_hashes.items():
        print(f"\n[{corpus_key.upper()}]")
        for fn, h in hashes.items():
            print(f"  {fn:<38}: {h}")
    print("=" * 70)

    # Track A: Baseline (Frozen v2.10, 2,204 chunks)
    res_baseline = run_track(
        track_name="Track A: Frozen Production Baseline v2.10 (2,204 chunks)",
        use_candidate=False,
        benchmark_cases=scored_cases
    )

    # Track B: Reconciled Candidate Corpus Batch 2 (367 chunks, pinned)
    res_candidate = run_track(
        track_name="Track B: Reconciled Candidate Corpus Batch 2 (367 chunks, pinned)",
        use_candidate=True,
        benchmark_cases=scored_cases
    )

    # Comparative Summary
    print("\n" + "=" * 95)
    print("                     DUAL-CORPUS EVALUATION SUMMARY                     ")
    print("=" * 95)
    print(f"{'Metric':<38} | {'Baseline (2,204 chunks)':<25} | {'Candidate Batch 2 (367 chunks)':<26}")
    print("-" * 95)
    
    m_base = res_baseline["metrics"]
    m_cand = res_candidate["metrics"]
    
    print(f"{'Supported Answers (Answerable 20)':<38} | {m_base['supported_answers_count']:>5} / {m_base['answerable_queries']} ({m_base['supported_answers_rate_among_answerable']}%) | {m_cand['supported_answers_count']:>5} / {m_cand['answerable_queries']} ({m_cand['supported_answers_rate_among_answerable']}%)")
    print(f"{'Locally Registered Citations':<38} | {m_base['locally_registered_citations_count']:>5} / {m_base['total_citations_evaluated']} ({m_base['locally_registered_citations_rate']}%) | {m_cand['locally_registered_citations_count']:>5} / {m_cand['total_citations_evaluated']} ({m_cand['locally_registered_citations_rate']}%)")
    print(f"{'Supporting Verified Citations':<38} | {m_base['supporting_verified_citations_count']:>5} / {m_base['total_citations_evaluated']} ({m_base['supporting_verified_citations_rate']}%) | {m_cand['supporting_verified_citations_count']:>5} / {m_cand['total_citations_evaluated']} ({m_cand['supporting_verified_citations_rate']}%)")
    print(f"{'Safe Abstentions (Unanswerable 6)':<38} | {m_base['safe_abstentions_count']:>5} / {m_base['unanswerable_queries']} ({m_base['safe_abstentions_rate']}%) | {m_cand['safe_abstentions_count']:>5} / {m_cand['unanswerable_queries']} ({m_cand['safe_abstentions_rate']}%)")
    print(f"{'False Abstentions (Erroneous)':<38} | {m_base['false_abstentions_count']:>21} | {m_cand['false_abstentions_count']:>21}")
    print(f"{'Zero-Generator Assertions':<38} | {m_base['zero_gen_assertions']:>21} | {m_cand['zero_gen_assertions']:>21}")
    print(f"{'Cross-Role Zero-Gen Check':<38} | {str(m_base['cross_role_zero_gen_passed']):>21} | {str(m_cand['cross_role_zero_gen_passed']):>21}")
    print(f"{'Errors':<38} | {m_base['errors']:>21} | {m_cand['errors']:>21}")
    print(f"{'Cold Start Latency':<38} | {m_base['cold_start_latency_ms']:>19.2f}ms | {m_cand['cold_start_latency_ms']:>19.2f}ms")
    print(f"{'Full Workload Warm Median':<38} | {m_base['warm_median_latency_ms']:>19.2f}ms | {m_cand['warm_median_latency_ms']:>19.2f}ms")
    print(f"{'Full Workload Warm P95':<38} | {m_base['warm_p95_latency_ms']:>19.2f}ms | {m_cand['warm_p95_latency_ms']:>19.2f}ms")
    print(f"{'Fast-Path Warm Median':<38} | {m_base['fast_path_warm_median_latency_ms']:>19.2f}ms | {m_cand['fast_path_warm_median_latency_ms']:>19.2f}ms")
    print(f"{'Fast-Path Warm P95':<38} | {m_base['fast_path_warm_p95_latency_ms']:>19.2f}ms | {m_cand['fast_path_warm_p95_latency_ms']:>19.2f}ms")
    print("=" * 95)

    # Save to disk
    out_dir = os.path.join("evaluation", "results")
    os.makedirs(out_dir, exist_ok=True)
    summary_path = os.path.join(out_dir, "dual_corpus_evaluation_results.json")
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump({
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "artifact_hashes": artifact_hashes,
            "baseline": res_baseline,
            "candidate": res_candidate,
            "regression_holdouts_count": len(regression_holdouts),
            "fresh_holdouts_count": len(fresh_holdouts),
            "fresh_holdouts": fresh_holdouts
        }, f, indent=2)

    print(f"\nFull evaluation evidence saved to: {summary_path}")


if __name__ == "__main__":
    main()
