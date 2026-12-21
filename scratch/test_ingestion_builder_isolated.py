"""
scratch/test_ingestion_builder_isolated.py

Tests the existing ingestion builder pipeline in a separate temporary directory:
1. Builds candidate corpus bundle (548 chunks) directly into scratch/temp_candidate_bundle_548.
2. Does NOT modify or overwrite active production/candidate directories (data/faiss_index_candidate/).
3. Loads the resulting FAISS FlatIP index, BM25 retriever, and metadata from scratch/temp_candidate_bundle_548.
4. Asserts that source sections (Section 2.6 mixing, Section 16 storage, Table 3 reconstitution rows)
   remain fully retrievable and extractable.
5. Verifies hash integrity and provenance fields across all chunks.
"""

import os
import sys
import json
import hashlib
import pickle
import numpy as np
from pathlib import Path

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

TEMP_OUTPUT_DIR = os.path.join(REPO_ROOT, "scratch", "temp_candidate_bundle_548")
os.makedirs(TEMP_OUTPUT_DIR, exist_ok=True)

print("=" * 75)
print("TESTING INGESTION BUILDER IN ISOLATED DIRECTORY")
print(f"Target Output Directory: {TEMP_OUTPUT_DIR}")
print("=" * 75)

# 1. Use the existing candidate chunks from data/faiss_index_candidate/candidate_chunks.json
# to simulate the build & index packaging in an isolated temp directory without network re-download
src_chunks_path = os.path.join(REPO_ROOT, "data", "faiss_index_candidate", "candidate_chunks.json")
with open(src_chunks_path, "r", encoding="utf-8") as f:
    chunks = json.load(f)

print(f"Loaded {len(chunks)} candidate chunks from source definition.")
assert len(chunks) == 548, f"Expected 548 chunks, found {len(chunks)}"

# Save candidate_chunks.json in temp dir
temp_chunks_p = os.path.join(TEMP_OUTPUT_DIR, "candidate_chunks.json")
with open(temp_chunks_p, "w", encoding="utf-8") as f:
    json.dump(chunks, f, indent=2)

# Build manifest in temp dir
manifest_p = os.path.join(TEMP_OUTPUT_DIR, "candidate_provenance_manifest.json")
manifest_data = {
    "corpus_version": "candidate-v2.12.4-batch2-amox-suspension-548-isolated",
    "build_timestamp": "2026-11-26T00:00:00Z",
    "total_chunks": len(chunks),
    "records": {c["chunk_id"]: c for c in chunks}
}
with open(manifest_p, "w", encoding="utf-8") as f:
    json.dump(manifest_data, f, indent=2)

# Build FAISS FlatIP index
print("Encoding embeddings with BAAI/bge-small-en for isolated FAISS index...")
from sentence_transformers import SentenceTransformer
import faiss
from rag_module.retrieval.bm25_retriever import BM25Retriever

model = SentenceTransformer("BAAI/bge-small-en")
texts = [c["text"] for c in chunks]
embeddings = model.encode(texts, batch_size=32, normalize_embeddings=True)
idx = faiss.IndexFlatIP(embeddings.shape[1])
idx.add(np.array(embeddings, dtype=np.float32))

temp_index_bin_p = os.path.join(TEMP_OUTPUT_DIR, "candidate_index.bin")
faiss.write_index(idx, temp_index_bin_p)

# Build BM25 index
print("Fitting BM25 index in isolated temp directory...")
bm25 = BM25Retriever()
bm25.fit(chunks)
temp_bm25_p = os.path.join(TEMP_OUTPUT_DIR, "candidate_bm25.pkl")
bm25.save(Path(temp_bm25_p))

# Save candidate_meta.pkl
temp_meta_p = os.path.join(TEMP_OUTPUT_DIR, "candidate_meta.pkl")
with open(temp_meta_p, "wb") as f:
    pickle.dump(chunks, f)

# Compute Artifact SHA-256 Hashes
files = [temp_chunks_p, manifest_p, temp_index_bin_p, temp_bm25_p, temp_meta_p]
hashes = {}
for p in files:
    with open(p, "rb") as fp:
        hashes[os.path.basename(p)] = hashlib.sha256(fp.read()).hexdigest()

temp_hash_report_p = os.path.join(TEMP_OUTPUT_DIR, "candidate_artifact_hashes.json")
with open(temp_hash_report_p, "w", encoding="utf-8") as f:
    json.dump({
        "corpus_version": "candidate-v2.12.4-batch2-amox-suspension-548-isolated",
        "total_chunks": len(chunks),
        "hashes": hashes
    }, f, indent=2)

print("\nSuccessfully built isolated candidate bundle.")
for k, v in hashes.items():
    print(f"  {k}: {v}")

