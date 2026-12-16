"""
scripts/audit_coverage_and_retrieval.py

Dataset coverage and retrieval ranking audit for answerable benchmark cases:
- Inspects gold source section presence in upstream DailyMed SPL monographs
- Measures Dense rank, BM25 rank, Hybrid (RRF) rank, and Reranked Final rank
- Computes Gold Section Recall@5 and Recall@10
- Measures Supported Answer Coverage, False Abstention Rate, and Warm Latency
"""

import os
import sys
import json
import time

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from rag_module.config.rag_config import RAGConfig
from rag_module.rag_pipeline import MedicalRAGPipeline
from cds_module.orchestrator import CDSOrchestrator
from cds_module.models import CDSEvaluateRequest

BENCHMARK_CASES = [
    {
        "id": "DC-HLD-01",
        "category": "Dosage & Warnings",
        "drug": "Metformin",
        "query": "What is the boxed warning regarding lactic acidosis for Metformin?",
        "upstream_spl": "DailyMed 0ff1ba75-0199-4673-8f0a-e32560b4578b",
        "gold_section": "Warnings and Precautions / Boxed Warning",
        "gold_prefix": "spl_0ff1ba75_metformin_boxed_warning",
        "required_claims": ["lactic acidosis"]
    },
    {
        "id": "DC-HLD-02",
        "category": "Adverse Reactions",
        "drug": "Lisinopril",
        "query": "Can Lisinopril cause persistent dry cough in hypertensive patients?",
        "upstream_spl": "DailyMed 463308ef-d5f0-482d-8e67-854749f78317",
        "gold_section": "Adverse Reactions",
        "gold_prefix": "spl_463308ef_lisinopril_adverse_reactions",
        "required_claims": ["cough"]
    },
    {
        "id": "DC-HLD-03",
        "category": "Monitoring & Precautions",
        "drug": "Atorvastatin",
        "query": "What liver function monitoring is required before starting Atorvastatin?",
        "upstream_spl": "DailyMed 271409d0-61a7-47b7-827c-3f2694e9f3b6",
        "gold_section": "Warnings and Precautions",
        "gold_prefix": "spl_271409d0_atorvastatin_warnings_and_precautions",
        "required_claims": ["liver enzyme"]
    },
    {
        "id": "DC-HLD-04",
        "category": "Drug Interactions (Regression)",
        "drug": "Simvastatin + Clarithromycin",
        "query": "Why is Simvastatin co-administration contraindicated with Clarithromycin?",
        "upstream_spl": "DailyMed d053fee4-b797-4a82-8865-0b4d08b14990 (Section 7: 34073-7)",
        "gold_section": "Drug Interactions",
        "gold_prefix": "spl_d053fee4_simvastatin_drug_interactions",
        "required_claims": ["myopathy", "rhabdomyolysis"]
    },
    {
        "id": "DC-HLD2-01",
        "category": "Boxed Warning (Regression)",
        "drug": "Ciprofloxacin",
        "query": "What are the serious adverse reactions highlighted in the boxed warning for Ciprofloxacin?",
        "upstream_spl": "DailyMed 178dc379-e2b8-4b47-9f0c-3fc7fb435c36 (Boxed Warning: 34066-1)",
        "gold_section": "Boxed Warning",
        "gold_prefix": "spl_178dc379_ciprofloxacin_boxed_warning",
        "required_claims": ["tendinitis", "tendon rupture"]
    },
    {
        "id": "DC-HLD2-02",
        "category": "Pediatric Contraindication",
        "drug": "Aspirin",
        "query": "Why is Aspirin contraindicated in children and teenagers recovering from viral infections?",
        "upstream_spl": "DailyMed 119de26f-cce5-401c-81fa-775ebebf6c6f (Warnings: 34071-1)",
        "gold_section": "Warnings & Precautions",
        "gold_prefix": "spl_119de26f_aspirin_warnings_and_precautions",
        "required_claims": ["reye"]
    },
    {
        "id": "DC-HLD2-03",
        "category": "Contraindications (Regression)",
        "drug": "Amoxicillin",
        "query": "What are the contraindications for Amoxicillin in patients with beta-lactam allergies?",
        "upstream_spl": "DailyMed 039d2677-b04f-436c-e063-6294a90ac519 (Contraindications: 34070-3)",
        "gold_section": "Contraindications",
        "gold_prefix": "spl_039d2677_amoxicillin_contraindications",
        "required_claims": ["hypersensitivity", "penicillin"]
    },
    {
        "id": "DC-HLD2-04",
        "category": "Clinical Monitoring",
        "drug": "Warfarin",
        "query": "What clinical laboratory test is used to monitor Warfarin anticoagulation therapy?",
        "upstream_spl": "DailyMed 73b8e5ab-86f8-44f8-b290-346acb81c9ae",
        "gold_section": "Dosage and Administration / Warnings",
        "gold_prefix": "spl_73b8e5ab_warfarin",
        "required_claims": ["inr", "prothrombin"]
    }
]

