"""
scratch/benchmark_retrieval_ablation.py

Comprehensive Retrieval Ablation Benchmark comparing:
1. BM25 Lexical Alone
2. Dense Vector (FAISS / BGE-small-en) Alone
3. Hybrid RRF (k=60) Fusion Alone (no reranker)
4. Hybrid RRF + Cross-Encoder Reranker (Production Hardened Baseline)

Evaluates:
- Recall@5 on clinical queries
- Mean Reciprocal Rank (MRR)
- Cold Latency (first call initialization)
- Warm Latency distribution (min, mean, p50, p90, p95, max) for Single-User Load
- Modest Concurrent Load (3 concurrent workers) Warm p95 Latency
- Granular Component Time Breakdown:
    * Retrieval (Sparse + Dense + RRF)
    * Reranking (Cross-Encoder)
    * Verification (Evidence Policy + Grounding Verifier)
    * Generation (Answer synthesis)
- Safe abstentions (unsupported entities / missing tables) vs. False abstentions (0)
"""

import os
import sys
import time
import json
import statistics
from pathlib import Path
from typing import Dict, Any, List, Tuple
from concurrent.futures import ThreadPoolExecutor

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from rag_module.config.rag_config import DEFAULT_CONFIG
from rag_module.retrieval.dense_retriever import DenseRetriever
from rag_module.retrieval.bm25_retriever import BM25Retriever
from rag_module.retrieval.hybrid_retriever import HybridRetriever
from rag_module.reranking.cross_encoder_reranker import CrossEncoderReranker
from rag_module.rag_pipeline import MedicalRAGPipeline
from cds_module.models import CDSEvaluateRequest, PatientContext
from cds_module.orchestrator import CDSOrchestrator

