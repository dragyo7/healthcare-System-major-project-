import os
import sys
import json

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

os.environ["USE_CANDIDATE_CORPUS"] = "1"
os.environ["RAG_USE_CANDIDATE_INDEX"] = "1"

from rag_module.config.rag_config import RAGConfig
from rag_module.rag_pipeline import MedicalRAGPipeline
from cds_module.orchestrator import CDSOrchestrator

config = RAGConfig()
pipeline = MedicalRAGPipeline(config=config)
orch = CDSOrchestrator(rag_pipeline=pipeline)

queries = [
    ("DC-HLD-01", "What is the boxed warning for Levothyroxine sodium regarding obesity treatment?"),
    ("DC-HLD-02", "How is pneumonia diagnosed and how is severity assessed?"),
    ("DC-HLD-03", "What is the recommended treatment regimen and duration for active tuberculosis?"),
    ("DC-HLD-04", "Why is Simvastatin co-administration contraindicated with Clarithromycin?")
]

for qid, q in queries:
    print(f"\n==========================================")
    print(f"=== {qid}: {q} ===")
    print(f"==========================================")
    # 1. Retrieval
    ret = pipeline.hybrid_retriever.search(q, final_k=3)
    for i, r in enumerate(ret):
        title = r.get("title", "")
        sec = r.get("section", "")
        cid = r.get("chunk_id", "")
        score = r.get("fused_score", 0.0)
        print(f"  Retrieved #{i+1}: cid={cid}, score={score:.4f}, title={title}, section={sec}")
        print(f"  Snippet: {r.get('text', '')[:200]}...")
    
    # 2. Check extractive path
    srcs = [
        {
            "chunk_id": r.get("chunk_id"),
            "text": r.get("text"),
            "score": r.get("fused_score", 0.0),
            "title": r.get("title"),
            "section": r.get("section")
        }
        for r in ret
    ]
    ext_res = orch._try_extractive_monograph_path(q, srcs, audience="doctor", pipeline=pipeline)
    print(f"  Extractive result found: {bool(ext_res)}")
    if ext_res:
        print(f"  Extracted Answer: {ext_res['answer']}")
        print(f"  Pipeline Mode: {ext_res.get('pipeline_mode')}")
    else:
        print("  Extractive path returned None.")
