# Clinical Knowledge Ingestion & Normalization Pipeline

> **Note (2027-01-01).** This describes the ingestion code of the retired template index. The passages the app searches are built by
> `scripts/build_real_corpus.py`; each step is listed in [`RAG_EVALUATION.md`](RAG_EVALUATION.md), section 2.

## 1. Overview
The Healthcare Clinical Decision Support (CDS-RAG) ingestion pipeline transforms raw, heterogeneous medical sources into normalized, deduplicated, and provenance-tracked knowledge documents and semantic chunks.

```mermaid
flowchart TD
    A[Authoritative Sources] -->|SPL JSON / XML| B[DailyMed Adapter]
    A -->|Topic JSON| C[MedlinePlus Adapter]
    A -->|Guideline JSON / PDF| D[ICMR Adapter]
    A -->|STG JSON| E[MoHFW Adapter]
    A -->|Concept Mappings| F[RxNorm Adapter]
    
    B --> G[BaseSourceAdapter Normalization]
    C --> G
    D --> G
    E --> G
    F --> G
    
    G --> H[KnowledgeDocument Validation & SHA-256 Fingerprinting]
    H --> I[Exact & Near Deduplication Engine]
    I --> J[Semantic Chunker - 250w / 35w overlap]
    J --> K[Source Manifest Generation & Persistence]
    K --> L[MultiSourceOrchestrator Combined Corpus]
    L --> M[IncrementalIndexer - FAISS + BM25]
```

## 2. Ingestion Stages

### Stage 1: Adapter Extraction & Normalization
Every source implements `BaseSourceAdapter` (`rag_module/ingestion/base_adapter.py`) and standardizes documents into `KnowledgeDocument` instances with mandatory fields:
- `document_id`: Deterministic unique identifier (e.g. `dailymed_<setid>_<section>`)
- `source_id`: Recognized authoritative source string (`DailyMed`, `MedlinePlus`, `ICMR`, `MoHFW_STG`, `RxNorm`, `openFDA`)
- `title`: Document or clinical section title
- `text`: Clean, sanitized clinical narrative
- `source_url`: Verifiable URL linking directly to the official regulatory or institutional publication
- `provenance_status`: Standardized status (`VERIFIED`, `UNVERIFIED`, `TEST_ONLY`, `HISTORICAL`)
- `authority_level`: Provenance tier (`tier_1_regulatory`, `tier_1_federal_research`, `tier_2_clinical_consensus`)
- `content_hash`: SHA-256 hash of title, section, and text

### Stage 2: Deduplication
1. **Exact Deduplication**: Documents with identical SHA-256 content hashes are eliminated immediately.
2. **Section Normalization**: Splitting drug monographs into discrete clinical sections (`Boxed Warning`, `Contraindications`, `Warnings & Precautions`, `Drug Interactions`, `Dosage & Administration`, `Use in Specific Populations`) ensures high-density semantic retrieval without intra-document chunk collisions.

### Stage 3: Semantic Chunking
- **Algorithm**: `SemanticChunker` preserves clinical section headers and metadata headers (`Drug: <name> Section: <sec>`).
- **Chunk Size**: Target 250 words per chunk with 35 words overlap.
- **Minimum Size Floor**: Chunks under 40 characters or 5 words are discarded to prevent vector hubness artifacts.

### Stage 4: Incremental Vector Synchronization
`IncrementalIndexer` (`rag_module/indexing/incremental_indexer.py`) computes a unique cache fingerprint:
$$\text{Fingerprint} = \text{SHA256}(\text{Text} \parallel \text{SourceID} \parallel \text{DocID} \parallel \text{ChunkID} \parallel \text{ModelName})$$
- Unchanged chunks reuse existing 384-dimensional dense vectors from `embeddings_cache.npz`.
- Only new or modified chunks are passed to `BGEEmbedder`, reducing re-indexing latency to milliseconds for incremental updates.
- Synchronizes the FAISS `IndexFlatIP` and BM25 lexical inverted index simultaneously.

## 3. Reproducibility Manifests
Every ingestion run produces an auditable `manifest.json` in `rag_module/data/artifacts/<source_id>/` and `rag_module/data/artifacts/combined/` documenting:
- Exact document and chunk counts
- Execution duration and timestamps
- Embedding model version and dimension
- Content hash summaries
- Sample provenance records