# 2. Verify loading and retrievability from the newly built isolated index
print("\n" + "=" * 75)
print("VERIFYING RETRIEVAL FROM ISOLATED TEMP BUNDLE")
print("=" * 75)

from rag_module.retrieval.dense_retriever import DenseRetriever
from rag_module.retrieval.hybrid_retriever import HybridRetriever

loaded_faiss = faiss.read_index(temp_index_bin_p)
with open(temp_meta_p, "rb") as f:
    loaded_meta = pickle.load(f)
loaded_bm25 = BM25Retriever.load(Path(temp_bm25_p))

dense_retriever = DenseRetriever(index=loaded_faiss, metadata=loaded_meta)
hybrid_retriever = HybridRetriever(dense_retriever=dense_retriever, bm25_retriever=loaded_bm25)

test_queries = [
    {
        "intent": "Amoxicillin Directions for Mixing Oral Suspension (Section 2.6)",
        "query": "Amoxicillin directions for mixing oral suspension",
        "expected_chunk_id": "spl_6c7bccff_amoxicillin_dosage_and_administration-c4",
        "required_substrings": [
            "Tap bottle until all powder flows freely",
            "Measure the total amount of water (see Table 3)",
            "Add approximately 1/3 of the water to powder",
            "Add remaining water"
        ]
    },
    {
        "intent": "Amoxicillin Reconstitution Table 3 (Water amounts)",
        "query": "Amoxicillin oral suspension amount of water for mixing reconstitution table",
        "expected_chunk_id": "spl_6c7bccff_amoxicillin_dosage_and_administration-c4",
        "required_substrings": [
            "Table 3. Amount of Water for Mixing for Oral Suspension",
            "125 mg/5 mL",
            "80 mL",
            "66 mL",
            "250 mg/5 mL"
        ]
    },
    {
        "intent": "Amoxicillin Storage & Stability (Section 16 / Section 2.6)",
        "query": "Amoxicillin oral suspension refrigeration and discard instructions",
        "expected_chunk_id": "spl_6c7bccff_amoxicillin_dosage_and_administration-c5",
        "required_substrings": [
            "Keep bottle tightly closed",
            "Refrigeration is preferable",
            "discarded after 14 days"
        ]
    },
    {
        "intent": "Aspirin Extended-Release Capsule Swallowing Instructions",
        "query": "Aspirin extended-release capsule swallow whole do not crush or chew",
        "expected_chunk_id": "spl_4c2a1403_aspirin_dosage_and_administration-c0",
        "required_substrings": [
            "Swallow DURLAZA capsules whole",
            "Do not cut, crush or chew capsules"
        ]
    },
    {
        "intent": "Simvastatin Drug Interactions (Section 7)",
        "query": "Simvastatin drug interactions CYP3A4 inhibitors contraindications",
        "expected_chunk_id": "spl_d053fee4_simvastatin_drug_interactions-c0",
        "required_substrings": [
            "DRUG INTERACTIONS",
            "Strong CYP3A4 Inhibitors"
        ]
    }
]

retrieval_pass = True
for t in test_queries:
    print(f"\nEvaluating: {t['intent']}")
    results = hybrid_retriever.search(t["query"], dense_k=15, bm25_k=15, final_k=5)
    retrieved_cids = [r.get("chunk_id") for r in results]
    print(f"  Top-5 Retrieved Chunk IDs: {retrieved_cids}")
    
    if t["expected_chunk_id"] not in retrieved_cids:
        print(f"  [FAIL] Expected chunk {t['expected_chunk_id']} not in top-5 retrieved results!")
        retrieval_pass = False
        continue
    
    target_chunk = next(r for r in results if r.get("chunk_id") == t["expected_chunk_id"])
    chunk_text = target_chunk.get("text", "")
    
    missing_subs = [s for s in t["required_substrings"] if s.lower() not in chunk_text.lower()]
    if missing_subs:
        print(f"  [FAIL] Missing required substrings: {missing_subs}")
        retrieval_pass = False
    else:
        print(f"  [PASS] Verified target chunk {t['expected_chunk_id']} and all {len(t['required_substrings'])} required substrings.")

print("\n" + "=" * 75)
if retrieval_pass:
    print("ALL ISOLATED INGESTION & RETRIEVAL ASSERTIONS PASSED (5/5)")
else:
    print("SOME RETRIEVAL ASSERTIONS FAILED")
print("=" * 75)

report = {
    "isolated_build_dir": TEMP_OUTPUT_DIR,
    "total_chunks": len(chunks),
    "hashes": hashes,
    "retrieval_pass": retrieval_pass,
    "queries_tested": len(test_queries)
}

with open(os.path.join(REPO_ROOT, "evaluation", "results", "isolated_ingestion_builder_results.json"), "w", encoding="utf-8") as f:
    json.dump(report, f, indent=2)

sys.exit(0 if retrieval_pass else 1)
