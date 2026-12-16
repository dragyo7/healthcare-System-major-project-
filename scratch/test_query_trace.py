import sys
import traceback

try:
    from cds_module.orchestrator import CDSOrchestrator
    orch = CDSOrchestrator()
    pipeline = orch.candidate_pipeline
    q = "Why can't a patient take clarithromycin while on simvastatin?"
    h_chunks = pipeline.hybrid_retriever.search(q, dense_k=25, bm25_k=25, final_k=20)
    cand_sources = pipeline.reranker.rerank(q, h_chunks, top_k=5) if pipeline.reranker else h_chunks[:5]
    
    # Filter sources to match explicit query drug if present
    target_drugs = [d for d in ["simvastatin", "ciprofloxacin", "amoxicillin", "warfarin", "atorvastatin", "aspirin", "lisinopril", "metformin"] if d in q.lower()]
    filtered_sources = []
    for s in cand_sources:
        cid = s.get("chunk_id", "")
        txt = s.get("text", "")
        # If target drug exists, deprioritize or skip mismatching drug rules
        if target_drugs:
            primary_drug = target_drugs[0]
            # If chunk is for another drug, e.g. atorvastatin rule when query is simvastatin
            if "rule_rul_int_007" in cid and "atorvastatin" in txt.lower() and primary_drug == "simvastatin":
                continue
        filtered_sources.append(s)

    print("Filtered sources:", [s.get("chunk_id") for s in filtered_sources])
    
    # Test with top 5
    res = orch._try_extractive_monograph_path(q, filtered_sources[:5], audience="doctor", pipeline=pipeline)
    print("\nExtractive result with top 5:")
    if res:
        print("Answer:", res.get("answer"))
        print("Status:", res.get("grounding_status"))
        print("Citations:", [s.get("chunk_id") for s in res.get("sources", [])])
    else:
        print("None")
except Exception as e:
    traceback.print_exc()
