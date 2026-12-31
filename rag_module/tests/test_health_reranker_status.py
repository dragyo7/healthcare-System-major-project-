"""/health must not call a reranker that simply has not loaded yet a fallback (DEC-108)."""
from types import SimpleNamespace

import pytest

from rag_module.service import RAGService


@pytest.mark.parametrize("use,model,status", [(True, None, "loads_on_first_use"), (True, object(), "available"), (False, None, "disabled")])
def test_reranker_status(use, model, status):
    service = RAGService.__new__(RAGService)
    service.dense_retriever = service.bm25_retriever = service.hybrid_retriever = None
    service.reranker = SimpleNamespace(use_reranker=use, _model=model)
    service.config = SimpleNamespace(validate_active_artifacts=dict, USES_REAL_CORPUS=True, EMBEDDING_MODEL_NAME="m")
    assert service.get_health().reranker_status == status
