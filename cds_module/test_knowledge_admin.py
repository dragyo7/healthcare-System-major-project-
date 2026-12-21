"""
Knowledge releases (DEC-089) with the real tools on a copy of the corpus in a temporary folder:
a draft is never served, publication is checked before anything moves, a failed publication changes nothing,
rollback restores the earlier inputs, and the gateway reloads published files without a restart.
"""
import json
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_real_corpus  # noqa: E402
import knowledge_admin as ka  # noqa: E402

REAL = ROOT / "data" / "corpus_real"
PAGE = """<html><head><meta property="og:title" content="Synthetic Fever"><meta name="cdc:last_updated" content="2026-01-01">
</head><body><main><h2>Clinical features</h2><p>Synthetic fever causes a high temperature and a {rash} on the arms.</p>
<h2>Transmission</h2><p>It spreads through water contaminated by an infected person.</p></main></body></html>"""
needs_corpus = pytest.mark.skipif(not (REAL / "candidate_chunks.json").exists() or not build_real_corpus.TOPICS_XML.exists(),
                                  reason="the real corpus is not built on this machine")


@pytest.fixture
def data(tmp_path, monkeypatch):
    (tmp_path / "corpus_real").mkdir()
    for name in ("candidate_chunks.json", "candidate_provenance_manifest.json"):
        shutil.copy2(REAL / name, tmp_path / "corpus_real" / name)
    shutil.copytree(ROOT / "data" / "knowledge_sources", tmp_path / "knowledge_sources")
    shutil.copy2(ROOT / "scripts" / "corpus_drug_names.txt", tmp_path / "corpus_drug_names.txt")
    for name, sub in [("SOURCES", "knowledge_sources"), ("CORPUS", "corpus_real"), ("NAMES", "corpus_drug_names.txt"),
                      ("DRAFTS", "knowledge_drafts"), ("VERSIONS", "knowledge_versions"), ("STAGING", "knowledge_staging")]:
        monkeypatch.setattr(ka, name, tmp_path / sub)
    monkeypatch.setattr(build_real_corpus, "SOURCES", tmp_path / "knowledge_sources")
    return tmp_path


def draft(data, pid="1", license="Public domain (test page)", rash="red rash"):
    page = data / f"page{pid}.html"
    page.write_text(PAGE.format(rash=rash), encoding="utf-8")
    return ka.draft_source(SimpleNamespace(id=pid, url="https://example.test/synthetic-fever", html=str(page),
                                           topic="Synthetic Fever", also="Lab fever", publisher="Test Publisher", license=license))


def served(data):
    return (data / "corpus_real" / "candidate_chunks.json").read_bytes(), (data / "corpus_drug_names.txt").read_bytes()


@needs_corpus
def test_draft_publish_fail_and_rollback(data, monkeypatch):
    before = served(data)
    assert draft(data)["pages"][0]["sections"] == 2
    assert served(data) == before  # a draft is not served
    assert ka.validate_source(SimpleNamespace(id="1"))["valid"]
    assert not ka.validate_source(SimpleNamespace(id="1"))["errors"]
    draft(data, pid="2", license="All rights reserved")
    assert any("licence" in e for e in ka.validate_source(SimpleNamespace(id="2"))["errors"])
    alias = ka.validate_alias(SimpleNamespace(medicine="acetaminophen", aliases="Crocintest"))
    assert alias["valid"] and alias["medicine"] == "Acetaminophen"
    assert not ka.validate_alias(SimpleNamespace(medicine="Acetaminophen", aliases="paracetamol"))["valid"]  # known already

    changes = data / "changes.json"
    changes.write_text(json.dumps([{"proposal_id": "1", "kind": "source"},
                                   {"proposal_id": "3", "kind": "medicine_alias", "medicine": "Acetaminophen",
                                    "aliases": ["Crocintest"]}]), encoding="utf-8")
    out = ka.publish(SimpleNamespace(version="1", changes=str(changes)))
    assert out["rebuilt_passages"] and (data / "knowledge_versions" / "0").exists()
    chunks = json.loads((data / "corpus_real" / "candidate_chunks.json").read_text(encoding="utf-8"))
    mine = [c for c in chunks if c["document_id"] == "Source_synthetic_fever"]
    assert mine and all(c["license"] == "Public domain (test page)" and c["retrieved"] for c in mine)
    assert "Acetaminophen = paracetamol; Crocintest" in (data / "corpus_drug_names.txt").read_text(encoding="utf-8")
    published = served(data)

    # A draft edited after review is refused, and nothing moves
    path = ka.draft_file("1")
    src = json.loads(path.read_text(encoding="utf-8"))
    src["pages"][0]["sections"][0]["text"] += " Edited by hand."
    path.write_text(json.dumps(src), encoding="utf-8")
    changes.write_text(json.dumps([{"proposal_id": "1", "kind": "source"}]), encoding="utf-8")
    with pytest.raises(ka.Refused):
        ka.publish(SimpleNamespace(version="2", changes=str(changes)))
    assert served(data) == published and not (data / "knowledge_versions" / "2").exists()

    # A release that fails the corpus check changes nothing either
    draft(data, pid="4", rash="blue rash")
    changes.write_text(json.dumps([{"proposal_id": "4", "kind": "source"}]), encoding="utf-8")
    with monkeypatch.context() as m:
        m.setattr(build_real_corpus, "check", lambda chunks, labels: (_ for _ in ()).throw(AssertionError("check failed")))
        with pytest.raises(AssertionError):
            ka.publish(SimpleNamespace(version="2", changes=str(changes)))
    assert served(data) == published and not (data / "knowledge_versions" / "2").exists()
    assert not (data / "knowledge_staging" / ".lock").exists()

    out = ka.rollback(SimpleNamespace(to="0", version="2"))
    assert out["rebuilt_passages"] and served(data) == before
    assert not (data / "knowledge_sources" / "synthetic_fever.json").exists()
    assert ka.stats(None)["saved_versions"] == ["0", "1", "2"]


def test_gateway_reloads_published_files(tmp_path, monkeypatch):
    from cds_module import label_answerer
    from cds_module.orchestrator import CDSOrchestrator
    (tmp_path / "candidate_chunks.json").write_text("[]")
    (tmp_path / "candidate_provenance_manifest.json").write_text("{}")
    names = tmp_path / "names.txt"
    names.write_text("")
    loads = []
    monkeypatch.setattr(label_answerer, "CORPUS", tmp_path)
    monkeypatch.setattr(label_answerer, "DRUG_LIST", names)
    monkeypatch.setattr(label_answerer, "load", lambda reranker=None: loads.append(1) or len(loads))
    orch = CDSOrchestrator(rag_pipeline=SimpleNamespace(reranker=None))
    assert orch.label_answerer == 1 and orch.label_answerer == 1  # loaded once
    names.write_text("Acetaminophen = Crocintest\n")
    import os
    os.utime(names, ns=(1, 1))  # a new modification time, as a release gives
    assert orch.label_answerer == 2