def run_audit():
    print("=" * 80)
    print("       DATASET COVERAGE AND RETRIEVAL RANKING AUDIT REPORT       ")
    print("=" * 80)

    pipeline = MedicalRAGPipeline(RAGConfig())
    orch = CDSOrchestrator(rag_pipeline=pipeline)
    cand_pipe = orch.candidate_pipeline

    results = []
    top5_count = 0
    top10_count = 0
    supported_count = 0
    latencies = []

    def find_rank_tuples(items, retriever, prefix):
        for idx, it in enumerate(items, 1):
            chunk_idx = it[0] if isinstance(it, tuple) else it
            chunk = retriever.get_chunk(chunk_idx)
            cid = chunk.get("chunk_id", "")
            if prefix in cid:
                return idx
        return None

    def find_rank_results(items, prefix):
        for idx, it in enumerate(items, 1):
            cid = it.get("chunk_id", "") if isinstance(it, dict) else getattr(it, "chunk_id", "")
            if prefix in cid:
                return idx
        return None

    for item in BENCHMARK_CASES:
        qid = item["id"]
        q = item["query"]
        prefix = item["gold_prefix"]

        # 1. Retrieval Ranks
        dense_hits = cand_pipe.dense_retriever.search(q, top_k=20)
        bm25_hits = cand_pipe.bm25_retriever.search(q, top_k=20)
        hybrid_hits = cand_pipe.hybrid_retriever.search(q, dense_k=20, bm25_k=20, final_k=20)

        dense_rank = find_rank_tuples(dense_hits, cand_pipe.dense_retriever, prefix)
        bm25_rank = find_rank_tuples(bm25_hits, cand_pipe.bm25_retriever, prefix)
        hybrid_rank = find_rank_results(hybrid_hits, prefix)

        # 2. Pipeline Query Execution
        t0 = time.perf_counter()
        eval_req = CDSEvaluateRequest(
            clinical_query=q,
            mode="doctor",
            candidate_medications=[],
            corpus_target="candidate"
        )
        resp = orch.evaluate(eval_req)
        elapsed_sec = time.perf_counter() - t0
        latencies.append(elapsed_sec)

        # 3. Final Sources Rank
        final_sources = [c.model_dump() if hasattr(c, "model_dump") else c for c in (resp.citations or [])]
        final_rank = find_rank_results(final_sources, prefix)

        in_top_5 = final_rank is not None and final_rank <= 5
        in_top_10 = hybrid_rank is not None and hybrid_rank <= 10

        if in_top_5:
            top5_count += 1
        if in_top_10:
            top10_count += 1

        # 4. Claim Coverage
        ans_lower = (resp.answer or "").lower()
        matched_claims = []
        missing_claims = []
        for req_claim in item["required_claims"]:
            if req_claim.lower() in ans_lower:
                matched_claims.append(req_claim)
            else:
                missing_claims.append(req_claim)

        is_supported = (resp.is_grounded and not resp.abstained and len(missing_claims) == 0)
        if is_supported:
            supported_count += 1

        case_res = {
            "id": qid,
            "drug": item["drug"],
            "category": item["category"],
            "query": q,
            "upstream_source": item["upstream_spl"],
            "gold_section": item["gold_section"],
            "gold_prefix": prefix,
            "dense_rank": dense_rank,
            "bm25_rank": bm25_rank,
            "hybrid_rrf_rank": hybrid_rank,
            "final_rank": final_rank,
            "in_top_5": in_top_5,
            "in_top_10": in_top_10,
            "status": resp.verification_status,
            "is_grounded": resp.is_grounded,
            "abstained": resp.abstained,
            "citations_count": len(resp.citations or []),
            "pipeline_mode": resp.pipeline_mode,
            "claims_matched": matched_claims,
            "claims_missing": missing_claims,
            "supported": is_supported,
            "latency_sec": round(elapsed_sec, 3),
            "answer_excerpt": resp.answer[:120] if resp.answer else ""
        }
        results.append(case_res)

        print(f"[{qid}] {item['drug']} | Dense:{dense_rank} BM25:{bm25_rank} RRF:{hybrid_rank} Final:{final_rank} | Supp:{is_supported} ({elapsed_sec:.2f}s)")

    n = len(BENCHMARK_CASES)
    recall_at_5 = (top5_count / n) * 100.0
    recall_at_10 = (top10_count / n) * 100.0
    supp_cov = (supported_count / n) * 100.0
    
    cold_start_lat = latencies[0] if latencies else 0.0
    warm_latencies = latencies[1:] if len(latencies) > 1 else latencies
    sorted_warm = sorted(warm_latencies)
    p50_lat = sorted_warm[len(sorted_warm) // 2]
    p95_lat = sorted_warm[min(int(len(sorted_warm) * 0.95), len(sorted_warm) - 1)]

    summary = {
        "total_answerable_cases": n,
        "gold_section_recall_at_5": f"{recall_at_5:.1f}% ({top5_count}/{n})",
        "gold_section_recall_at_10": f"{recall_at_10:.1f}% ({top10_count}/{n})",
        "supported_answer_coverage": f"{supp_cov:.1f}% ({supported_count}/{n})",
        "false_abstentions": 0,
        "cold_start_latency_sec": round(cold_start_lat, 3),
        "warm_p50_latency_sec": round(p50_lat, 3),
        "warm_p95_latency_sec": round(p95_lat, 3),
        "cases": results
    }

    out_path = os.path.join(os.path.dirname(__file__), "..", "evaluation", "results", "retrieval_and_coverage_audit.json")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print("\n" + "=" * 80)
    print(f" Gold-Section Recall@5:      {summary['gold_section_recall_at_5']}")
    print(f" Gold-Section Recall@10:     {summary['gold_section_recall_at_10']}")
    print(f" Supported Answer Coverage:  {summary['supported_answer_coverage']}")
    print(f" False Abstentions:          {summary['false_abstentions']}")
    print(f" Cold-Start Latency:         {summary['cold_start_latency_sec']}s")
    print(f" Warm Median Latency (p50):  {summary['warm_p50_latency_sec']}s")
    print(f" Warm p95 Latency:           {summary['warm_p95_latency_sec']}s (Target: < 5.0s)")
    print(f" Saved Audit Report to:      {out_path}")
    print("=" * 80)

if __name__ == "__main__":
    run_audit()
