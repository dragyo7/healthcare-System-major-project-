import traceback

try:
    from cds_module.orchestrator import CDSOrchestrator
    orch = CDSOrchestrator()
    pipeline = orch.candidate_pipeline
    q = "Why can't a patient take clarithromycin while on simvastatin?"
    probe = pipeline.query(user_query=q, mode='hybrid', top_k=5, generate_answer=False, verify_answer=False)
    print('probe abstained:', probe.get('abstained'))
    print('probe sources:')
    for i, s in enumerate(probe.get('sources', [])):
        print(f'{i}: {s.get("chunk_id")} | sec={s.get("section")}')
    res = orch._try_extractive_monograph_path(q, probe.get('sources', []), audience='doctor', pipeline=pipeline)
    print('Answer:', res.get('answer') if res else 'None')
except Exception as e:
    traceback.print_exc()
