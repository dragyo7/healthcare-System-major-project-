"""
The published passages (data/corpus_real) with their dense and BM25 retrievers, loaded once and shared (DEC-106).

The Knowledge module publishes candidate_chunks.json only, so nothing here trusts a stored index to be up to date:
BM25 is rebuilt from the passages (seconds), and dense vectors are looked up by each passage's SHA-256. Passages without a stored
vector are embedded on load. Rebuild the stored vectors with scripts/build_real_corpus.py.
"""
import hashlib
import json
import logging
import os
import threading
from pathlib import Path
from typing import Any, Dict, List, NamedTuple, Optional

import faiss
import numpy as np

from rag_module.config.rag_config import DEFAULT_CONFIG
from rag_module.embeddings.bge_embedder import BGEEmbedder
from rag_module.retrieval.bm25_retriever import BM25Retriever
from rag_module.retrieval.dense_retriever import DenseRetriever
from rag_module.retrieval.hybrid_retriever import HybridRetriever

logger = logging.getLogger(__name__)
BUILT = Path(__file__).resolve().parents[2] / "data" / "corpus_real"  # where the stored vectors live
_DATA = os.getenv("KNOWLEDGE_DATA_ROOT")
CORPUS = Path(_DATA) / "corpus_real" if _DATA else BUILT
INDEX, INDEX_HASHES = "candidate_index.bin", "candidate_index_sha256.json"

_lock = threading.Lock()
_loaded: Optional["RealCorpus"] = None
_key: Any = None


class RealCorpus(NamedTuple):
    chunks: List[Dict[str, Any]]
    dense: DenseRetriever
    bm25: BM25Retriever
    hybrid: HybridRetriever
    embedded_on_load: int


def passage_hash(chunk: Dict[str, Any]) -> str:
    return hashlib.sha256(chunk["text"].encode()).hexdigest()


def _vectors(chunks: List[Dict[str, Any]]) -> tuple[np.ndarray, int]:
    hashes = [passage_hash(c) for c in chunks]
    vectors = np.zeros((len(chunks), DEFAULT_CONFIG.EMBEDDING_DIMENSION), dtype=np.float32)
    stored = json.loads((BUILT / INDEX_HASHES).read_text(encoding="utf-8"))
    index = faiss.read_index(str(BUILT / INDEX))
    if index.ntotal != len(stored) or index.d != vectors.shape[1]:
        raise ValueError(f"{INDEX} and {INDEX_HASHES} do not match: rerun scripts/build_real_corpus.py")
    row = {h: i for i, h in enumerate(stored)}
    known = [i for i, h in enumerate(hashes) if h in row]
    if known:
        vectors[known] = index.reconstruct_batch(np.array([row[hashes[i]] for i in known], dtype=np.int64))
    missing = [i for i, h in enumerate(hashes) if h not in row]
    if missing:
        logger.info("Embedding %d passages that have no stored vector", len(missing))
        vectors[missing] = BGEEmbedder.get_instance().encode_documents(
            [chunks[i]["text"] for i in missing], show_progress_bar=False)
    return vectors, len(missing)


def load(corpus: Optional[Path] = None) -> Optional[RealCorpus]:
    """The published corpus, reloaded only when its file changes. None when it or its index is not built on this machine."""
    global _loaded, _key
    path = (corpus or CORPUS) / "candidate_chunks.json"
    if not (path.exists() and (BUILT / INDEX).exists() and (BUILT / INDEX_HASHES).exists()):
        logger.error("No hybrid search: build %s with scripts/build_real_corpus.py", BUILT / INDEX)
        return None  # embedding all 40,000 passages while the app starts would hang it
    with _lock:
        key = (str(path), path.stat().st_mtime_ns)
        if key != _key:
            with open(path, encoding="utf-8") as f:
                chunks = json.load(f)
            vectors, embedded = _vectors(chunks)
            index = faiss.IndexFlatIP(vectors.shape[1])
            index.add(vectors)
            bm25 = BM25Retriever()
            bm25.fit(chunks)
            bm25.search("fever")  # builds its inverted index; the per-passage counts are not needed after that
            bm25.doc_term_freqs = []
            dense = DenseRetriever(index=index, metadata=chunks)
            _loaded, _key = RealCorpus(chunks, dense, bm25, HybridRetriever(dense, bm25), embedded), key
        return _loaded


def keep_current(owner: Any) -> Any:
    """Point a long-lived pipeline or service at the passages published now."""
    if owner.config.USES_REAL_CORPUS:
        try:
            corpus = load()
        except Exception:  # noqa: BLE001 - a half-written release: keep serving what is loaded
            logger.exception("Reloading the published passages failed; still serving the previous version")
            corpus = None
        if corpus and owner.dense_retriever is not corpus.dense:
            owner.dense_retriever, owner.bm25_retriever, owner.hybrid_retriever = corpus.dense, corpus.bm25, corpus.hybrid
    return owner
