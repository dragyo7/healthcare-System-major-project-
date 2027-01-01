"""A reranker that fails must be visible, and its unranked passages are not quoted (N12)."""
from types import SimpleNamespace

from cds_module.label_answerer import LabelAnswerer
from rag_module.reranking.cross_encoder_reranker import CrossEncoderReranker
from rag_module.service import RAGService

LABEL = [{"chunk_id": f"w{i}", "section": "Warnings & Precautions", "raw_passage": f"Warfarin warning {i}.", "text": f"Warfarin warning {i}.",
          "title": "Warfarin", "drug_name": "Warfarin", "official_label": "DailyMed", "url": "https://dailymed.nlm.nih.gov/x"} for i in range(5)]


class Model:
    fail = True

    def predict(self, pairs):
        if self.fail:
            raise RuntimeError("out of memory")
        return [1.0] * len(pairs)


def status(reranker):
    service = RAGService.__new__(RAGService)
    service.dense_retriever = service.bm25_retriever = service.hybrid_retriever = None
    service.reranker = reranker
    service.config = SimpleNamespace(validate_active_artifacts=dict, USES_REAL_CORPUS=True, EMBEDDING_MODEL_NAME="m")
    return service.get_health().reranker_status


def test_failure_is_reported_not_quoted_and_clears():
    reranker = CrossEncoderReranker(use_reranker=True)
    reranker._model = Model()
    answerer = LabelAnswerer(LABEL, reranker)
    found = answerer.answer("Is warfarin safe?")
    assert (found["abstained"], found["reason"], found["quotes"]) == (True, "ranking_failed", [])
    assert status(reranker) == "failed"
    reranker._model.fail = False
    assert not answerer.answer("Is warfarin safe?")["abstained"]
    assert status(reranker) == "available"


def test_a_model_that_cannot_load_is_not_called_disabled():
    reranker = CrossEncoderReranker(model_name="Z:/no/such/model", use_reranker=True)
    assert reranker.rerank("q", LABEL, top_k=2) == LABEL[:2]
    assert status(reranker) == "failed"
