"""
Knowledge releases for the Knowledge Management module (DEC-089). Called by the Express backend, one JSON line out.
Uses the existing tools: add_knowledge_source.py fetches a page, build_real_corpus.rebuild_sources checks and writes
the passages, corpus_drug_names.txt holds other names of medicines. Nothing here parses pages or splits passages.

    python scripts/knowledge_admin.py draft-source --id 7 --url URL [--html saved.html] --topic T --also "a;b" --publisher P --license L
    python scripts/knowledge_admin.py show --id 7
    python scripts/knowledge_admin.py validate-source --id 7
    python scripts/knowledge_admin.py validate-alias --medicine Acetaminophen --aliases "Crocin;Dolo"
    python scripts/knowledge_admin.py preview --id 7 --question "What are the symptoms?"
    python scripts/knowledge_admin.py publish --version 3 --changes changes.json
    python scripts/knowledge_admin.py rollback --to 1 --version 4
    python scripts/knowledge_admin.py stats
    python scripts/knowledge_admin.py recover   # only when no release can be running (see recover())

Drafts live in data/knowledge_drafts, which the answerer never reads. Only publish and rollback change what is served:
they build in data/knowledge_staging, run the corpus check there, keep the inputs of every release in
data/knowledge_versions/<version>, and only then move the new files into place. A failed build changes nothing.
KNOWLEDGE_DATA_ROOT points all of this at another folder (tests).
"""
import argparse
import contextlib
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import add_knowledge_source  # noqa: E402
import build_real_corpus  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.getenv("KNOWLEDGE_DATA_ROOT") or ROOT / "data")
SOURCES, CORPUS = DATA / "knowledge_sources", DATA / "corpus_real"
NAMES = DATA / "corpus_drug_names.txt" if os.getenv("KNOWLEDGE_DATA_ROOT") else ROOT / "scripts" / "corpus_drug_names.txt"
DRAFTS, VERSIONS, STAGING = DATA / "knowledge_drafts", DATA / "knowledge_versions", DATA / "knowledge_staging"
JOURNAL = STAGING / ".swap-journal.json"
REUSABLE = re.compile(r"public domain|creative commons|\bcc[ -]?by\b|open government licen[cs]e|permission", re.I)


class Refused(Exception):
    pass


