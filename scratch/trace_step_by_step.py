import os, sys
sys.path.insert(0, os.path.abspath("."))

from rag_module.config.rag_config import RAGConfig
from cds_module.orchestrator import CDSOrchestrator
from rag_module.rag_pipeline import MedicalRAGPipeline

pipe = MedicalRAGPipeline(RAGConfig())
orch = CDSOrchestrator(rag_pipeline=pipe)
cand_pipe = orch.candidate_pipeline
q = "What clinical laboratory test is used to monitor Warfarin anticoagulation therapy?"

# Step 1: query_analysis
qa = cand_pipe.query_analyzer.analyze(q)
print("qa.candidate_entities:", qa.candidate_entities)
print("qa.resolved_entities:", qa.resolved_entities)
print("qa.intents:", qa.intents)

# Step 2: context budget
budget = qa.retrieval_budget
target_final_k = 5 or budget.final_top_k
print("budget.dense_k:", budget.dense_k)
print("budget.bm25_k:", budget.bm25_k)
print("budget.target_sections:", budget.target_sections)
print("budget.require_section_diversity:", budget.require_section_diversity)

# Step 3: retrieval
retrieved = cand_pipe.hybrid_retriever.search(q, dense_k=budget.dense_k, bm25_k=budget.bm25_k, final_k=budget.retrieval_limit if hasattr(budget, 'retrieval_limit') else 20)
print(f"Retrieved: {len(retrieved)} chunks")

# Step 4: rerank
scored = cand_pipe.reranker.rerank(q, retrieved, top_k=len(retrieved))
print(f"Scored after rerank: {len(scored)}")

# Step 4.1: entity isolation
target_entity_names = set(e.lower() for e in qa.candidate_entities)
for res_ent in qa.resolved_entities:
    c_name = res_ent.get("canonical_name")
    if c_name: target_entity_names.add(c_name.lower())
print("target_entity_names:", target_entity_names)

# Step 4.2: section diversity
if budget.require_section_diversity and budget.target_sections and len(scored) > target_final_k:
    final = cand_pipe._select_section_diverse_chunks(scored, budget.target_sections, target_final_k)
    print("Used section diversity selection")
else:
    final = scored[:target_final_k]
    print("Used standard slicing")

print("Final chunks count:", len(final))
for i, f in enumerate(final):
    print(f"  {i+1}: score={f.get('score')} dense={f.get('dense_score')} fused={f.get('fused_score')} cid={f.get('chunk_id')}")

should_abs, abs_msg = cand_pipe.guardrails.check_abstention(final)
print("should_abs:", should_abs)
print("abs_msg:", abs_msg)

grounding_decision = cand_pipe.evidence_policy.evaluate_evidence(q, final, retrieval_mode="hybrid")
print("grounding_decision.generation_allowed:", grounding_decision.generation_allowed)
print("grounding_decision.reason_codes:", grounding_decision.reason_codes)
