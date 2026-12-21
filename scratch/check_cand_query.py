import os, sys
sys.path.insert(0, os.path.abspath("."))

from rag_module.config.rag_config import RAGConfig
from cds_module.orchestrator import CDSOrchestrator
from rag_module.rag_pipeline import MedicalRAGPipeline

pipe = MedicalRAGPipeline(RAGConfig())
orch = CDSOrchestrator(rag_pipeline=pipe)
cand_pipe = orch.candidate_pipeline
q = "What clinical laboratory test is used to monitor Warfarin anticoagulation therapy?"

qa = cand_pipe.query_analyzer.analyze(q)
budget = qa.retrieval_budget
dense_k = budget.dense_k
bm25_k = budget.bm25_k
target_final_k = 5 or budget.final_top_k

retrieval_query = q
canonical_terms = []
for ent in qa.resolved_entities:
    c_name = ent.get("canonical_name")
    if c_name and c_name.lower() not in q.lower():
        canonical_terms.append(c_name)
if canonical_terms:
    retrieval_query = f"{q} {' '.join(canonical_terms)}"

candidate_chunks = cand_pipe.hybrid_retriever.search(
    retrieval_query,
    dense_k=dense_k,
    bm25_k=bm25_k,
    final_k=max(dense_k, bm25_k, target_final_k * 3)
)
print("Candidate chunks from hybrid:", len(candidate_chunks))

scored_candidates = cand_pipe.reranker.rerank(
    retrieval_query,
    candidate_chunks,
    top_k=len(candidate_chunks)
)
print("Scored chunks from rerank:", len(scored_candidates))

from rag_module.retrieval.query_analyzer import ClinicalIntent
if qa.candidate_entities and ClinicalIntent.COMPARISON not in qa.intents:
    target_entity_names = set(e.lower() for e in qa.candidate_entities)
    for res_ent in qa.resolved_entities:
        c_name = res_ent.get("canonical_name")
        if c_name:
            target_entity_names.add(c_name.lower())
        mono = res_ent.get("matched_monograph")
        if mono:
            target_entity_names.add(mono.lower())

    entity_matching = [
        c for c in scored_candidates
        if any(t in str(c.get("title", "")).lower() or t in str(c.get("text", "")).lower() for t in target_entity_names)
    ]
    print(f"Entity matching chunks count: {len(entity_matching)}")
    if len(entity_matching) >= 1:
        non_conflicting = [
            c for c in scored_candidates
            if c not in entity_matching and not any(
                sep in str(c.get("title", "")) for sep in [" - Indications", " - Dosage", " - Contraindications", " - Adverse Reactions"]
            )
        ]
        scored_candidates = entity_matching + non_conflicting

if budget.require_section_diversity and budget.target_sections and len(scored_candidates) > target_final_k:
    final_chunks = cand_pipe._select_section_diverse_chunks(
        scored_chunks=scored_candidates,
        target_sections=budget.target_sections,
        final_k=target_final_k
    )
else:
    final_chunks = scored_candidates[:target_final_k]

print(f"Final chunks count: {len(final_chunks)}")
for i, c in enumerate(final_chunks):
    print(f"  {i+1}: cid={c.get('chunk_id')} dense_score={c.get('dense_score')} fused={c.get('fused_score')} rerank={c.get('rerank_score')}")

should_abstain, abstention_msg = cand_pipe.guardrails.check_abstention(final_chunks)
grounding_decision = cand_pipe.evidence_policy.evaluate_evidence(q, final_chunks, retrieval_mode="hybrid")

print(f"should_abstain: {should_abstain}")
print(f"abstention_msg: {abstention_msg}")
print(f"grounding_decision.generation_allowed: {grounding_decision.generation_allowed}")
print(f"grounding_decision.reason_codes: {grounding_decision.reason_codes}")
