# Data Provenance, Governance & Traceability (Phase 24)

> **Update (2026-12-31, DEC-106).** The app no longer uses the 2,204-passage template index described in this document. All retrieval runs on the real passages in `data/corpus_real` (40,490: DailyMed 36,745, MedlinePlus 3,577, CDC 46, Government of India 122). The old index stays on disk only to reproduce earlier measurements.

## 1. Provenance Philosophy & Governance Model

In a Clinical Decision Support (CDS) system, algorithmic confidence is meaningless without **verifiable source grounding**. The system enforces a provenance hierarchy meant to reduce hallucinations, keep unverified data out of clinical workflows (not met by the frozen index, see the correction in section 2), and provide full auditability for regulatory and academic defense.

```
       ┌─────────────────────────────────────────────────────────┐
       │   Tier 1: Regulatory & Official Clinical Guidelines     │
       │   DailyMed SPL (FDA), MedlinePlus (NIH), RxNorm (NLM)   │
       │   ICMR Treatment Guidelines, MoHFW Standard Treatment  │
       └────────────────────────────┬────────────────────────────┘
                                    │
                                    ▼
       ┌─────────────────────────────────────────────────────────┐
       │      Tier 2: Peer-Reviewed Secondary Medical Knowledge  │
       │      PubMed Central, openFDA Pharmacovigilance          │
       └────────────────────────────┬────────────────────────────┘
                                    │
                                    ▼
       ┌─────────────────────────────────────────────────────────┐
       │         Tier 3: Experimental / Local Guidelines         │
       │         Institutional SOPs, Hospital Formulary          │
       └────────────────────────────┬────────────────────────────┘
                                    │
                                    ▼ [REJECTED FROM PRODUCTION CDS]
       ┌─────────────────────────────────────────────────────────┐
       │             Tier 4: Synthetic / Unverified Data         │
       │     Legacy toy CSVs, synthetic dialogues, unverified   │
       │     Status: goal, NOT met by the frozen index (sec. 2)  │
       └─────────────────────────────────────────────────────────┘
```

---

## 2. Ingested Datasets & Verification Catalog

### Frozen Golden Baseline (236 Chunks)
| Source Key | Authority / Agency | Verification Level | Document Count | Total Chunks | Access / License |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `DailyMed` | US Food & Drug Administration (FDA) / NLM | **Official Tier-1** | 25 monographs | 188 | US Public Domain |
| `MedlinePlus` | National Library of Medicine (NIH) | **Official Tier-1** | 10 topics | 16 | US Public Domain |
| `ICMR` | Indian Council of Medical Research | **Official Tier-1** | 8 guidelines | 8 | Official Indian Guidelines |
| `MoHFW_STG` | Ministry of Health & Family Welfare (India) | **Official Tier-1** | 4 guidelines | 4 | Official Indian Guidelines |
| `RxNorm` | National Library of Medicine (NLM) | **Official Tier-1** | 20 concepts | 20 | NLM UMLS Terms |
| **Total** | — | — | **67 Documents** | **236 Chunks** | Not verified against sources |

### Expanded Corpus (2,204 Chunks; read the correction below the table)
| Source Key | Authority / Agency | Verification Level | Document Count | Total Chunks | Valid Provenance |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `DailyMed` | US Food & Drug Administration (FDA) / NLM | Template summaries | 231 drugs (not full SPLs: see note) | 2,176 | Not verified against labels |
| `ICMR` | Indian Council of Medical Research | **Official Tier-1** | 8 guidelines | 8 | Typed by hand, not checked |
| `MoHFW_STG` | Ministry of Health & Family Welfare (India) | **Official Tier-1** | 4 guidelines | 4 | Typed by hand, not checked |
| `MedlinePlus` | National Library of Medicine (NIH) | **Official Tier-1** | 16 topics | 16 | Metadata complete; text not re-checked |
| **Total Expanded** | — | — | **259 Documents** | **2,204 Chunks** | **Metadata complete only; content not verified** |

> **Correction (2026-12-20, DEC-076).** These 2,176 "DailyMed" chunks are not label text. Each is a one-paragraph
> summary per label section (median 293 characters), written by `scratch/build_dailymed_200_dataset.py` from a
> template with computed set IDs (see the docstring of `scripts/build_real_corpus.py`). The real label text is in
> `data/corpus_real` (40,490 passages: 711 FDA labels, 1,014 MedlinePlus topics, 5 CDC pages, 5 Government of India guidelines), and medicine and topic questions
> are answered from it (DEC-076). The frozen index above is kept for the questions that name neither.

---

## 3. Provenance Verification Algorithm

Every chunk ingested into FAISS and BM25 carries strict metadata validated by `rag_module/knowledge/document_model.py` and `rag_module/safety/provenance_validator.py`:

```python
class ProvenanceValidator:
    @staticmethod
    def validate_evidence_item(item: Dict[str, Any]) -> ProvenanceValidationResult:
        """
        Validates that a chunk contains:
        1. Non-empty chunk ID and content
        2. Recognized authoritative source_id
        3. Authoritative publisher and source URL
        4. Section name or LOINC code
        5. Exact SHA-256 content hash
        """
        # Returns is_valid=True only if all fields meet strict criteria
```

### End-to-End Lineage Invariant
Every chunk follows this path. The hash proves a chunk was not changed after it was built, not that its text came from the named source:
$$\text{Source Document} \xrightarrow{\text{parse}} \text{Section} \xrightarrow{\text{chunk}} \text{Passage} \xrightarrow{\text{SHA-256}} \text{Hash} \xrightarrow{\text{BGE-small-en}} \mathbf{v} \in \mathbb{R}^{384} \xrightarrow{\text{FAISS}} \text{Index Position}$$

---

## 4. Cryptographic Integrity Hashes & Content Audit (Frozen RAG V2.10)

| Artifact Path | Format | Role | SHA-256 Checksum |
| :--- | :--- | :--- | :--- |
| `data/indices/production/index_v2.bin` & `rag_module/data/faiss_index/index_v2.bin` | Binary | Dense FAISS Vector Index (2,204 x 384) | `70c7b0f4ec73effe49a9478aa2c3d3748753e7379f92fe0578b3d82932a1c35f` |
| `data/indices/production/meta_v2.pkl` & `rag_module/data/faiss_index/meta_v2.pkl` | Pickle | Chunk Metadata & Clinical Taxonomies | `8e309931b87f8c944409839e4e44a39d3d213a992dd7bc3feeb6df7363e50d3e` |
| `data/indices/production/bm25_index.pkl` & `rag_module/data/faiss_index/bm25_index.pkl` | Pickle | Sparse Lexical Retrieval Index | `26330911f65a40b17f5165f655a5a6cff83786bfc77cdb1a18843137394caeca` |

* **Zero Orphan Vectors / Zero Duplicate Chunk IDs**: `ntotal = 2,204` (`DailyMed` 2,176, `MedlinePlus` 16, `ICMR` 8, `MoHFW` 4).
* **Unit Preservation**: Preserves metric units (`mg`, `mcg`, `g`, `mL`, `mg/dL`, `mmol/L`), dosing frequencies (`once daily`, `twice daily`), boxed warnings, and hepatic/renal qualifiers.

