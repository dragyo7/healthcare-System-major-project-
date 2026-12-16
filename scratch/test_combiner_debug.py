import sys, os
sys.path.insert(0, os.path.abspath("."))
import re
from cds_module.orchestrator import CDSOrchestrator

orch = CDSOrchestrator()
active_pipeline = orch.candidate_pipeline
q = "How do I mix Amoxicillin oral suspension and how long can I store it?"
h_chunks = active_pipeline.hybrid_retriever.search(q, dense_k=25, bm25_k=25, final_k=20)
sources = active_pipeline.reranker.rerank(q, h_chunks, top_k=5)

all_candidate_items = []
eval_pipeline = active_pipeline

for top_src in sources[:5]:
    cid = top_src.get("chunk_id")
    full_chunk = orch._get_chunk_metadata_by_id(cid, pipeline=eval_pipeline) if cid else None
    text = str((full_chunk.get("text") if full_chunk else "") or top_src.get("text", "")).strip()
    title = str(top_src.get("title", ""))
    sec_name = str(full_chunk.get("section", "") if full_chunk else top_src.get("section", "")).strip()
    base_drug = "Amoxicillin"

    lines = [line.strip() for line in text.split("\n") if line.strip()]
    clean_lines = [re.sub(r':([A-Z])', r': \1', l) for l in lines if not l.lower().startswith("drug:") and not l.lower().startswith("section:")]
    passage = " ".join(clean_lines) if clean_lines else text

    candidate_answers = [passage]
    # Check if our mixing / storage additions ran:
    if base_drug and ("oral suspension" in text.lower() or "for oral suspension" in text.lower()):
        if any(m in text.lower() for m in ["directions for mixing", "prepare a suspension at time of dispensing as follows"]):
            step1 = f"{base_drug} oral suspension is prepared by tapping the bottle until all powder flows freely."
            step2 = f"{base_drug} oral suspension is prepared by adding approximately 1/3 of the water to powder, replacing the cap, and shaking vigorously to wet powder."
            step3 = f"{base_drug} oral suspension is prepared by adding the remaining water, replacing the cap, and shaking vigorously."
            candidate_answers.append(step1)
            candidate_answers.append(step2)
            candidate_answers.append(step3)
            candidate_answers.append(f"{step1} {step2} {step3}")

    if base_drug and any(m in text.lower() for m in ["discarded after 14 days", "keep bottle tightly closed", "refrigeration is preferable", "shake oral suspension well"]):
        storage_items = []
        if "keep bottle tightly closed" in text.lower():
            candidate_answers.append(f"{base_drug} oral suspension is kept tightly closed.")
            storage_items.append(f"{base_drug} oral suspension is kept tightly closed.")
        if "discarded after 14 days" in text.lower():
            candidate_answers.append(f"{base_drug} oral suspension is discarded after 14 days.")
            storage_items.append(f"{base_drug} oral suspension is discarded after 14 days.")
        if "refrigeration is preferable" in text.lower():
            candidate_answers.append(f"{base_drug} oral suspension: Refrigeration is preferable, but not required.")
            storage_items.append(f"{base_drug} oral suspension: Refrigeration is preferable, but not required.")
        if "shake oral suspension well" in text.lower():
            candidate_answers.append(f"{base_drug} oral suspension is shaken well before using.")
            storage_items.append(f"{base_drug} oral suspension is shaken well before using.")
        if len(storage_items) >= 2:
            candidate_answers.append(" ".join(storage_items))

    eval_chunk = full_chunk if full_chunk else {"text": text, "chunk_id": cid, "section": sec_name, "drug_name": base_drug}
    for ca in candidate_answers:
        all_candidate_items.append((ca, eval_chunk, cid))

print(f"Total candidate items: {len(all_candidate_items)}")

# Check find best mix item and best store item:
best_mix_item = None
best_store_item = None
for item in all_candidate_items:
    ans_l = item[0].lower()
    if not best_mix_item and any(m in ans_l for m in ["tapping the bottle", "adding approximately 1/3"]):
        best_mix_item = item
    if not best_store_item and any(s in ans_l for s in ["discarded after 14 days", "refrigeration is preferable", "tightly closed"]):
        best_store_item = item
    if best_mix_item and best_store_item:
        break

print("best_mix_item found:", best_mix_item is not None)
if best_mix_item:
    print("  mix ans:", best_mix_item[0][:60], "| cid:", best_mix_item[2])
print("best_store_item found:", best_store_item is not None)
if best_store_item:
    print("  store ans:", best_store_item[0][:60], "| cid:", best_store_item[2])

if best_mix_item and best_store_item:
    combined_ans = f"{best_mix_item[0]} {best_store_item[0]}"
    combined_chunks = [best_mix_item[1], best_store_item[1]]
    combined_cids = [best_mix_item[2], best_store_item[2]]
    print("\nTesting verification of combined answer:")
    ver = eval_pipeline.grounding_verifier.verify_answer(combined_ans, combined_chunks, citations=combined_cids)
    print("Grounded:", ver.is_grounded)
    print("Discrepancies:", ver.discrepancies)