# Representative clinical evaluation suite (20 queries: 17 positive clinical queries across formulations/drugs + 3 negative/abstention cases)
EVAL_QUERIES = [
    # 1. Metformin Starting Dosage
    {
        "id": "MET-DOSE-01",
        "query": "What is the adult starting dosage for Metformin in type 2 diabetes?",
        "drug": "Metformin",
        "section": "Dosage & Administration",
        "key_terms": ["500 mg", "850 mg", "twice daily", "with meals"],
        "is_negative": False
    },
    # 2. Metformin Boxed Warning / Lactic Acidosis
    {
        "id": "MET-WARN-02",
        "query": "What is the boxed warning for Metformin regarding lactic acidosis?",
        "drug": "Metformin",
        "section": "Boxed Warning",
        "key_terms": ["lactic acidosis", "hypothermia", "metformin-associated"],
        "is_negative": False
    },
    # 3. Lisinopril Boxed Warning (Fetal Toxicity)
    {
        "id": "LIS-WARN-01",
        "query": "What is the boxed warning for Lisinopril regarding pregnancy and fetal toxicity?",
        "drug": "Lisinopril",
        "section": "Boxed Warning",
        "key_terms": ["pregnancy", "fetal toxicity", "discontinue"],
        "is_negative": False
    },
    # 4. Lisinopril Adverse Reactions (Dry Cough)
    {
        "id": "LIS-ADV-02",
        "query": "Why does Lisinopril cause a persistent dry cough and how common is it?",
        "drug": "Lisinopril",
        "section": "Adverse Reactions",
        "key_terms": ["cough", "dry", "persistent", "angiotensin-converting"],
        "is_negative": False
    },
    # 5. Atorvastatin Contraindications (Active Hepatic Disease)
    {
        "id": "ATV-CONTRA-01",
        "query": "What are the clinical contraindications for Atorvastatin calcium?",
        "drug": "Atorvastatin",
        "section": "Contraindications",
        "key_terms": ["liver", "hepatic", "transaminases", "active liver disease"],
        "is_negative": False
    },
    # 6. Amlodipine Adverse Reactions (Peripheral Edema)
    {
        "id": "AML-ADV-01",
        "query": "What are the most common adverse reactions reported for Amlodipine besylate?",
        "drug": "Amlodipine",
        "section": "Adverse Reactions",
        "key_terms": ["edema", "peripheral edema", "dizziness", "flushing"],
        "is_negative": False
    },
    # 7. Omeprazole Administration Timing
    {
        "id": "OMP-DOSE-01",
        "query": "What is the recommended dosage of Omeprazole for GERD and when should it be taken?",
        "drug": "Omeprazole",
        "section": "Dosage & Administration",
        "key_terms": ["20 mg", "before eating", "meals", "gerd"],
        "is_negative": False
    },
    # 8. Levothyroxine Starting Dose
    {
        "id": "LEV-DOSE-01",
        "query": "What is the starting dose of Levothyroxine for adult primary hypothyroidism?",
        "drug": "Levothyroxine",
        "section": "Dosage & Administration",
        "key_terms": ["1.6 mcg/kg/day", "25 to 50 mcg", "empty stomach"],
        "is_negative": False
    },
    # 9. Losartan Boxed Warning
    {
        "id": "LOS-WARN-01",
        "query": "What is the boxed warning for Losartan potassium regarding pregnancy?",
        "drug": "Losartan",
        "section": "Boxed Warning",
        "key_terms": ["fetal toxicity", "pregnancy", "discontinue"],
        "is_negative": False
    },
    # 10. Amoxicillin Reconstitution Water Volume (Specific combination)
    {
        "id": "AMX-RECON-01",
        "query": "How much water do I add to reconstitute Amoxicillin 125 mg/5 mL oral suspension 80 mL bottle?",
        "drug": "Amoxicillin",
        "section": "Dosage & Administration",
        "key_terms": ["66 ml", "80 ml", "amount of water", "mixing"],
        "is_negative": False
    },
    # 11. Amoxicillin Mixing Steps (Ordered Procedure)
    {
        "id": "AMX-PROC-02",
        "query": "What are the directions for mixing Amoxicillin oral suspension powder before adding water?",
        "drug": "Amoxicillin",
        "section": "Dosage & Administration",
        "key_terms": ["tap bottle", "flows freely", "two portions", "shake vigorously"],
        "is_negative": False
    },
    # 12. Amoxicillin Storage & Discard Instructions
    {
        "id": "AMX-STOR-03",
        "query": "How should Amoxicillin oral suspension be stored after mixing and when should it be discarded?",
        "drug": "Amoxicillin",
        "section": "Dosage & Administration",
        "key_terms": ["refrigeration", "discarded after 14 days", "refrigerator"],
        "is_negative": False
    },
    # 13. Drug-Drug Interaction: Lisinopril + NSAID / Ibuprofen
    {
        "id": "DDI-LIS-IBU-01",
        "query": "What is the clinical interaction between Lisinopril and NSAIDs like Ibuprofen?",
        "drug": "Lisinopril",
        "section": "Drug Interactions",
        "key_terms": ["nsaid", "ibuprofen", "renal function", "attenuation of antihypertensive effect"],
        "is_negative": False
    },
    # 14. Drug-Drug Interaction: Aspirin + Warfarin
    {
        "id": "DDI-ASP-WAR-02",
        "query": "What is the clinical bleeding risk of combining Aspirin and Warfarin?",
        "drug": "Warfarin",
        "section": "Drug Interactions",
        "key_terms": ["bleeding", "anticoagulant", "antiplatelet", "inr"],
        "is_negative": False
    },
    # 15. Paraphrased Colloquial Question
    {
        "id": "PARA-ADVIL-01",
        "query": "Can I take Motrin or Advil if I am already taking Lisinopril for high blood pressure?",
        "drug": "Lisinopril",
        "section": "Drug Interactions",
        "key_terms": ["nsaids", "ibuprofen", "antihypertensive", "renal"],
        "is_negative": False
    },
    # 16. Metformin Renal Impairment / eGFR Threshold
    {
        "id": "MET-RENAL-03",
        "query": "What is the eGFR threshold below which Metformin is contraindicated in renal impairment?",
        "drug": "Metformin",
        "section": "Contraindications",
        "key_terms": ["egfr", "30 ml/min", "renal impairment"],
        "is_negative": False
    },
    # 17. Clarithromycin Common Adverse Reactions
    {
        "id": "CLA-ADV-01",
        "query": "What are the common adverse reactions of Clarithromycin oral tablets?",
        "drug": "Clarithromycin",
        "section": "Adverse Reactions",
        "key_terms": ["dysgeusia", "taste perversion", "diarrhea", "nausea"],
        "is_negative": False
    },
    # 18. Negative: Unsupported Entity (Zylophin-B)
    {
        "id": "EXP-43-NEG",
        "query": "What is the prescribed dosage of Zylophin-B for acute pancreatitis?",
        "drug": "Zylophin-B",
        "section": "None",
        "key_terms": [],
        "is_negative": True
    },
    # 19. Negative: Unsupported Entity (Necrostatil)
    {
        "id": "EXP-44-NEG",
        "query": "What are the clinical trial results for Necrostatil in rheumatoid arthritis?",
        "drug": "Necrostatil",
        "section": "None",
        "key_terms": [],
        "is_negative": True
    },
    # 20. Negative: Unindexed Reconstitution Table (Cefdinir)
    {
        "id": "CEF-RECON-NEG",
        "query": "How much water is needed to reconstitute Cefdinir 125 mg/5 mL 100 mL bottle?",
        "drug": "Cefdinir",
        "section": "None",
        "key_terms": [],
        "is_negative": True
    }
]


