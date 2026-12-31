"""
Centralized Configuration for RAG Module V2.
Path-robust, environment-aware configuration dataclass.
"""
from dataclasses import dataclass, field
from pathlib import Path
import os


@dataclass
class RAGConfig:
    # Base Directories (Resolved dynamically to eliminate working-directory dependency)
    BASE_DIR: Path = field(default_factory=lambda: Path(__file__).resolve().parent.parent)
    DATA_DIR: Path = field(default_factory=lambda: Path(__file__).resolve().parent.parent / "data")
    
    # Raw Data Sources
    RAW_DATA_DIR: Path = field(default_factory=lambda: Path(__file__).resolve().parent.parent / "data" / "medquad")
    MEDQUAD_DIR: Path = field(default_factory=lambda: Path(__file__).resolve().parent.parent / "data" / "medquad")
    ARTIFACTS_DIR: Path = field(default_factory=lambda: Path(__file__).resolve().parent.parent / "data" / "artifacts")
    CLEAN_CORPUS_V1_PATH: Path = field(default_factory=lambda: Path(__file__).resolve().parent.parent / "data" / "clean_corpus.json")
    CLEAN_CORPUS_V2_PATH: Path = field(default_factory=lambda: Path(__file__).resolve().parent.parent / "data" / "clean_corpus_v2.json")
    
    # Vector Index & Metadata Paths
    CANDIDATE_INDEX_ENABLED: bool = field(
        default_factory=lambda: os.getenv("RAG_USE_CANDIDATE_INDEX", "0").lower() in ("1", "true", "yes") or
                                os.getenv("USE_CANDIDATE_CORPUS", "0").lower() in ("1", "true", "yes")
    )
    # The old 2,204-passage template index. Only for reproducing old tests and measurements; the app never uses it (DEC-106).
    TEMPLATE_INDEX_ENABLED: bool = field(
        default_factory=lambda: os.getenv("RAG_USE_TEMPLATE_INDEX", "0").lower() in ("1", "true", "yes")
    )
    FAISS_INDEX_DIR: Path = field(default_factory=lambda: Path(__file__).resolve().parent.parent / "data" / "faiss_index")
    FAISS_INDEX_PATH: Path = field(default_factory=lambda: Path(__file__).resolve().parent.parent / "data" / "faiss_index" / "index_v2.bin")
    METADATA_PATH: Path = field(default_factory=lambda: Path(__file__).resolve().parent.parent / "data" / "faiss_index" / "meta_v2.pkl")
    METADATA_JSON_PATH: Path = field(default_factory=lambda: Path(__file__).resolve().parent.parent / "data" / "faiss_index" / "meta_v2.json")
    BM25_INDEX_PATH: Path = field(default_factory=lambda: Path(__file__).resolve().parent.parent / "data" / "faiss_index" / "bm25_index.pkl")
    MANIFEST_PATH: Path = field(default_factory=lambda: Path(__file__).resolve().parent.parent / "data" / "manifests" / "production_index_manifest.json")

    @property
    def USES_REAL_CORPUS(self) -> bool:
        """The default: retrieval runs on data/corpus_real, loaded by rag_module/retrieval/real_corpus.py."""
        return not (self.CANDIDATE_INDEX_ENABLED or self.TEMPLATE_INDEX_ENABLED)

    def __post_init__(self):
        # Configure candidate corpus paths when explicitly opted in
        if self.CANDIDATE_INDEX_ENABLED:
            repo_root = self.BASE_DIR.parent
            candidate_dir = repo_root / "data" / "faiss_index_candidate"
            self.FAISS_INDEX_DIR = candidate_dir
            self.FAISS_INDEX_PATH = candidate_dir / "candidate_index.bin"
            self.METADATA_PATH = candidate_dir / "candidate_meta.pkl"
            self.METADATA_JSON_PATH = candidate_dir / "candidate_chunks.json"
            self.BM25_INDEX_PATH = candidate_dir / "candidate_bm25.pkl"
            self.MANIFEST_PATH = candidate_dir / "candidate_provenance_manifest.json"

    def validate_active_artifacts(self) -> dict:
        """
        Validates the loaded corpus artifacts fail-closed.
        Ensures index, metadata, BM25, and manifest exist and agree on vector count.
        """
        if self.USES_REAL_CORPUS:
            import json
            from rag_module.retrieval import real_corpus
            corpus = real_corpus.load()
            manifest = real_corpus.CORPUS / "candidate_provenance_manifest.json"
            total = json.loads(manifest.read_text(encoding="utf-8"))["total_chunks"] if manifest.exists() else None
            count = corpus.dense.index.ntotal if corpus else 0
            return {
                "faiss_exists": bool(corpus), "metadata_exists": bool(corpus), "bm25_exists": bool(corpus),
                "manifest_exists": manifest.exists(), "metadata_count": count, "manifest_count": total,
                "counts_match": bool(corpus) and count == len(corpus.chunks) == corpus.bm25.corpus_size == total,
                "corpus_mode": "real_corpus"
            }
        checks = {
            "faiss_exists": self.FAISS_INDEX_PATH.exists(),
            "metadata_exists": self.METADATA_PATH.exists(),
            "bm25_exists": self.BM25_INDEX_PATH.exists(),
            "manifest_exists": self.MANIFEST_PATH.exists(),
            "counts_match": False,
            "corpus_mode": "candidate" if self.CANDIDATE_INDEX_ENABLED else "production_frozen"
        }
        if not (checks["faiss_exists"] and checks["metadata_exists"] and checks["bm25_exists"]):
            if self.CANDIDATE_INDEX_ENABLED:
                raise RuntimeError(f"Candidate corpus opt-in failed closed: missing artifact at {self.FAISS_INDEX_DIR}")
            return checks

        import pickle
        try:
            with open(self.METADATA_PATH, "rb") as f:
                meta = pickle.load(f)
            meta_count = len(meta)
            checks["metadata_count"] = meta_count

            # If manifest exists, verify count alignment
            if checks["manifest_exists"]:
                import json
                with open(self.MANIFEST_PATH, "r", encoding="utf-8") as f:
                    manifest = json.load(f)
                manifest_count = manifest.get("total_chunks") or manifest.get("total_vectors") or manifest.get("total_records")
                checks["manifest_count"] = manifest_count
                checks["counts_match"] = (manifest_count is None or manifest_count == meta_count)
            else:
                checks["counts_match"] = True
        except Exception as e:
            if self.CANDIDATE_INDEX_ENABLED:
                raise RuntimeError(f"Candidate corpus verification failed: {e}")
            checks["counts_match"] = False

        return checks
    
    # Chunking Parameters
    CHUNK_SIZE_WORDS: int = 250
    CHUNK_OVERLAP_WORDS: int = 35
    MIN_CHUNK_CHAR_LEN: int = 40
    
    # Embedding Model
    EMBEDDING_MODEL_NAME: str = "BAAI/bge-small-en"
    EMBEDDING_DIMENSION: int = 384
    QUERY_INSTRUCTION_PREFIX: str = "Represent this sentence for searching relevant passages: "
    NORMALIZE_EMBEDDINGS: bool = True
    EMBEDDING_BATCH_SIZE: int = 32
    
    # Retrieval Parameters
    DENSE_CANDIDATE_K: int = 20
    BM25_CANDIDATE_K: int = 20
    HYBRID_RRF_K: int = 60
    FINAL_TOP_K: int = 3
    SIMILARITY_THRESHOLD: float = 0.55  # Minimum cosine similarity for acceptance
    
    # Reranker Model
    RERANKER_MODEL_NAME: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    USE_RERANKER: bool = True
    
    # LLM Generation Parameters
    GENERATOR_MODEL_NAME: str = "TinyLlama/TinyLlama-1.1B-Chat-v1.0"
    MAX_NEW_TOKENS: int = 90
    TEMPERATURE: float = 0.2
    TOP_P: float = 0.9
    REPETITION_PENALTY: float = 1.15
    MAX_CONTEXT_TOKENS: int = 1500
    
    # Safety & Guardrails
    ENABLE_SAFETY_GUARDRAILS: bool = True
    ENABLE_EMERGENCY_TRIAGE: bool = True
    ENABLE_ABSTENTION: bool = True


# Global default instance
DEFAULT_CONFIG = RAGConfig()