def slug(topic: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", topic.lower()).strip("_")


def draft_file(pid: str) -> Path:
    found = sorted((DRAFTS / str(int(pid))).glob("*.json"))
    if not found:
        raise Refused(f"proposal {pid} has no draft")
    return found[0]


def page_digest(page: dict) -> str:
    return hashlib.sha256(json.dumps(page["sections"], sort_keys=True).encode()).hexdigest()


def corpus_names(skip_document: str = "") -> dict[str, str]:
    """Every name the answerer knows (lower case) -> what it names, e.g. 'drug:Acetaminophen', 'topic:Typhoid Fever'."""
    from cds_module.label_answerer import name_aliases
    names = {}
    for c in json.loads((CORPUS / "candidate_chunks.json").read_text(encoding="utf-8")):
        if skip_document and c["document_id"] == skip_document:
            continue
        if c["drug_name"]:
            names.setdefault(re.sub(r"\(.*?\)", "", c["drug_name"]).strip().lower(), f"drug:{c['drug_name']}")
        else:
            names.setdefault(c["topic_name"].lower(), f"topic:{c['topic_name']}")
            for a in c.get("also_called", []):
                names.setdefault(a.lower(), f"topic:{c['topic_name']}")
    for alias, drug in name_aliases(NAMES).items():
        names.setdefault(alias, f"drug:{drug}")
    return names


def draft_source(a):
    out = DRAFTS / str(int(a.id))
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    url = f"{a.url}@{a.html}" if a.html else a.url
    sys.argv = ["add_knowledge_source.py", url, "--topic", a.topic, "--also", a.also, "--publisher", a.publisher,
                "--license", a.license, "--out", str(out)]
    with contextlib.redirect_stdout(sys.stderr):  # its progress lines; stdout carries the one JSON result
        add_knowledge_source.main()
    return summary(json.loads(draft_file(a.id).read_text(encoding="utf-8")))


def summary(src: dict) -> dict:
    return {"topic": src["topic"], "also_called": src["also_called"], "publisher": src["publisher"], "license": src["license"],
            "pages": [{"url": p["url"], "page_title": p.get("page_title"), "last_updated": p.get("last_updated"),
                       "retrieved": p["retrieved"], "sections": len(p["sections"]),
                       "words": sum(len(s["text"].split()) for s in p["sections"]), "text_sha256": p["text_sha256"]}
                      for p in src["pages"]]}


def show(a):
    return json.loads(draft_file(a.id).read_text(encoding="utf-8"))


def validate_source(a):
    src = json.loads(draft_file(a.id).read_text(encoding="utf-8"))
    errors, warnings = [], []
    for field in ("topic", "publisher", "license"):
        if not str(src.get(field, "")).strip():
            errors.append(f"{field} is missing")
    if src.get("license") and not REUSABLE.search(src["license"]):
        errors.append(f"licence '{src['license']}' does not show that the text may be reused: record public domain, "
                      "an open licence, or the publisher's written permission")
    if not src.get("pages"):
        errors.append("no pages")
    for p in src.get("pages", []):
        if not p["url"].startswith("https://"):
            errors.append(f"{p['url']}: only https sources are accepted")
        if page_digest(p) != p["text_sha256"]:
            errors.append(f"{p['url']}: text changed after it was fetched")
        if not p["sections"]:
            errors.append(f"{p['url']}: no text found")
        if not p.get("last_updated"):
            warnings.append(f"{p['url']}: the page gives no date of its last update")
    own = slug(src.get("topic", ""))
    for f in sorted(SOURCES.glob("*.json")):
        published = json.loads(f.read_text(encoding="utf-8"))
        for p in published["pages"]:
            if any(p["url"] == q["url"] for q in src.get("pages", [])):
                (warnings if f.stem == own else errors).append(
                    f"{p['url']} is already published as {published['topic']}" + (" (this replaces it)" if f.stem == own else ""))
    if (SOURCES / f"{own}.json").exists():
        warnings.append(f"replaces the published source '{own}'")
    names = corpus_names(skip_document=f"Source_{own}")
    topic = src.get("topic", "").lower()
    if names.get(topic, "").startswith("drug:"):
        errors.append(f"'{src['topic']}' is the name of a medicine in the corpus")
    elif topic in names:
        warnings.append(f"'{src['topic']}' is also a name of {names[topic][6:]}: questions using it may be answered from either")
    for other in src.get("also_called", []):
        owner = names.get(other.lower())
        if owner and owner.lower() != f"topic:{topic}":
            (errors if owner.startswith("drug:") else warnings).append(f"other name '{other}' already names {owner[owner.index(':') + 1:]}")
    return {"valid": not errors, "errors": errors, "warnings": warnings}


def validate_alias(a):
    aliases = [x.strip() for x in a.aliases.split(";") if x.strip()]
    errors = []
    names = corpus_names()
    drugs = {v[5:] for v in names.values() if v.startswith("drug:")}
    medicine = next((d for d in drugs if d.lower() == a.medicine.strip().lower()), None)
    if not medicine:
        errors.append(f"'{a.medicine}' is not a medicine in the corpus: other names can only be added to a medicine that has a label")
    if not aliases:
        errors.append("no other names given")
    for alias in aliases:
        owner = names.get(alias.lower())
        if len(alias) < 4:
            errors.append(f"'{alias}': names shorter than 4 letters are ignored by the answerer")
        elif owner == f"drug:{medicine}":
            errors.append(f"'{alias}' is already a name of {medicine}")
        elif owner:
            errors.append(f"'{alias}' already names {owner[owner.index(':') + 1:]}")
    return {"valid": not errors, "errors": errors, "warnings": [], "medicine": medicine, "aliases": aliases}


def preview(a):
    """The answer the draft alone would give: nothing published is used, so the reviewer sees only this source."""
    from transformers import AutoTokenizer
    from cds_module.label_answerer import LabelAnswerer
    from rag_module.config.rag_config import RAGConfig
    from rag_module.reranking.cross_encoder_reranker import CrossEncoderReranker
    build_real_corpus.SOURCES = draft_file(a.id).parent
    chunks = [{**c, "url": c["canonical_url"]} for c in build_real_corpus.source_chunks()]
    vocab = AutoTokenizer.from_pretrained(RAGConfig().EMBEDDING_MODEL_NAME).vocab
    r = LabelAnswerer(chunks, CrossEncoderReranker(), {}, frozenset(w for w in vocab if w.isalpha() and len(w) >= 4)).answer(a.question)
    return {"abstained": r["abstained"], "answer": r["answer"], "quotes": [q["title"] for q in r["quotes"]]}


def inputs_digest(sources: Path, names: Path) -> str:
    h = hashlib.sha256()
    for f in sorted(sources.glob("*.json")):
        h.update(f.name.encode() + f.read_bytes())
    h.update(names.read_bytes())
    return h.hexdigest()


def same_sources(a: Path, b: Path) -> bool:
    fa, fb = sorted(f.name for f in a.glob("*.json")), sorted(f.name for f in b.glob("*.json"))
    return fa == fb and all((a / n).read_bytes() == (b / n).read_bytes() for n in fa)


def add_aliases(text: str, medicine: str, aliases: list[str]) -> str:
    lines, done = text.splitlines(), False
    for i, line in enumerate(lines):
        name, _, others = line.partition(" = ")
        if line and line[0] != "#" and name.strip().lower() == medicine.lower():
            lines[i] = f"{name.strip()} = " + "; ".join([x for x in [o.strip() for o in others.split(";")] if x] + aliases)
            done = True
            break
    if not done:  # a medicine found through a combination's label, or one not listed: its own line
        lines.append(f"{medicine} = " + "; ".join(aliases))
    return "\n".join(lines) + "\n"


@contextlib.contextmanager
def release_lock(recover_stale: bool = False):
    """One release at a time. recover_stale: the caller guarantees no other release runs (the backend holds a
    database lock for every release), so a lock file left here belongs to a killed run and is recovered first."""
    STAGING.mkdir(parents=True, exist_ok=True)
    lock = STAGING / ".lock"
    if recover_stale:
        recover(None)
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        raise Refused("another publication or rollback is running")
    try:
        yield
    finally:
        os.close(fd)
        lock.unlink(missing_ok=True)


def snapshot(version: str, sources: Path, names: Path, meta: dict) -> None:
    """Saves the inputs of a release and release.json (who, what, digest), from which the backend can record a
    release that finished on disk but not in the database (server stopped in between)."""
    snap = VERSIONS / version
    if snap.exists():
        raise Refused(f"version {version} already exists")
    shutil.copytree(sources, snap / "sources")
    shutil.copy2(names, snap / "corpus_drug_names.txt")
    meta = {**meta, "version": int(version), "inputs_sha256": inputs_digest(snap / "sources", snap / "corpus_drug_names.txt")}
    (snap / "release.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")


def recover(_a) -> dict:
    """Undoes a file swap that a killed release left half done (from the journal), removes its snapshot, staging
    folders and lock. Run only when no release can be running."""
    restored = False
    if JOURNAL.exists():
        j = json.loads(JOURNAL.read_text(encoding="utf-8"))
        for live, aside in reversed([(Path(a), Path(b)) for a, b in j["moves"]]):
            if aside.exists():
                if live.is_dir():
                    shutil.rmtree(live)
                elif live.exists():
                    live.unlink()
                os.replace(aside, live)
        shutil.rmtree(VERSIONS / str(j["version"]), ignore_errors=True)
        JOURNAL.unlink()
        restored = True
    for stage in STAGING.glob("v*"):
        shutil.rmtree(stage, ignore_errors=True)
    (STAGING / ".lock").unlink(missing_ok=True)
    return {"recovered_interrupted_swap": restored}


def release(version: str, stage: Path, meta: dict) -> dict:
    """stage/sources and stage/corpus_drug_names.txt become the published inputs; the passages are rebuilt and checked
    first. The published files are moved aside, the new ones moved in, and moved back if any move fails."""
    if not (VERSIONS / "0").exists():  # what was published before the first release, so it can be restored
        manifest = json.loads((CORPUS / "candidate_provenance_manifest.json").read_text(encoding="utf-8"))
        snapshot("0", SOURCES, NAMES, {"action": "baseline", "proposal_ids": [], "total_chunks": manifest["total_chunks"],
                                       "reason": "published before the knowledge module", "performed_by": meta.get("performed_by")})
    rebuild = not same_sources(stage / "sources", SOURCES)
    if rebuild:
        build_real_corpus.SOURCES = stage / "sources"
        with contextlib.redirect_stdout(sys.stderr):
            chunks = build_real_corpus.rebuild_sources(CORPUS, stage / "corpus_real")  # the corpus check runs here
        total = len(chunks)
    else:
        total = json.loads((CORPUS / "candidate_provenance_manifest.json").read_text(encoding="utf-8"))["total_chunks"]
    snapshot(version, stage / "sources", stage / "corpus_drug_names.txt", {**meta, "total_chunks": total})
    old = stage / "previous"
    old.mkdir()
    moves = [(SOURCES, old / "sources", stage / "sources"), (NAMES, old / NAMES.name, stage / "corpus_drug_names.txt")]
    if rebuild:
        moves += [(CORPUS / n, old / n, stage / "corpus_real" / n) for n in ("candidate_chunks.json", "candidate_provenance_manifest.json")]
    done = []
    # If the process dies during the moves, recover() reads this journal and puts the published files back.
    JOURNAL.write_text(json.dumps({"version": version, "moves": [(str(l), str(a)) for l, a, _ in moves]}), encoding="utf-8")
    try:
        for live, aside, new in moves:
            os.replace(live, aside)
            done.append((live, aside))
            os.replace(new, live)
    except Exception:
        for live, aside in reversed(done):
            if live.is_dir():
                shutil.rmtree(live, ignore_errors=True)
            os.replace(aside, live)
        shutil.rmtree(VERSIONS / version, ignore_errors=True)
        JOURNAL.unlink(missing_ok=True)
        raise
    JOURNAL.unlink()
    shutil.rmtree(stage, ignore_errors=True)
    return {"version": version, "rebuilt_passages": rebuild, "total_chunks": total, "inputs_sha256": inputs_digest(SOURCES, NAMES)}


def new_stage(version: str) -> Path:
    stage = STAGING / f"v{version}"
    shutil.rmtree(stage, ignore_errors=True)
    stage.mkdir(parents=True)
    return stage


def publish(a):
    changes = json.loads(Path(a.changes).read_text(encoding="utf-8"))
    meta = {"action": "publish", "proposal_ids": [int(c["proposal_id"]) for c in changes], "performed_by": a.performed_by}
    with release_lock(a.recover_stale):
        stage = new_stage(a.version)
        shutil.copytree(SOURCES, stage / "sources")
        names = NAMES.read_text(encoding="utf-8")
        for ch in changes:
            if ch["kind"] == "source":
                src = json.loads(draft_file(ch["proposal_id"]).read_text(encoding="utf-8"))
                if any(page_digest(p) != p["text_sha256"] for p in src["pages"]):
                    raise Refused(f"proposal {ch['proposal_id']}: the draft changed after review")
                (stage / "sources" / f"{slug(src['topic'])}.json").write_text(
                    json.dumps(src, ensure_ascii=False, indent=1), encoding="utf-8")
            elif ch["kind"] == "medicine_alias":
                names = add_aliases(names, ch["medicine"], ch["aliases"])
            else:
                raise Refused(f"unknown change kind {ch['kind']}")
        (stage / "corpus_drug_names.txt").write_text(names, encoding="utf-8")
        return release(a.version, stage, meta)


def rollback(a):
    snap = VERSIONS / str(a.to)
    if not snap.exists():
        raise Refused(f"version {a.to} has no saved inputs")
    meta = {"action": "emergency_rollback" if a.emergency else "rollback", "rolled_back_to": int(a.to),
            "reason": a.reason, "proposal_ids": [], "performed_by": a.performed_by}
    with release_lock(a.recover_stale):
        stage = new_stage(a.version)
        shutil.copytree(snap / "sources", stage / "sources")
        shutil.copy2(snap / "corpus_drug_names.txt", stage / "corpus_drug_names.txt")
        return release(a.version, stage, meta)


def stats(a):
    manifest = json.loads((CORPUS / "candidate_provenance_manifest.json").read_text(encoding="utf-8"))
    from cds_module.label_answerer import name_aliases
    index_meta = CORPUS / "candidate_meta.pkl"
    chunks_file = CORPUS / "candidate_chunks.json"
    return {
        "corpus_version": manifest.get("corpus_version"), "total_chunks": manifest["total_chunks"],
        "labels": len(manifest["labels"]), "medicines": len({l["drug"] for l in manifest["labels"].values()}),
        "brand_names": len(manifest.get("brands", {})), "local_names": len(name_aliases(NAMES)),
        "missing_medicines": manifest.get("missing_drugs", []),
        "sources": [{**s, "file": s["file"]} for s in manifest.get("sources", [])],
        "source_files_on_disk": sorted(f.name for f in SOURCES.glob("*.json")),
        "published_at": os.path.getmtime(chunks_file) if chunks_file.exists() else None,
        # The FAISS/BM25 index under corpus_real is read only by evaluation/run_answer_facts.py, not by the app.
        "evaluation_index_built_at": os.path.getmtime(index_meta) if index_meta.exists() else None,
        "inputs_sha256": inputs_digest(SOURCES, NAMES),
        "releases": {p.parent.name: json.loads(p.read_text(encoding="utf-8")) for p in VERSIONS.glob("*/release.json")},
        "release_interrupted": JOURNAL.exists(),
        "saved_versions": sorted((p.name for p in VERSIONS.glob("*") if p.is_dir()), key=lambda v: int(v) if v.isdigit() else -1),
    }


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("draft-source")
    for arg in ("--id", "--url", "--topic", "--publisher", "--license"):
        p.add_argument(arg, required=True)
    p.add_argument("--also", default="")
    p.add_argument("--html", default="")
    for name in ("show", "validate-source"):
        sub.add_parser(name).add_argument("--id", required=True)
    p = sub.add_parser("validate-alias")
    p.add_argument("--medicine", required=True)
    p.add_argument("--aliases", required=True)
    p = sub.add_parser("preview")
    p.add_argument("--id", required=True)
    p.add_argument("--question", required=True)
    p = sub.add_parser("publish")
    p.add_argument("--version", required=True)
    p.add_argument("--changes", required=True)
    releases = [p]
    p = sub.add_parser("rollback")
    p.add_argument("--to", required=True)
    p.add_argument("--version", required=True)
    p.add_argument("--reason", default="")
    p.add_argument("--emergency", action="store_true")
    releases.append(p)
    for p in releases:
        p.add_argument("--performed-by", type=int, default=None)
        p.add_argument("--recover-stale", action="store_true")
    sub.add_parser("stats")
    sub.add_parser("recover")
    a = ap.parse_args()
    run = {"draft-source": draft_source, "show": show, "validate-source": validate_source, "validate-alias": validate_alias,
           "preview": preview, "publish": publish, "rollback": rollback, "stats": stats, "recover": recover}[a.cmd]
    try:
        result = {"ok": True, **run(a)}
    except (Refused, AssertionError) as e:  # AssertionError: the corpus check failed; nothing was published
        result = {"ok": False, "error": str(e) or type(e).__name__}
    except Exception as e:  # noqa: BLE001  reported to the backend, which shows it and records it
        result = {"ok": False, "error": f"{type(e).__name__}: {e}"}
    sys.stdout.write(json.dumps(result, ensure_ascii=False, default=str) + "\n")
    sys.exit(0 if result["ok"] else 1)


if __name__ == "__main__":
    main()
