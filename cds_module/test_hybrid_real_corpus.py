"""Topic questions and questions naming nothing are answered by hybrid search over the published passages (DEC-106)."""
import json

import pytest

from cds_module.label_answerer import RELEVANT, LabelAnswerer
from cds_module.models import CDSEvaluateRequest
from cds_module.orchestrator import CDSOrchestrator
from cds_module.test_label_answerer import chunk
from cds_module.test_medicine_pair_safety import NoRetrieval
from rag_module.config.rag_config import RAGConfig
from rag_module.retrieval import real_corpus


@pytest.fixture(scope="module")
def cds():
    return CDSOrchestrator(rag_pipeline=NoRetrieval())


def ask(cds, q, lang="en"):
    return cds.evaluate(CDSEvaluateRequest(clinical_query=q, language=lang))


@pytest.mark.parametrize("q,fact", [
    ("What causes gout?", "uric acid"), ("How is hepatitis B spread?", "blood"),
    ("Which vaccine protects against cervical cancer?", "hpv"), ("What happens during a heart attack?", "blood"),
])
def test_topic_question_quotes_passages_that_answer_it(cds, q, fact):
    r = ask(cds, q)
    assert r.pipeline_mode == "hybrid_quote" and not r.abstained and fact in r.answer.lower()
    assert 1 <= len(r.citations) <= 3
    for c in r.citations:
        assert c.text in r.answer and c.url.startswith("https://") and c.score >= RELEVANT


@pytest.mark.parametrize("q", ["What was my last creatinine result?", "Is there a free ICU bed in ward 3 right now?",
                               "How do I reset my portal password?", "What is the capital of Australia?"])
def test_question_no_passage_answers_is_refused(cds, q):
    r = ask(cds, q)
    assert r.abstained and not r.citations and not r.is_grounded


def test_a_named_medicine_is_still_answered_from_its_own_label(cds):
    r = ask(cds, "What are the contraindications of metformin?")
    assert r.pipeline_mode == "label_quote" and all("metformin" in c.title.lower() for c in r.citations)


def test_a_medicine_without_a_label_is_not_answered_from_a_similar_medicine(cds):
    """Gliclazide is named once in the corpus, so it is not an unknown word, but no passage is about it."""
    r = ask(cds, "What is the use of gliclazide?")
    assert r.abstained and not r.citations


@pytest.mark.parametrize("q,lang,title", [("What is hypertension?", "en", "High Blood Pressure"),
                                          ("मलेरिया कसा पसरतो?", "mr", "Malaria"), ("दम्यावर उपचार कसा केला जातो?", "mr", "Asthma")])
def test_topic_is_found_by_its_other_names_and_in_marathi(cds, q, lang, title):
    r = ask(cds, q, lang)
    assert not r.abstained and any(title in c.title for c in r.citations), [c.title for c in r.citations]


class Hits:
    def search(self, q, **_):
        return [chunk("t1", "Overview", "Dengue is spread by mosquitoes.", topic="Dengue")]


class Reranker:
    def __init__(self, score):
        self.score = score

    def rerank(self, q, chunks, top_k):
        return [dict(c, **({} if self.score is None else {"rerank_score": self.score})) for c in chunks[:top_k]]


@pytest.mark.parametrize("score,abstains", [(0.1, False), (-0.1, True), (None, True)])
def test_only_passages_the_reranker_calls_relevant_are_quoted(score, abstains):
    a = LabelAnswerer(Hits().search(""), Reranker(score), hybrid=Hits())
    assert a.answer("How is dengue spread?")["abstained"] is abstains  # None: the reranker failed to load


def test_the_app_uses_the_real_corpus_and_never_the_template_index():
    corpus = real_corpus.load()
    checks = RAGConfig(TEMPLATE_INDEX_ENABLED=False, CANDIDATE_INDEX_ENABLED=False).validate_active_artifacts()
    assert checks["corpus_mode"] == "real_corpus" and checks["counts_match"] and checks["metadata_count"] == len(corpus.chunks) > 40000
    assert corpus.embedded_on_load == 0, "stored vectors are out of date: run scripts/build_real_corpus.py"


def test_a_newly_published_passage_is_found_without_rebuilding_the_index(tmp_path):
    chunks = real_corpus.load().chunks[:200] + [chunk("new1", "Overview", "Zorvane fever is caused by a blue beetle.", topic="Zorvane Fever")]
    (tmp_path / "candidate_chunks.json").write_text(json.dumps(chunks), encoding="utf-8")
    try:
        published = real_corpus.load(tmp_path)
        assert published.embedded_on_load == 1
        assert published.hybrid.search("What causes Zorvane fever?", final_k=1)[0]["chunk_id"] == "new1"
        assert published.dense.search("fever from a blue beetle", top_k=1)[0][0] == 200
    finally:
        real_corpus.load()
