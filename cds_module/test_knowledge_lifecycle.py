"""
A source file goes through its whole life with the real tools (DEC-087): added from a saved page, published as
passages, answered by name and by another name, updated, and refused once edited by hand.
Runs in a temporary folder: data/knowledge_sources and data/corpus_real are not touched.
"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import add_knowledge_source  # noqa: E402
import build_real_corpus  # noqa: E402
from cds_module.label_answerer import LabelAnswerer  # noqa: E402

PAGE = """<html><head><title>Synthetic Fever</title><meta property="og:title" content="Synthetic Fever overview">
<meta name="cdc:last_updated" content="2026-01-01"></head><body><main>
<h2>Clinical features</h2><p>Synthetic fever causes a high temperature and a {rash} on the arms.</p>
<h2>Transmission</h2><p>It spreads through water contaminated by an infected person.</p>
<h2>Related pages</h2><p>Links that are page furniture and must not be quoted.</p>
</main></body></html>"""


class FirstK:
    def rerank(self, query, candidates, top_k):
        return candidates[:top_k]


@pytest.fixture
def sources(tmp_path, monkeypatch):
    monkeypatch.setattr(add_knowledge_source, "SOURCES", tmp_path / "sources")
    monkeypatch.setattr(build_real_corpus, "SOURCES", tmp_path / "sources")
    return tmp_path


def add(tmp_path, monkeypatch, rash="red rash"):
    page = tmp_path / "page.html"
    page.write_text(PAGE.format(rash=rash), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["add", f"https://example.test/synthetic-fever@{page}", "--topic", "Synthetic Fever",
                                      "--also", "Lab fever; SF", "--publisher", "Test Publisher", "--license", "Test only"])
    add_knowledge_source.main()
    return tmp_path / "sources" / "synthetic_fever.json"


def answerer():
    vocab = {"chunk_id": "v", "drug_name": "", "topic_name": "Vocabulary", "also_called": [], "section": "Overview",
             "title": "v", "raw_passage": "how does spread symptoms", "text": "v", "official_label": "v", "url": "u"}
    chunks = [{**c, "url": c["canonical_url"]} for c in build_real_corpus.source_chunks()]
    return LabelAnswerer(chunks + [vocab], FirstK()), chunks


def test_add_publish_answer_update_and_tamper(sources, monkeypatch):
    path = add(sources, monkeypatch)
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert [s["section"] for s in saved["pages"][0]["sections"]] == ["Symptoms", "Causes"]  # furniture dropped
    assert saved["also_called"] == ["Lab fever", "SF"] and saved["publisher"] == "Test Publisher"

    a, chunks = answerer()
    assert all(c["license"] == "Test only" and c["canonical_url"].startswith("https://example.test") for c in chunks)
    for question in ("How does synthetic fever spread?", "How does lab fever spread?"):
        r = a.answer(question)
        assert not r["abstained"] and "contaminated" in r["quotes"][0]["raw_passage"], question

    add(sources, monkeypatch, rash="purple rash")  # the publisher changed the page: add it again
    a, chunks = answerer()
    text = " ".join(c["raw_passage"] for c in chunks)
    assert "purple rash" in text and "red rash" not in text

    edited = path.read_text(encoding="utf-8").replace("purple rash", "no rash")
    path.write_text(edited, encoding="utf-8")
    with pytest.raises(AssertionError, match="edited after it was fetched"):
        list(build_real_corpus.source_chunks())
