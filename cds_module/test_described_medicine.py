"""Questions that describe a medicine without naming it: the medicine must be of that kind AND its label must say so (DEC-108)."""
import pytest

from cds_module.label_answerer import described, load
from cds_module.test_label_answerer import chunk


@pytest.fixture(scope="module")
def answerer():
    return load()


def medicines(found):
    return [c["drug_name"].lower() for c in found["quotes"]]


@pytest.mark.parametrize("q,right", [
    ("Which stop-smoking tablet can cause seizures?", "bupropion"),
    ("Which blood thinner is affected by foods rich in vitamin K?", "warfarin"),
    ("Which HIV medicine can cause a severe allergic reaction in people with a certain HLA gene?", "abacavir"),
])
def test_the_described_medicine_is_quoted_first(answerer, q, right):
    found = answerer.answer(q)
    assert found["reason"] == "described" and right in medicines(found)[0], medicines(found)
    assert len(set(medicines(found))) == len(found["quotes"]) <= 3  # one quote for each medicine


def test_a_medicine_for_something_else_is_not_quoted(answerer):
    """Levetiracetam's label mentions seizures, but it is not a stop-smoking tablet."""
    assert not {"levetiracetam", "alprazolam", "primidone"} & set(medicines(answerer.answer("Which stop-smoking tablet can cause seizures?")))


@pytest.mark.parametrize("q", ["Which cholesterol tablet makes adults taller?", "Which malaria medicine makes fingernails glow?",
                               "Which gout medicine did I take last year?"])
def test_an_untrue_description_is_refused(answerer, q):
    assert answerer.answer(q)["abstained"]


def test_when_no_medicine_fits_no_label_is_quoted(answerer, monkeypatch):
    """The ordinary search may still answer from a health topic, never from some other medicine's label."""
    monkeypatch.setattr(answerer.hybrid, "search", lambda q, **_: [
        chunk("x1", "Warnings & Precautions", "Statins make adults taller.", "Simvastatin"),
        chunk("x2", "Overview", "No cholesterol tablet makes adults taller.", topic="Statins")])
    monkeypatch.setattr(answerer, "by_description", lambda *_: [])
    monkeypatch.setattr(answerer.reranker, "rerank", lambda q, p, top_k: [dict(c, rerank_score=9.0) for c in p[:top_k]])
    assert [c["chunk_id"] for c in answerer.answer("Which cholesterol tablet makes adults taller?")["quotes"]] == ["x2"]


@pytest.mark.parametrize("q,parts", [
    ("Which gout medicine can cause a serious skin rash?", ("gout medicine", "can cause a serious skin rash")),
    ("Which water tablet can affect hearing?", ("diuretic", "can affect hearing")),
    ("Which medicines interact with warfarin?", None),  # no kind of medicine is described
    ("Which vaccine protects against cervical cancer?", None),
    ("Which side effects does metformin tablet have?", None),
    ("What is the dose of amoxicillin capsule for adults?", None),
    ("How is gout treated?", None),
])
def test_only_descriptions_of_a_kind_of_medicine_are_split(q, parts):
    assert described(q) == parts
