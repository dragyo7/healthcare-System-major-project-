import time
from rag_module.api import get_legacy_pipeline
from cds_module.models import CDSEvaluateRequest
from cds_module.orchestrator import CDSOrchestrator

orchestrator = CDSOrchestrator()
pipe = orchestrator.rag_pipeline

# Test probe query
t0 = time.perf_counter()
probe = pipe.query("What is the starting dose of Metformin?", generate_answer=False)
dur_probe = time.perf_counter() - t0
print(f"Probe latency: {dur_probe:.3f}s, sources: {len(probe.get('sources', []))}")
top_src = probe["sources"][0]
print("Top source:", top_src.get("title"))
print("Top source text snippet:", repr(top_src.get("text")[:150]))

lines = [l.strip() for l in top_src.get("text", "").split("\n") if l.strip()]
clean_lines = [l for l in lines if not l.lower().startswith("drug:") and not l.lower().startswith("section:")]
passage = "\n\n".join(clean_lines)
answer = f"Based on authoritative clinical monograph evidence for {top_src.get('title')}:\n\n{passage}"

t1 = time.perf_counter()
ver = pipe.grounding_verifier.verify_answer(
    answer,
    probe["sources"][:3],
    citations=[s.get("chunk_id") for s in probe["sources"][:3] if s.get("chunk_id")]
)
dur_ver = time.perf_counter() - t1
print(f"Verifier latency: {dur_ver:.3f}s, is_grounded: {ver.is_grounded}, score: {ver.grounding_score}")
print(f"TOTAL Extractive Path latency: {(dur_probe + dur_ver):.3f}s!")
