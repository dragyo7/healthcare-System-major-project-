import traceback

try:
    from cds_module.orchestrator import CDSOrchestrator
    orch = CDSOrchestrator()
    pipeline = orch.candidate_pipeline
    q = "Why can't a patient take clarithromycin while on simvastatin?"
    h_chunks = pipeline.hybrid_retriever.search(q, dense_k=25, bm25_k=25, final_k=20)
    cand_sources = pipeline.reranker.rerank(q, h_chunks, top_k=5) if pipeline.reranker else h_chunks[:5]

    res = orch._try_extractive_monograph_path(q, cand_sources, audience='doctor', pipeline=pipeline)
    print('Answer:', res.get('answer'))
except Exception as e:
    traceback.print_exc()
