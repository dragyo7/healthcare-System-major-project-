"""
Add a web page from a trusted publisher to the knowledge base, as a reviewable source file.

    python scripts/add_knowledge_source.py URL[@saved_page.html] [...] --topic "Typhoid Fever" --also "Enteric fever; Typhoid"
        --publisher "U.S. Centers for Disease Control and Prevention" --license "Public domain (U.S. Government work)"

A site that refuses scripts (cdc.gov does): save the page from a browser and give URL@file.html.
A guideline PDF: download it and give the pages to read, URL@file.pdf#8-34, with --title. Only prose is kept: tables, flow charts
and text with unreadable characters are left out, because a scrambled dose is worse than a missing one. Needs pdftotext (in Git for Windows).
Writes data/knowledge_sources/<topic>.json: the page text verbatim, split at its headings, with provenance.
Review the file, then publish it with:  python scripts/build_real_corpus.py --sources
The answerer only ever quotes this text; nothing is summarised or rewritten.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_real_corpus import TOPIC_SECTIONS  # noqa: E402  same section names as MedlinePlus topics

SOURCES = Path(__file__).resolve().parent.parent / "data" / "knowledge_sources"
# Page furniture, not content: everything from these headings on is dropped.
# Clinical page headings, then the MedlinePlus question headings.
SECTION_OF = [("clinical feature|presentation|signs", "Symptoms"), ("risk", "Risk Factors"), ("transmission", "Causes"),
              ("vaccin|prevent|prophyla", "Prevention"), ("antibiotic|therap|management", "Treatment"), *TOPIC_SECTIONS]
END = re.compile(r"^(sources and page info|related pages|on this page|resources|more information|references)$", re.I)


def page_sections(url: str, saved: str = "") -> tuple[list[dict], dict]:
    if saved:
        page = Path(saved).read_text(encoding="utf-8")
    else:
        r = requests.get(url, timeout=60, headers={"User-Agent": "CDSS-Healthcare knowledge-source loader"})
        r.raise_for_status()
        page = r.text
    soup = BeautifulSoup(page, "html.parser")
    meta = {m.get("name") or m.get("property"): m.get("content") for m in soup.find_all("meta") if m.get("content")}
    main = soup.find("main") or soup.body
    for tag in main.find_all(["nav", "aside", "script", "style", "figure", "form"]):
        tag.decompose()
    sections, top, heading, lines = [], "", "Overview", []

    def section_of(h: str) -> str:
        return next((s for pat, s in SECTION_OF if re.search(pat, h.lower())), "")

    def close():
        text = "\n".join(lines).strip()
        if heading and len(text.split()) >= 5:  # "Mild symptoms" under "Treatment": the heading decides, else the subheading
            sections.append({"section": section_of(top) or section_of(heading) or "Overview",
                             "heading": f"{top} - {heading}" if top and top != heading else heading, "text": text})

    for el in main.find_all(["h2", "h3", "h4", "p", "li"]):
        words = " ".join(el.get_text(" ", strip=True).split())
        if el.name in ("h2", "h3", "h4"):
            if END.match(words):
                break
            if words.lower() == "purpose":  # what the page is for, not about the disease
                close()
                heading, lines = "", []
                continue
            if el.name == "h4" and el.find_parent(class_=re.compile("accordion-body")):
                lines.append(words)  # a bold lead-in inside a section, not a new section
                continue
            close()
            top = words if el.name == "h2" else top
            heading, lines = words, []
        elif words and not el.find_parent("li") and len(words.split()) >= 3:
            lines.append(("\u2022 " if el.name == "li" else "") + words)
    close()
    dates = {k: meta.get(f"cdc:{k}") or meta.get(f"article:{k}") for k in ("first_published", "last_updated", "last_reviewed")}
    return sections, {"page_title": meta.get("og:title") or (soup.title.string if soup.title else ""), **dates}


BULLET = re.compile(r"^(?:yy|[\u2022\u00a5\x80-\x9f\ue000-\uf8ff])+\s+")
NUMBERED = re.compile(r"^(?:[1-9]\d?\.(?:\d{1,2}\.?)*(?:\s?[a-z]\.)?|[a-zA-Z][.)]|[ivx]+\.)\s+(?=[A-Z(\u201c])")
COLUMNS = re.compile(r"\S {3,}\S")
DAMAGED = re.compile(r"[\ufffd\x80-\x9f\ue000-\uf8ff]|\.{4,}|\u2026{2,}")
SPLIT_LETTER = re.compile(r"^(\s*\d[\d.]*\s?(?:[a-z]\.)?[\s\a]+)([A-Z])\a?\s([a-z]+)\b")  # "2.1 D o not": a gap inside the first word
UNFINISHED = re.compile(r"\b(the|a|an|of|to|for|and|or|in|with|is|are|if|between|than|by|recommendation)$")
DOSE = re.compile(r"\d\s*(mg|mcg|ml|gm?|kg|units?|vials?|iu|%|hours?|hrs?|h|min|minutes|days?|mm)\b|[<>\u2264\u2265]", re.I)


def pdf_blocks(text: str, first: int, last: int) -> list[str]:
    """Paragraphs and list items of `pdftotext -layout` output, one line of the PDF per line. "" marks a page left out."""
    blocks, known = [], set(re.findall(r"[a-z]+", text))
    for page in text.split("\f")[first - 1:last]:
        lines = [l.rstrip() for l in page.split("\n")]
        full = [i for i, l in enumerate(lines) if l.strip()]
        for i in {full[0], full[-1]} if full else ():  # running title and page number
            if re.search(r"^\s*\d+\s+[A-Z][^.;:]*$|^\s*[A-Z][^.;:]* \d+$|^\s{60,}", lines[i]):
                lines[i] = ""
        rows = [NUMBERED.sub("", BULLET.sub("", l.replace("\t", " ").replace("\a", "").strip())) for l in lines if l.strip()]
        if sum(bool(COLUMNS.search(l)) for l in rows) > len(rows) / 4:
            blocks.append("")  # a table or flow chart page
            continue
        for paragraph in re.split(r"\n\s*\n", "\n".join(lines)):
            items = []
            for line in paragraph.split("\n"):
                line = SPLIT_LETTER.sub(lambda m: m[1] + m[2] + m[3] if m[2] not in "AI" or m[2].lower() + m[3] in known else m[0], line)
                line = line.replace("\t", " ").replace("\a", "").strip()
                if not line:
                    continue
                if items and not BULLET.match(line) and not NUMBERED.match(line):
                    items[-1] += "\n" + line
                else:
                    items.append(BULLET.sub("\u2022 ", line))
            if items and blocks and blocks[-1] and not items[0].startswith("\u2022") and not NUMBERED.match(items[0]) \
                    and (UNFINISHED.search(blocks[-1]) or re.match(r"[a-z(]", items[0]) or (re.match(r"\d", items[0]) and blocks[-1][-1] not in ".;:")):
                blocks[-1] += "\n" + items.pop(0)  # the rest of a sentence begun in the paragraph above
            blocks += items
    return blocks


def pdf_sections(text: str, first: int, last: int) -> list[dict]:
    sections, heading, lines = [], "", []
    orphan = False  # the lead-in was left out, so its bullets would mean something else

    def close():
        if lines:
            section = next((s for pat, s in SECTION_OF if re.search(pat, heading.lower())), "Overview")
            sections.append({"section": section, "heading": heading or "Overview", "text": "\n".join(lines)})

    for block in pdf_blocks(text, first, last):
        words = " ".join(block.split())
        bullet, ended = words.startswith("\u2022"), words[-1:] in tuple(".;:?!)")
        table = any(COLUMNS.search(NUMBERED.sub("", l.removeprefix("\u2022").strip())) for l in block.split("\n"))
        cut = not ended and DOSE.search(words) and not bullet or words.count("(") > words.count(")") \
            or UNFINISHED.search(words)
        if not words or table or cut or DAMAGED.search(words) or re.match(r"\W*(table|fig(ure)?|source|step)\b", words, re.I):
            orphan = True
        elif bullet:
            if not orphan and len(words.split()) >= 3:
                lines.append(words)
        elif len(words.split()) <= 12 and not ended and re.match(r"[A-Z]", NUMBERED.sub("", words)):
            close()
            heading, lines, orphan = NUMBERED.sub("", words), [], False
        else:
            orphan = False
            if len(words.split()) >= 5:
                lines.append(words)
    close()
    return sections


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("urls", nargs="+")
    ap.add_argument("--topic", required=True)
    ap.add_argument("--also", default="", help="other names, separated by ;")
    ap.add_argument("--publisher", required=True)
    ap.add_argument("--license", required=True)
    ap.add_argument("--title", default="", help="title of a PDF, with its year")
    ap.add_argument("--out", default=str(SOURCES), help="folder to write to (the knowledge module writes drafts elsewhere)")
    a = ap.parse_args()
    pages = []
    for arg in a.urls:
        url, _, saved = arg.partition("@")
        pdf = re.match(r"(.+\.pdf)#(\d+)-(\d+)$", saved, re.I)
        if pdf:
            assert a.title, "a PDF needs --title, with the year it was published"
            text = subprocess.run(["pdftotext", "-enc", "UTF-8", "-layout", pdf[1], "-"], capture_output=True, check=True).stdout
            sections, info = pdf_sections(text.decode("utf-8").replace("\r\n", "\n"), int(pdf[2]), int(pdf[3])), {"page_title": a.title}
        else:
            sections, info = page_sections(url, saved)
        assert sections, f"no text found on {url}"
        pages.append({"url": url, **info, "retrieved": time.strftime("%Y-%m-%d"), "sections": sections,
                      "text_sha256": hashlib.sha256(json.dumps(sections, sort_keys=True).encode()).hexdigest()})
        print(f"{url}: {len(sections)} sections, {sum(len(s['text'].split()) for s in sections)} words")
    Path(a.out).mkdir(parents=True, exist_ok=True)
    out = Path(a.out) / (re.sub(r"[^a-z0-9]+", "_", a.topic.lower()).strip("_") + ".json")
    out.write_text(json.dumps({"topic": a.topic, "also_called": [s.strip() for s in a.also.split(";") if s.strip()],
                               "publisher": a.publisher, "license": a.license, "pages": pages},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {out}. Review it, then run: python scripts/build_real_corpus.py --sources")


if __name__ == "__main__":
    main()
