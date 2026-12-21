import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

os.environ["USE_CANDIDATE_CORPUS"] = "1"
os.environ["RAG_USE_CANDIDATE_INDEX"] = "1"

from rag_module.config.rag_config import RAGConfig
from rag_module.rag_pipeline import MedicalRAGPipeline

cfg = RAGConfig()
p = MedicalRAGPipeline(config=cfg)

# Find chunk
chunk = None
for m in p.dense_retriever.metadata:
    if m.get("chunk_id") == "spl_333642fd_levothyroxine_boxed_warning-c0":
        chunk = m
        break

if not chunk:
    print("Chunk not found in metadata!")
    sys.exit(1)

print("FOUND CHUNK:")
print("Title:", chunk.get("title"))
print("Text:", chunk.get("text"))

test_cands = [
    "Levothyroxine (Oral Tablet) should be discontinued as soon as possible when pregnancy is detected.",
    "Thyroid hormones, including levothyroxine sodium tablets, either alone or with other therapeutic agents, should not be used for the treatment of obesity or for weight loss.",
    "Levothyroxine has a boxed warning: WARNING: NOT FOR TREATMENT OF OBESITY OR FOR WEIGHT LOSS Thyroid hormones, including levothyroxine sodium tablets, either alone or with other therapeutic agents, should not be used for the treatment of obesity or for weight loss."
]

for cand in test_cands:
    print("\n" + "=" * 50)
    print("Testing candidate:", cand)
    v = p.grounding_verifier.verify_answer(
        cand,
        [chunk],
        citations=["spl_333642fd_levothyroxine_boxed_warning-c0"]
    )
    print(f"Result: is_grounded={v.is_grounded}, claims={len(v.claim_results)}")
    for cr in v.claim_results:
        print(f"  status={cr.status}, reason={cr.discrepancy_reason}, text={cr.claim_text}")
