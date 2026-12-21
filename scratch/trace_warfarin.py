import os, sys
sys.path.insert(0, os.path.abspath("."))

from rag_module.config.rag_config import RAGConfig
from rag_module.rag_pipeline import MedicalRAGPipeline
from cds_module.orchestrator import CDSOrchestrator, CDSEvaluateRequest

pipe = MedicalRAGPipeline(RAGConfig())
orch = CDSOrchestrator(rag_pipeline=pipe)
q = "What clinical laboratory test is used to monitor Warfarin anticoagulation therapy?"
cand_pipe = orch.candidate_pipeline

print("--- 1. HYBRID RETRIEVAL ---")
hits = cand_pipe.hybrid_retriever.search(q, dense_k=5, bm25_k=5, final_k=5)
for i, h in enumerate(hits):
    print(f"Hit {i+1}: chunk_id={h.get('chunk_id')} section={h.get('section')} title={h.get('title')}")
    print(f"       text snippet: {h.get('text', '')[:140]}...")

print("\n--- 2. RAG PIPELINE PROBE ---")
probe = cand_pipe.query(
    user_query=q,
    mode="hybrid",
    top_k=5,
    generate_answer=False,
    verify_answer=False,
    audience="doctor"
)
print("Probe status:", probe.get("verification_status"))
print("Probe abstained:", probe.get("abstained"))
print("Probe abstention_reason:", probe.get("abstention_reason"))
print("Probe answer:", probe.get("answer"))
print("Probe sources count:", len(probe.get("sources", [])))
for s in probe.get("sources", []):
    print(f"  Source: chunk_id={s.get('chunk_id')} score={s.get('score')} section={s.get('section')}")

print("\n--- 3. EXTRACTIVE MONOGRAPH PATH CHECK ---")
fast_res = orch._try_extractive_monograph_path(
    query_text=q,
    sources=probe.get("sources", []),
    audience="doctor",
    pipeline=cand_pipe
)
print("Fast path result:", "None" if fast_res is None else fast_res.get("verification_status"))
if fast_res:
    print("Fast path answer:", fast_res.get("answer"))

