import sys, os
sys.path.insert(0, os.path.abspath("."))
import json
from cds_module.orchestrator import CDSOrchestrator

orch = CDSOrchestrator()
active_pipeline = orch.candidate_pipeline
q = "How do I mix Amoxicillin oral suspension and how long can I store it?"
h_chunks = active_pipeline.hybrid_retriever.search(q, dense_k=25, bm25_k=25, final_k=20)
sources = active_pipeline.reranker.rerank(q, h_chunks, top_k=5)

# Check what happens inside
query_text = q
q_lower = query_text.lower()
from multilingual_module.canonicalizer import CORPUS_DRUGS
stop_words = {"what", "are", "is", "the", "for", "a", "an", "in", "of", "and", "to", "does", "have", "can", "it", "be", "with", "regarding", "when", "as", "on", "at", "why", "how", "do", "you", "my", "your", "someone"}
query_words = set(q_lower.split()) - stop_words

q_has_mixing = any(w in query_words for w in ["mixing", "mix", "preparing", "preparation", "reconstitution", "reconstituting"])
q_has_storage = any(w in q_lower for w in ["refrigerat", "fridge", "store", "storage", "keep", "temperature", "discard", "shelf", "how long can i store", "how long to keep"])

print("q_has_mixing:", q_has_mixing)
print("q_has_storage:", q_has_storage)
print("q_has_mix_store:", q_has_mixing and q_has_storage)