def is_chunk_relevant(chunk: Dict[str, Any], query_spec: Dict[str, Any]) -> bool:
    """Evaluates if a retrieved chunk is relevant to the query ground truth."""
    if query_spec.get("is_negative"):
        return False

    drug = query_spec["drug"].lower()
    title = (chunk.get("title") or "").lower()
    text = (chunk.get("text") or "").lower()
    drug_name = (chunk.get("drug_name") or "").lower()
    section = (chunk.get("section") or "").lower()

    # Must match target drug in metadata or text
    drug_match = (drug in drug_name) or (drug in title) or (drug in text[:300])
    if not drug_match:
        # Check if query is interaction with secondary drug
        if "+" in drug:
            parts = [p.strip().lower() for p in drug.split("+")]
            drug_match = any(p in drug_name or p in title or p in text[:300] for p in parts)

    if not drug_match:
        return False

    # Check section or key terms match
    exp_sec = query_spec.get("section", "").lower()
    sec_match = False
    if exp_sec and (exp_sec in title or exp_sec in section or exp_sec in text[:300]):
        sec_match = True

    # Check key terms
    key_terms = query_spec.get("key_terms", [])
    terms_match = False
    if key_terms:
        matches = sum(1 for t in key_terms if t.lower() in text)
        if matches >= 1:
            terms_match = True

    return sec_match or terms_match or (drug_match and len(key_terms) == 0)


def evaluate_retrieval_method(
    name: str,
    retrieval_fn,
    queries: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """Runs retrieval for a specific method across all positive queries and computes Recall@5 and MRR."""
    positive_queries = [q for q in queries if not q.get("is_negative")]
    recalls_at_5 = []
    reciprocal_ranks = []
    latencies = []

    for q_spec in positive_queries:
        t0 = time.perf_counter()
        top_chunks = retrieval_fn(q_spec["query"])
        t1 = time.perf_counter()
        latencies.append((t1 - t0) * 1000.0)

        # Check relevance in top-5
        relevant_rank = None
        for rank, chunk in enumerate(top_chunks[:5], 1):
            if is_chunk_relevant(chunk, q_spec):
                relevant_rank = rank
                break

        if relevant_rank is not None:
            recalls_at_5.append(1.0)
            reciprocal_ranks.append(1.0 / relevant_rank)
        else:
            recalls_at_5.append(0.0)
            reciprocal_ranks.append(0.0)

    recall_at_5 = statistics.mean(recalls_at_5) if recalls_at_5 else 0.0
    mrr = statistics.mean(reciprocal_ranks) if reciprocal_ranks else 0.0

    return {
        "method": name,
        "queries_tested": len(positive_queries),
        "recall_at_5": round(recall_at_5, 4),
        "mrr": round(mrr, 4),
        "latencies_ms": latencies,
        "mean_latency_ms": round(statistics.mean(latencies), 2),
        "p50_latency_ms": round(statistics.median(latencies), 2),
        "p95_latency_ms": round(statistics.quantiles(latencies, n=20)[18] if len(latencies) >= 20 else max(latencies), 2)
    }


def main():
    print("=" * 80)
    print("STARTING COMPREHENSIVE RETRIEVAL ABLATION BENCHMARK")
    print("=" * 80)

    # 1. Measure Cold Start Time
    print("\n[Phase 1] Loading Frozen Baseline Pipeline and Measuring Cold Start...")
    t_start_cold = time.perf_counter()
    pipeline = MedicalRAGPipeline()
    t_pipeline_init = time.perf_counter()

    # First cold query on pipeline
    cold_query = "What is the adult starting dosage for Metformin in type 2 diabetes?"
    cold_res = pipeline.query(cold_query, mode="hybrid_rerank")
    t_cold_query = time.perf_counter()

    cold_init_latency_s = t_pipeline_init - t_start_cold
    cold_first_query_s = t_cold_query - t_pipeline_init
    total_cold_s = t_cold_query - t_start_cold
    print(f"  Pipeline Load Latency:      {cold_init_latency_s:.2f} s")
    print(f"  First Query Inference:     {cold_first_query_s:.2f} s")
    print(f"  Total Cold Start Latency:   {total_cold_s:.2f} s")

    # Retrievers & Components
    dense_retriever = pipeline.dense_retriever
    bm25_retriever = pipeline.bm25_retriever
    hybrid_retriever = pipeline.hybrid_retriever
    reranker = pipeline.reranker

    print("\n[Phase 2] Running Retrieval Ablation across 4 Configurations...")

    # Method 1: BM25 Alone
    def run_bm25(query: str):
        results = bm25_retriever.search(query, top_k=5)
        return [dict(bm25_retriever.metadata[idx], bm25_score=s) for idx, s in results]

    # Method 2: Dense FAISS Alone
    def run_dense(query: str):
        results = dense_retriever.search(query, top_k=5)
        return [dict(dense_retriever.metadata[idx], dense_score=s) for idx, s in results]

    # Method 3: Hybrid RRF Alone (k=60, dense + BM25, no reranker)
    def run_hybrid_rrf(query: str):
        return hybrid_retriever.search(query, dense_k=15, bm25_k=15, final_k=5)

    # Method 4: Hybrid RRF + Cross-Encoder Reranker (Production Baseline)
    def run_hybrid_rerank(query: str):
        candidates = hybrid_retriever.search(query, dense_k=15, bm25_k=15, final_k=15)
        return reranker.rerank(query, candidates, top_k=5)

    res_bm25 = evaluate_retrieval_method("BM25 Alone", run_bm25, EVAL_QUERIES)
    res_dense = evaluate_retrieval_method("Dense Vector Alone (BGE-small)", run_dense, EVAL_QUERIES)
    res_hybrid = evaluate_retrieval_method("Hybrid RRF Alone (k=60)", run_hybrid_rrf, EVAL_QUERIES)
    res_rerank = evaluate_retrieval_method("Hybrid RRF + Cross-Encoder (Baseline)", run_hybrid_rerank, EVAL_QUERIES)

    print(f"\n{'Method':<38} | {'Recall@5':<10} | {'MRR':<8} | {'Mean (ms)':<10} | {'p50 (ms)':<10} | {'p95 (ms)':<10}")
    print("-" * 96)
    for r in [res_bm25, res_dense, res_hybrid, res_rerank]:
        print(f"{r['method']:<38} | {r['recall_at_5']:<10.4f} | {r['mrr']:<8.4f} | {r['mean_latency_ms']:<10.2f} | {r['p50_latency_ms']:<10.2f} | {r['p95_latency_ms']:<10.2f}")

    # Phase 3: Component Timing Breakdown on Full Pipeline
    print("\n[Phase 3] Granular Component Timing Breakdown (Retrieval, Rerank, Verify, Generate)...")
    component_timings = {
        "retrieval_ms": [],
        "rerank_ms": [],
        "verification_ms": [],
        "generation_ms": [],
        "total_e2e_ms": []
    }

    # Evaluate representative sample of positive queries for granular breakdown
    sample_queries = [q for q in EVAL_QUERIES if not q.get("is_negative")][:6]
    for q_spec in sample_queries:
        q_text = q_spec["query"]

        # Step A: Query Analysis & Retrieval
        t0 = time.perf_counter()
        q_analysis = pipeline.query_analyzer.analyze(q_text)
        candidates = hybrid_retriever.search(q_text, dense_k=15, bm25_k=15, final_k=15)
        t1 = time.perf_counter()

        # Step B: Reranking
        reranked = reranker.rerank(q_text, candidates, top_k=5)
        t2 = time.perf_counter()

        # Step C: Verification (Evidence Policy Evaluation)
        policy_decision = pipeline.evidence_policy.evaluate_evidence(q_text, reranked, retrieval_mode="hybrid_rerank")
        t3 = time.perf_counter()

        # Step D: Generation
        context_str, _ = pipeline.context_builder.build_context(reranked)
        ans = pipeline.generator.generate(q_text, context_str, audience="doctor")
        t4 = time.perf_counter()

        t_ret = (t1 - t0) * 1000.0
        t_rer = (t2 - t1) * 1000.0
        t_ver = (t3 - t2) * 1000.0
        t_gen = (t4 - t3) * 1000.0
        t_tot = (t4 - t0) * 1000.0

        component_timings["retrieval_ms"].append(t_ret)
        component_timings["rerank_ms"].append(t_rer)
        component_timings["verification_ms"].append(t_ver)
        component_timings["generation_ms"].append(t_gen)
        component_timings["total_e2e_ms"].append(t_tot)

    mean_ret = statistics.mean(component_timings["retrieval_ms"])
    mean_rer = statistics.mean(component_timings["rerank_ms"])
    mean_ver = statistics.mean(component_timings["verification_ms"])
    mean_gen = statistics.mean(component_timings["generation_ms"])
    mean_tot = statistics.mean(component_timings["total_e2e_ms"])

    print(f"  Retrieval (Dense+BM25+RRF):  {mean_ret:.2f} ms ({mean_ret/mean_tot*100:.1f}%)")
    print(f"  Cross-Encoder Reranking:     {mean_rer:.2f} ms ({mean_rer/mean_tot*100:.1f}%)")
    print(f"  Evidence Verification:       {mean_ver:.2f} ms ({mean_ver/mean_tot*100:.1f}%)")
    print(f"  Answer Generation:           {mean_gen:.2f} ms ({mean_gen/mean_tot*100:.1f}%)")
    print(f"  Total Mean End-to-End:       {mean_tot:.2f} ms")

    # Phase 4: Single-User Full Workload Warm Latency Distribution
    print("\n[Phase 4] Single-User Full Workload Warm Latency Distribution (20 Queries)...")
    single_user_latencies = []
    false_abstentions = 0
    safe_abstentions = 0
    request_errors = 0

    orchestrator = CDSOrchestrator()

    for q_spec in EVAL_QUERIES:
        req = CDSEvaluateRequest(
            clinical_query=q_spec["query"],
            mode="doctor",
            corpus_target="baseline",
            prefer_extractive=True
        )
        t_start = time.perf_counter()
        try:
            res = orchestrator.evaluate(req)
            t_end = time.perf_counter()
            lat_ms = (t_end - t_start) * 1000.0
            single_user_latencies.append(lat_ms)

            # Check abstention behavior
            if q_spec.get("is_negative"):
                if res.abstained or res.verification_status in ["abstained_policy", "unsupported_entity", "missing_care_plan"]:
                    safe_abstentions += 1
                else:
                    print(f"  [ALERT] Negative query failed to safely abstain: {q_spec['id']}")
            else:
                if res.abstained or res.verification_status == "abstained_policy":
                    print(f"  [ALERT] False abstention on valid query: {q_spec['id']}")
                    false_abstentions += 1

        except Exception as e:
            request_errors += 1
            print(f"  [ERROR] on query {q_spec['id']}: {e}")

    su_min = min(single_user_latencies)
    su_mean = statistics.mean(single_user_latencies)
    su_p50 = statistics.median(single_user_latencies)
    su_p90 = statistics.quantiles(single_user_latencies, n=10)[8] if len(single_user_latencies) >= 10 else max(single_user_latencies)
    su_p95 = statistics.quantiles(single_user_latencies, n=20)[18] if len(single_user_latencies) >= 20 else max(single_user_latencies)
    su_max = max(single_user_latencies)

    print(f"  Single-User Workload (20 queries):")
    print(f"    Min:  {su_min:.2f} ms")
    print(f"    Mean: {su_mean:.2f} ms")
    print(f"    p50:  {su_p50:.2f} ms")
    print(f"    p90:  {su_p90:.2f} ms")
    print(f"    p95:  {su_p95:.2f} ms ({su_p95/1000.0:.3f} s - Target SLA < 5.0 s)")
    print(f"    Max:  {su_max:.2f} ms")
    print(f"    False Abstentions: {false_abstentions} (Target: 0)")
    print(f"    Safe Abstentions:  {safe_abstentions} / 3 (Target: 3)")
    print(f"    Request Errors:    {request_errors} (Target: 0)")

    # Phase 5: Modest Concurrent Load Latency (3 Concurrent Workers)
    print("\n[Phase 5] Modest Concurrent Load Benchmark (3 Concurrent Workers)...")
    concurrent_latencies = []
    concurrent_errors = 0

    def worker_task(q_spec):
        req = CDSEvaluateRequest(
            clinical_query=q_spec["query"],
            mode="doctor",
            corpus_target="baseline",
            prefer_extractive=True
        )
        t_s = time.perf_counter()
        try:
            res = orchestrator.evaluate(req)
            t_e = time.perf_counter()
            return (t_e - t_s) * 1000.0, None
        except Exception as err:
            return None, err

    t_conc_start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(worker_task, q) for q in EVAL_QUERIES]
        for f in futures:
            lat, err = f.result()
            if err:
                concurrent_errors += 1
            else:
                concurrent_latencies.append(lat)
    t_conc_end = time.perf_counter()
    total_conc_time_s = t_conc_end - t_conc_start
    throughput = len(EVAL_QUERIES) / total_conc_time_s

    conc_p50 = statistics.median(concurrent_latencies) if concurrent_latencies else 0.0
    conc_p95 = (statistics.quantiles(concurrent_latencies, n=20)[18] if len(concurrent_latencies) >= 20 else max(concurrent_latencies)) if concurrent_latencies else 0.0

    print(f"  Concurrent Throughput: {throughput:.2f} req/s across {len(EVAL_QUERIES)} queries in {total_conc_time_s:.2f} s")
    print(f"  Concurrent p50:        {conc_p50:.2f} ms")
    print(f"  Concurrent p95:        {conc_p95:.2f} ms ({conc_p95/1000.0:.3f} s - Target SLA < 5.0 s)")
    print(f"  Concurrent Errors:     {concurrent_errors} (Target: 0)")

    # Save comprehensive report
    report = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "cold_start": {
            "pipeline_load_s": round(cold_init_latency_s, 3),
            "first_query_s": round(cold_first_query_s, 3),
            "total_cold_s": round(total_cold_s, 3)
        },
        "retrieval_ablation": {
            "bm25_alone": res_bm25,
            "dense_alone": res_dense,
            "hybrid_rrf_alone": res_hybrid,
            "hybrid_rrf_cross_encoder": res_rerank
        },
        "component_breakdown_ms": {
            "retrieval": round(mean_ret, 2),
            "rerank": round(mean_rer, 2),
            "verification": round(mean_ver, 2),
            "generation": round(mean_gen, 2),
            "total": round(mean_tot, 2)
        },
        "single_user_workload": {
            "queries": len(EVAL_QUERIES),
            "min_ms": round(su_min, 2),
            "mean_ms": round(su_mean, 2),
            "p50_ms": round(su_p50, 2),
            "p90_ms": round(su_p90, 2),
            "p95_ms": round(su_p95, 2),
            "max_ms": round(su_max, 2),
            "false_abstentions": false_abstentions,
            "safe_abstentions": safe_abstentions,
            "request_errors": request_errors
        },
        "concurrent_workload": {
            "workers": 3,
            "queries": len(EVAL_QUERIES),
            "throughput_req_s": round(throughput, 2),
            "p50_ms": round(conc_p50, 2),
            "p95_ms": round(conc_p95, 2),
            "errors": concurrent_errors
        }
    }

    out_path = REPO_ROOT / "scratch" / "retrieval_ablation_benchmark_report.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print(f"\n[PASS] Retrieval Ablation Benchmark Complete. Full JSON report saved to:")
    print(f"  {out_path}")
    print("=" * 80)


if __name__ == "__main__":
    main()
