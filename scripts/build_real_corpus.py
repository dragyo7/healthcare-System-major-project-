"""
Build a RAG corpus from official sources, and nothing else.

  DailyMed     FDA drug labels (SPL XML), one or two per drug in corpus_drug_names.txt
  MedlinePlus  health topics published by the U.S. National Library of Medicine
  data/knowledge_sources/  reviewed pages from other trusted publishers (scripts/add_knowledge_source.py)

Replaces scratch/build_dailymed_200_dataset.py, which generated label text from a
template and computed fake set IDs. Every passage here is text from a downloaded
file. A drug with no matching label is reported as missing; it is never filled in.

    venv/Scripts/python scripts/build_real_corpus.py            # download, check, index
    venv/Scripts/python scripts/build_real_corpus.py --index    # index saved passages again
    venv/Scripts/python scripts/build_real_corpus.py --check    # verify the output
    venv/Scripts/python scripts/build_real_corpus.py --sources  # health topics and source files only; labels kept
    venv/Scripts/python scripts/build_real_corpus.py --sources --no-index  # the same, without the evaluation index

Use the project venv: it has GPU PyTorch. Output uses the candidate bundle's file
names and fields. The frozen index and the 548-chunk candidate are not touched.
"""
import collections
import concurrent.futures as cf
import hashlib
import html
import json
import os
import pickle
import re
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
OUT = ROOT / "data" / "corpus_real"
DRUG_LIST = ROOT / "scripts" / "corpus_drug_names.txt"
TOPICS_XML = ROOT / ".runtime" / "sources" / "medlineplus_topics.xml"
SOURCES = ROOT / "data" / "knowledge_sources"  # reviewed source files from scripts/add_knowledge_source.py
CACHE = ROOT / ".runtime" / "dailymed_cache"  # gitignored
API = "https://dailymed.nlm.nih.gov/dailymed/services/v2/spls"
RXNORM = "https://rxnav.nlm.nih.gov/REST"
NS = "{urn:hl7-org:v3}"

SECTIONS = {
    "34066-1": "Boxed Warning",
    "34067-9": "Indications & Usage",
    "34068-7": "Dosage & Administration",
    "34070-3": "Contraindications",
    "34071-1": "Warnings & Precautions",
    "43685-7": "Warnings & Precautions",
    "42232-9": "Warnings & Precautions",
    "34084-4": "Adverse Reactions",
    "34073-7": "Drug Interactions",
    "43684-0": "Use in Specific Populations",
    "42228-7": "Use in Specific Populations",  # pregnancy
    "34080-2": "Use in Specific Populations",  # nursing mothers
    "34081-0": "Use in Specific Populations",  # pediatric
    "34082-8": "Use in Specific Populations",  # geriatric
    "34088-5": "Overdosage",
    "34090-1": "Clinical Pharmacology",
    "34076-0": "Patient Counseling Information",
    "42230-3": "Patient Information",  # leaflet: missed dose, what to avoid
    "42231-1": "Patient Information",  # medication guide
    "44425-7": "Storage & Handling",
    "34069-5": "How Supplied & Storage",
    "43678-2": "Dosage Forms & Strengths",
    "34089-3": "Description",  # inactive ingredients, for allergies
    "59845-8": "Instructions for Use",  # injections, inhalers, drops
    "68498-5": "Patient Information",
    "88436-1": "Patient Counseling Information",
    "42227-9": "Abuse & Dependence",
    "34085-1": "Abuse & Dependence",
    "34086-9": "Abuse & Dependence",
    "34087-7": "Abuse & Dependence",
    "50570-1": "Contraindications",  # OTC "Do not use"
    # The other OTC warning headings: ask a doctor, when using, stop use, pregnancy, children.
    **dict.fromkeys(["50569-3", "50568-5", "50567-7", "50566-9", "53414-9", "50565-1"], "Warnings & Precautions"),
    "51727-6": "Description",
}
# Some labels give these sections no code, only a heading. Left out on purpose: clinical trials,
# animal studies, references and package artwork.
HEADINGS = [(re.compile(p), name) for p, name in [
    (r"^indications?\b", "Indications & Usage"), (r"^dosage and administration", "Dosage & Administration"),
    (r"^contraindications?\b", "Contraindications"), (r"^(boxed )?warnings?\b|^(general )?precautions\b", "Warnings & Precautions"),
    (r"^adverse (reactions|effects)", "Adverse Reactions"), (r"^(clinically significant )?drug[ -]+(drug )?interactions?\b", "Drug Interactions"),
    (r"^(pregnancy|nursing mothers|lactation|pediatric use|geriatric use)\b", "Use in Specific Populations"),
    (r"^overdos", "Overdosage"), (r"^(medication guide|patient information)\b", "Patient Information"),
    (r"^information for patients", "Patient Counseling Information"), (r"^drug abuse and dependence", "Abuse & Dependence")]]

# Labels already reviewed for the candidate corpus. Kept so its fixes still apply.
PINNED = {
    "Metformin": ["0ff1ba75-3c86-4baf-a6b1-1bb883839866"],
    "Lisinopril": ["463308ef-16cb-41d8-8d29-6aae2c5a7b0f"],
    "Atorvastatin": ["271409d0-5500-4ed0-8730-5a93226a2191"],
    "Amlodipine": ["3e0fbf93-cc64-4fa5-b586-c2020614c884"],
    "Levothyroxine": ["333642fd-93ae-4dc0-9c83-6d6b163c1c74"],
    "Losartan": ["1b285c10-f468-4d87-b36d-79047f686c58"],
    "Ciprofloxacin": ["178dc379-e2b8-4b47-9f0c-3fc7fb435c36"],
    "Aspirin": ["4c2a1403-3862-1efd-0a91-444989222b37", "119de26f-cce5-401c-81fa-775ebebf6c6f"],
    "Warfarin": ["73b8e5ab-86f8-44f8-b290-346acb81c9ae"],
    "Ibuprofen": ["bb94ae24-5ad0-4acd-816a-c411dfa978bc"],
    "Acetaminophen": ["84bc5bd7-6ef0-476b-807b-72e9b095a440", "9a38f63a-8852-6dab-e053-2a95a90a90d6"],
    "Simvastatin": ["d053fee4-b797-4a82-8865-0b4d08b14990"],
    "Clopidogrel": ["4cd07a3c-9673-4aa0-b76a-d79df2399ee1"],
    "Amoxicillin": ["039d2677-b04f-436c-e063-6294a90ac519", "6c7bccff-00bf-46b0-a9ee-eb27d38d7377"],
}

# Routes that must match. Other drugs prefer oral, then injection.
ROUTES = {
    "INHAL": ["Albuterol", "Beclomethasone", "Levalbuterol", "Budesonide (Inhaled)", "Budesonide/Formoterol",
              "Fluticasone Propionate (Inhaled)", "Fluticasone/Salmeterol",
              "Ipratropium/Albuterol", "Tiotropium"],
    "NASAL": ["Fluticasone Propionate (Nasal)"],
    "OPHTHALMIC": ["Brimonidine", "Ketotifen", "Dorzolamide/Timolol", "Latanoprost",
                   "Prednisolone Acetate (Ophthalmic)", "Timolol (Ophthalmic)"],
    "TOPICAL": ["Clobetasol Propionate", "Mupirocin (Topical)", "Tretinoin",
                "Triamcinolone Acetonide (Topical)"],
    "TRANSDERMAL|TOPICAL": ["Testosterone (Topical)"],
    "SUBCUTANEOUS": ["Insulin Aspart", "Insulin Degludec", "Insulin Detemir", "Insulin Glargine",
                     "Insulin Lispro", "Dulaglutide", "Liraglutide", "Semaglutide (SubQ)"],
    "INTRAVENOUS": ["Vancomycin"],  # the capsule only treats bowel infection
    "INTRAVENOUS|SUBCUTANEOUS": ["Octreotide"],
    "INFILTRATION|EPIDURAL|INTRAVENOUS": ["Lidocaine"],
    "ORAL": ["Diclofenac Sodium", "Ketoconazole", "Ofloxacin"],
    "SUBLINGUAL": ["Nitroglycerin"],
    "SUBLINGUAL|BUCCAL": ["Buprenorphine/Naloxone"],
}
ROUTE_OF = {drug: route for route, drugs in ROUTES.items() for drug in drugs}


# Same ingredient, different product: the label must be for this use.
INDICATED_FOR = {
    "Gabapentin": "seizure",        # not gabapentin enacarbil
    "Sildenafil": "erectile",       # not the pulmonary hypertension product
    "Tadalafil": "erectile",
    "Bupropion": "depressi",        # not the smoking-cessation product
    "Finasteride": "prostat",       # not the hair-loss product
    "Clonidine": "hypertension",    # not the ADHD product
    "Liraglutide": "glycemic",      # not the weight-loss product
    "Tirzepatide": "glycemic",
    "Paclitaxel": "ovar",           # not the protein-bound product
    "Midazolam": "sedation",        # not the seizure auto-injector
}


# A linked toxin, a protein-bound form or a silver salt is a different medicine from the plain drug.
OTHER_DRUG = re.compile(r"emtansine|deruxtecan|vedotin|protein-bound|albumin-bound|silver sulfadiazine|liposom|phenylbutyrate")
HUMAN_LABEL = re.compile(r"human (prescription|otc) drug label", re.I)
APPROVED = re.compile(r"^(NDA|ANDA|BLA)\b|^OTC monograph", re.I)
NOT_MEDICINE = re.compile(r"homeopathic|animal|dietary|cosmetic|medical food|bulk|further processing|export", re.I)


def catalogue() -> dict[str, str]:
    """Drug name -> the other name it is known by (or an empty string)."""
    rows = [l.split(" = ") for l in DRUG_LIST.read_text(encoding="utf-8").splitlines() if l and l[0] != "#"]
    # "Name = alias; alias": the first alias is stored on the passages; the answerer reads all of them at start-up.
    return {r[0].strip(): (r[1].split(";")[0].strip() if len(r) > 1 else "") for r in rows}


def wanted_ingredients(drug):
    base = re.sub(r"\(.*?\)", "", drug).strip().lower()
    if base.startswith("insulin "):
        return [base]
    return [part.split()[0] for part in base.split("/")]


def get(url, **params):
    for attempt in range(5):
        try:
            r = requests.get(url, params=params, timeout=60)
            if r.status_code == 200:
                return r
            if r.status_code == 404:
                return None
        except requests.RequestException:
            pass
        time.sleep(2 ** attempt)
    raise RuntimeError(f"DailyMed did not answer for {url} {params}")


def fetch_xml(set_id):
    path = CACHE / f"{set_id}.xml"
    if not path.exists():
        r = get(f"{API}/{set_id}.xml")
        if r is None:
            return None
        path.write_bytes(r.content)
    return path.read_bytes()


def code_of(section):
    code = section.find(f"{NS}code")
    return code.get("code") if code is not None else None


def section_name(section):
    code = code_of(section)
    if code in SECTIONS:
        return SECTIONS[code]
    if code in (None, "42229-5"):  # no code, or "unclassified"
        title = section.find(f"{NS}title")
        words = re.sub(r"^[\d.\s]+", "", " ".join("".join(title.itertext()).split())).lower() if title is not None else ""
        return next((name for pattern, name in HEADINGS if pattern.search(words)), None)
    return None


def section_text(node, whole=False):
    """Label text with one line per paragraph, table row or list, without nested sections."""
    parts = []

    def walk(n, inline):
        tag = n.tag.replace(NS, "")
        if n is not node and tag == "section" and section_name(n) and not whole:
            return
        if tag == "excerpt":  # the "highlights" summary repeats the section
            return
        parts.append({"item": " \u2022 ", "td": " | ", "th": " | ", "br": " "}.get(tag, ""))
        parts.append(re.sub(r"\s+", " ", n.text or ""))
        for child in n:
            walk(child, inline or tag in ("item", "td", "th"))
            parts.append(re.sub(r"\s+", " ", child.tail or ""))
        if tag in ("paragraph", "title", "tr", "list", "caption", "section"):
            parts.append(" " if inline else "\n")

    walk(node, False)
    lines = [re.sub(r"\s+", " ", l).strip(" |") for l in "".join(parts).split("\n")]
    text = "\n".join(l for l in lines if l).replace("\uf0a7", "\u2022").replace("\uf0b7", "\u2022")  # symbol-font bullets
    return re.sub(r":\n\u2022", ": \u2022", text)  # keep a list with the line that introduces it


NONE_LISTED = re.compile(r"^(\d+\s+)?contraindications\W+none\b", re.I)  # "the label lists none" is an answer


def parse_label(xml_bytes: bytes) -> dict:
    root = ET.fromstring(xml_bytes)
    moieties, names, routes = set(), set(), set()
    for ing in root.iter(f"{NS}ingredient"):
        if not (ing.get("classCode") or "").startswith("ACT"):
            continue
        for sub in ing.iter(f"{NS}ingredientSubstance"):
            n = sub.find(f"{NS}name")
            substance = (n.text or "").lower() if n is not None else ""
            inner = [m.text.lower() for m in sub.iterfind(f".//{NS}activeMoiety/{NS}activeMoiety/{NS}name") if m.text]
            moieties.add(inner[0] if inner else substance)
            names.update([substance, *inner])
    for rc in root.iter(f"{NS}routeCode"):
        routes.add((rc.get("displayName") or "").upper())
    sections = collections.defaultdict(list)
    for sec in root.iter(f"{NS}section"):
        name = section_name(sec)
        if name:
            # Keep sub-sections: ketoconazole lists its contraindicated drugs under "Drug Interactions" in here.
            text = section_text(sec, whole=name == "Contraindications")
            if (len(text) >= 40 or NONE_LISTED.search(text)) and text not in sections[name]:
                sections[name].append(text)
    product = root.find(f".//{NS}manufacturedProduct/{NS}manufacturedProduct/{NS}name")
    maker = root.find(f"{NS}author//{NS}representedOrganization/{NS}name")
    title = " ".join("".join(e.itertext()).strip() for e in (product, maker) if e is not None)
    forms = [f.get("displayName") for f in root.iter(f"{NS}formCode") if f.get("displayName")]
    doc = root.find(f"{NS}code")
    return {
        "doc_type": (doc.get("displayName") or "") if doc is not None else "",
        "approvals": sorted({c.get("displayName") or "" for c in root.iterfind(f".//{NS}approval/{NS}code")}),
        "set_id": root.find(f"{NS}setId").get("root").lower(),
        "version": root.find(f"{NS}versionNumber").get("value"),
        "effective": root.find(f"{NS}effectiveTime").get("value"),
        "title": re.sub(r"\s+", " ", title).strip(),
        "form": (forms[0] if forms else "").title(),
        "moieties": moieties, "names": names, "routes": routes, "sections": sections,
    }


def matches(drug: str, label: dict) -> bool:
    want = wanted_ingredients(drug)
    if len(label["moieties"]) != len(want):
        return False
    # Salt and acid forms share a stem: clavulanate / clavulanic, valproate / valproic.
    stems = [w if " " in w else re.sub(r"(ate|ic)$", "", w) for w in want]
    if not all(any(re.match(rf"{re.escape(w)}(ate|ic)?(?![a-z])", n) for n in label["names"]) for w in stems):
        return False
    described = " ".join([label["title"].lower(), label.get("listed_as", ""), *label["names"]])
    if OTHER_DRUG.search(described) and not OTHER_DRUG.search(drug.lower()):
        return False
    # The salt is part of the product: metoprolol tartrate and succinate are dosed differently.
    salt_words = re.sub(r"\(.*?\)", "", drug).lower().split()[1:] if len(want) == 1 and not drug.startswith("Insulin") else []
    if not all(w in described for w in salt_words):
        return False
    if want[0].startswith("insulin") and re.search(r"u-?[2-9]00|toujeo", label["title"], re.I):
        return False
    if INDICATED_FOR.get(drug, "") not in " ".join(label["sections"].get("Indications & Usage", [])).lower():
        return False
    if drug in PINNED:  # reviewed by hand; e.g. the acetaminophen label is an injection
        return True
    need = "ORAL" if "(Oral)" in drug else ROUTE_OF.get(drug, "")
    return any(re.search(need, r) for r in label["routes"])


def usable(label):
    s = label["sections"]
    if not HUMAN_LABEL.match(label["doc_type"]) or any(NOT_MEDICINE.search(a) for a in label["approvals"]):
        return False
    return bool((s.get("Indications & Usage") or len(s) >= 6)  # some real labels do not code this heading
                and (s.get("Warnings & Precautions") or s.get("Contraindications")))


def quality(drug: str, label: dict) -> tuple[bool, bool, int, bool, bool, bool, int]:
    """Prefer FDA-reviewed products; complete labels; oral, then injection; the ordinary tablet or capsule; then a recent,
    generically named and full label."""
    routes = " ".join(label["routes"])
    route = 2 if drug in ROUTE_OF or "ORAL" in routes else 1 if re.search("INTRAV|INTRAM|SUBCUT", routes) else 0
    ordinary = drug in ROUTE_OF or bool(re.fullmatch(r"(Tablet|Capsule)(, (Film )?Coated|, Liquid Filled)?", label["form"]))
    complete = "Indications & Usage" in label["sections"] and "Dosage & Administration" in label["sections"]
    # Titled with the drug's own name: brand-only versions are often special products (a bladder implant, a depot kit).
    generic = all(w[:7] in label["title"].lower() for w in wanted_ingredients(drug))
    return any(APPROVED.search(a) for a in label["approvals"]), complete, route, ordinary, label["effective"] >= "2020", generic, len(label["sections"])


def find_labels(drug: str) -> tuple[str, list[dict]]:
    if drug in PINNED:
        found = []
        for set_id in PINNED[drug]:
            xml = fetch_xml(set_id)
            label = parse_label(xml) if xml else None
            if label and label["set_id"] == set_id and matches(drug, label):
                label["xml_sha256"] = hashlib.sha256(xml).hexdigest()
                found.append(label)
        return drug, found

    want = wanted_ingredients(drug)
    # The whole name for a single drug: "sodium" alone returns every sodium salt.
    query = re.sub(r"\(.*?\)", "", drug).strip() if len(want) == 1 else want[0]
    best, tried = None, 0
    for doctype in ("34391-3", "34390-5"):  # human prescription, human OTC. DailyMed ignores unknown filters.
        for page in (1, 2, 3):
            r = get(f"{API}.json", drug_name=query, doctype=doctype, pagesize=100, page=page)
            data = r.json() if r else {"data": []}
            for hit in data["data"]:
                title = hit["title"].lower()
                if not all(w[:7] in title for w in want[1:]) or (
                        len(want) == 1 and re.search(r" and |\([^)]*, [a-z][^)]*\)", title.split("[")[0])):
                    continue
                if want[0].startswith("insulin") and re.search(r"\bmix\b|\b\d\d/\d\d\b|u-?[2-9]00|toujeo", title):
                    continue  # premixed and concentrated insulins list the same ingredient but are dosed differently
                if "(Regular)" in drug and not re.search(r"\br\b|regular", title):
                    continue
                xml = fetch_xml(hit["setid"])
                tried += 1
                label = parse_label(xml) if xml else None
                if label:
                    label["listed_as"] = title
                if label and matches(drug, label) and usable(label):
                    label["xml_sha256"] = hashlib.sha256(xml).hexdigest()
                    if best is None or quality(drug, label) > quality(drug, best):
                        best = label
                # A complete label has 11+ of these sections; otherwise stop after a fair sample.
                if best and (quality(drug, best) >= (True, True, 2, True, True, True, 11) or tried >= 10):
                    return drug, [best]
                if tried >= 30:
                    return drug, [best] if best else []
            if page >= int(data.get("metadata", {}).get("total_pages", 1)):
                break
        if best:
            break
    return drug, [best] if best else []


def brands_for(drug: str) -> set[str]:
    """Brand names of products with exactly these ingredients, from NLM's RxNorm."""
    want = wanted_ingredients(drug)
    found = get(f"{RXNORM}/rxcui.json", name=want[0]).json()["idGroup"].get("rxnormId")
    if not found:
        return set()
    groups = get(f"{RXNORM}/rxcui/{found[0]}/related.json", tty="SBD BPCK").json()["relatedGroup"].get("conceptGroup") or []
    brands = set()
    for g in groups:
        for product in g.get("conceptProperties", []):
            m = re.match(r"(.+) \[(.+)\]$", product["name"])  # "amlodipine 5 MG / atorvastatin 10 MG Oral Tablet [Caduet]"
            if m and len(m.group(1).split(" / ")) == len(want) and all(w[:7] in m.group(1).lower() for w in want):
                brands.add(re.split(r"[- ]+\d", m.group(2).lower())[0])  # "paxlovid 5-day" is paxlovid
    return brands


def split_passages(text: str, size: int = 180) -> list[str]:
    """Pack whole lines into passages of about `size` words; never cut inside a sentence."""
    units = []
    for line in text.split("\n"):
        pieces = [line]
        if len(line.split()) > size:
            pieces = re.split(r"(?<=[.;])\s+(?=[A-Z(\u2022])|\s+(?=\u2022 )", line)
        for k, piece in enumerate(pieces):
            words = piece.split()  # only a wall of text with no sentence end is cut by length
            for j in range(0, len(words), 300):
                units.append(("\n" if k == 0 and j == 0 else " ", " ".join(words[j:j + 300])))
    passages, current, count = [], [], 0
    for unit in units:
        n = len(unit[1].split())
        if current and count + n > size:
            carry = []
            if len(current) > 1 and len(current[-1][1].split()) <= 12 and current[-1][1][-1] not in ".;)":
                carry = [current.pop()]  # a heading belongs with the text after it
            passages.append(current)
            current, count = carry, sum(len(u[1].split()) for u in carry)
        current.append(unit)
        count += n
    if current:
        passages.append(current)
    return ["".join(sep + t for sep, t in p).strip() for p in passages]


def says_something(passage: str) -> bool:
    """False only for a bare heading or figure name. When unsure keep it: a lost contraindication is worse than clutter."""
    return (len(passage.split()) > 8 or bool(NONE_LISTED.search(passage))
            or bool(re.search(r"(?<![A-Za-z])[a-z]{4}|\d\s*(mg|mcg|mL|g|%|\u00b0|\u00ba|degrees)", passage)))


def record(**fields) -> dict:
    digest = hashlib.sha256(fields["text"].encode()).hexdigest()
    return {**fields, "set_id": fields["spl_set_id"], "url": fields["canonical_url"],
            "passage_sha256": digest, "sha256_hash": digest,
            "provenance_verified": True, "provenance_status": "verified_authoritative"}


def chunks_for(drug: str, alias: str, label: dict):
    sid = label["set_id"]
    slug = re.sub(r"[^a-z0-9]+", "_", drug.lower()).strip("_")
    form = label["form"] or "Unspecified form"
    shown = f"{drug} ({alias})" if alias else drug
    for section, texts in label["sections"].items():
        sec_slug = section.lower().replace(" ", "_").replace("&", "and")
        for i, passage in enumerate(p for p in split_passages("\n".join(texts)) if says_something(p)):
            yield record(
                chunk_id=f"spl_{sid[:8]}_{slug}_{sec_slug}-c{i}", document_id=f"DailyMed_{sid}",
                title=f"{drug} ({form}) - {section}", official_label=label["title"][:200] or f"{drug} ({form})",
                drug_name=drug, drug_alias=alias, product_name=f"{drug} ({form})", formulation=form,
                spl_set_id=sid, spl_version=f"v{label['version']} ({label['effective'][:8]})",
                section=section, medical_domain="pharmacotherapy", source_id="dailymed", source_type="DailyMed",
                source_name="National Library of Medicine DailyMed",
                publisher="U.S. National Library of Medicine / FDA",
                canonical_url=f"https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid={sid}",
                text=f"{shown} ({form}) - {section}: {passage}", raw_passage=passage)


TOPIC_SECTIONS = [("symptom|signs of", "Symptoms"), ("treat|cured|manage", "Treatment"), ("diagnos|test", "Diagnosis"),
                  ("prevent|avoid|lower", "Prevention"), ("at risk|risk for|likely", "Risk Factors"), ("cause|spread", "Causes"),
                  ("complication|problems", "Complications")]


def topic_text(summary: str) -> list[tuple[str, str]]:
    """(section, text) pairs of a MedlinePlus summary, split at its question headings."""
    found = []
    for part in re.split(r"(?=<h3)", summary):
        m = re.match(r"<h3[^>]*>(.*?)</h3>", part, re.S)
        heading = re.sub(r"<[^>]+>", "", m.group(1)).lower() if m else ""
        section = next((name for pat, name in TOPIC_SECTIONS if re.search(pat, heading)), "Overview")
        t = re.sub(r"\s+", " ", part)
        t = re.sub(r"<li[^>]*>", " \u2022 ", t)
        t = re.sub(r"</(p|ul|ol|h3)>", "\n", t)
        lines = [re.sub(r"\s+", " ", l).strip() for l in html.unescape(re.sub(r"<[^>]+>", "", t)).split("\n")]
        t = re.sub(r":\n\u2022", ": \u2022", "\n".join(l for l in lines if l))
        if len(t.split()) >= 5:
            found.append((section, t))
    return found


def topics() -> list:
    root = ET.parse(TOPICS_XML).getroot()
    return [(t, root.get("date-generated")) for t in root if t.get("language") == "English"]


def topic_chunks():
    for topic, generated in topics():
        name, url = topic.get("title"), topic.get("url")
        also = [a.text for a in topic.findall("also-called") if a.text]
        shown = f"{name} (also called {', '.join(also[:4])})" if also else name
        # MedlinePlus's own cross-references ("Myocardial Infarction" -> Heart Attack); "Pain, Abdominal" index forms skipped
        also += [r.text for r in topic.findall("see-reference") if r.text and "," not in r.text and r.text not in also]
        count = collections.Counter()
        for section, text in topic_text(topic.findtext("full-summary") or ""):
            for passage in split_passages(text):
                sec_slug = section.lower().replace(" ", "_")
                yield record(
                    chunk_id=f"mplus_{topic.get('id')}_{sec_slug}-c{count[section]}", document_id=f"MedlinePlus_{topic.get('id')}",
                    title=f"{name} - {section}", official_label=f"MedlinePlus: {name}", drug_name="", drug_alias="",
                    topic_name=name, also_called=also, product_name=name, formulation="Patient Health Education Topic",
                    spl_set_id=f"medlineplus_{topic.get('id')}", spl_version=generated, section=section,
                    medical_domain="patient_education", source_id="medlineplus", source_type="MedlinePlus",
                    source_name="National Library of Medicine MedlinePlus",
                    publisher="U.S. National Library of Medicine / NIH", canonical_url=url,
                    text=f"{shown} - {section}: {passage}", raw_passage=passage)
                count[section] += 1


def source_pages():
    """(file, source, page) for each reviewed source file in data/knowledge_sources (scripts/add_knowledge_source.py)."""
    for path in sorted(SOURCES.glob("*.json")):
        source = json.loads(path.read_text(encoding="utf-8"))
        for i, page in enumerate(source["pages"]):
            yield path, source, i, page


def source_chunks():
    for path, src, i, page in source_pages():
        digest = hashlib.sha256(json.dumps(page["sections"], sort_keys=True).encode()).hexdigest()
        assert digest == page["text_sha256"], f"{path.name} was edited after it was fetched: add it again"
        topic, sid = src["topic"], f"source_{path.stem}_{i}"
        shown = f"{topic} (also called {', '.join(src['also_called'][:4])})" if src["also_called"] else topic
        count = collections.Counter()
        for part in page["sections"]:
            for passage in split_passages(part["text"]):
                yield record(
                    chunk_id=f"{sid}_{part['section'].lower().replace(' ', '_')}-c{count[part['section']]}",
                    document_id=f"Source_{path.stem}", title=f"{topic} - {part['section']}",
                    official_label=f"{src['publisher']}: {page['page_title']}", drug_name="", drug_alias="",
                    topic_name=topic, also_called=src["also_called"], product_name=topic, formulation="Clinical Reference",
                    spl_set_id=sid, spl_version=page.get("last_updated") or page["retrieved"], section=part["section"],
                    medical_domain="clinical_reference", source_id="knowledge_sources", source_type=src["publisher"],
                    source_name=src["publisher"], publisher=src["publisher"], license=src["license"],
                    retrieved=page["retrieved"], canonical_url=page["url"],
                    text=f"{shown} - {part['section']}: {passage}", raw_passage=passage)
                count[part["section"]] += 1


def source_manifest() -> list[dict]:
    return [{"file": path.name, "topic": src["topic"], "publisher": src["publisher"], "license": src["license"],
             "url": page["url"], "page_updated": page.get("last_updated"), "retrieved": page["retrieved"],
             "text_sha256": page["text_sha256"]} for path, src, _, page in source_pages()]


def check(chunks: list[dict], labels: dict) -> None:
    """Fails on the defects of the old corpus: template text, fake IDs, altered passages."""
    assert chunks, "empty corpus"
    assert len({c["chunk_id"] for c in chunks}) == len(chunks), "duplicate chunk IDs"
    drugs = {c["drug_name"] for c in chunks} - {""}
    shared = collections.defaultdict(set)
    source = {f"medlineplus_{t.get('id')}": " ".join(" ".join(x for _, x in topic_text(t.findtext("full-summary") or "")).split())
              for t, _ in topics()}
    source.update({f"source_{path.stem}_{i}": " ".join(" ".join(x["text"] for x in page["sections"]).split())
                   for path, _, i, page in source_pages()})
    for c in chunks:
        sid = c["set_id"]
        if sid not in source:
            xml = fetch_xml(sid)
            assert xml and hashlib.sha256(xml).hexdigest() == labels[sid]["xml_sha256"], f"label changed: {sid}"
            label = parse_label(xml)
            label["listed_as"] = labels[sid].get("listed_as", "")
            assert label["set_id"] == sid and matches(c["drug_name"], label), f"wrong product: {c['drug_name']} {sid}"
            source[sid] = " ".join(" ".join(t.split()) for ts in label["sections"].values() for t in ts)
        assert " ".join(c["raw_passage"].split()) in source[sid], f"passage is not in its label: {c['chunk_id']}"
        assert c["sha256_hash"] == hashlib.sha256(c["text"].encode()).hexdigest()
        for s in re.split(r"(?<=[.;:])\s+", c["raw_passage"]) if c["drug_name"] else ():
            if len(s.split()) >= 8:
                shared[re.sub(re.escape(c["drug_name"]), "<D>", s, flags=re.I)].add(c["drug_name"])
    bad = [l["drug"] for l in labels.values() if not HUMAN_LABEL.match(l["doc_type"]) or any(NOT_MEDICINE.search(a) for a in l["approvals"])]
    assert not bad, f"not a human medicine label: {bad}"
    worst, users = max(shared.items(), key=lambda kv: len(kv[1]))
    print(f"most shared sentence: {len(users)} of {len(drugs)} drugs: {worst[:120]!r}")
    # The template corpus scored 208 of 231 here. Standard FDA wording is shared, but by far fewer.
    assert len(users) < 0.6 * len(drugs), "corpus looks templated"
    print(f"CHECK PASSED: {len(chunks)} passages, {len(drugs)} drugs, {len(labels)} labels, "
          f"{len({c['document_id'] for c in chunks if not c['drug_name']})} health topics")


def rebuild_sources(read_dir: Path, write_dir: Path) -> list[dict]:
    """Drug-label passages from read_dir, health topics and SOURCES rebuilt, checked, written to write_dir.
    Each file is written whole and then moved into place, so a failed run leaves the published files as they were."""
    manifest = json.loads((read_dir / "candidate_provenance_manifest.json").read_text(encoding="utf-8"))
    chunks = [c for c in json.loads((read_dir / "candidate_chunks.json").read_text(encoding="utf-8")) if c["drug_name"]]
    chunks += [*topic_chunks(), *source_chunks()]
    check(chunks, manifest["labels"])
    manifest["total_chunks"] = len(chunks)
    manifest["sources"] = source_manifest()
    write_dir.mkdir(parents=True, exist_ok=True)
    for name, data, indent in [("candidate_chunks.json", chunks, 0), ("candidate_provenance_manifest.json", manifest, 1)]:
        tmp = write_dir / (name + ".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=indent), encoding="utf-8")
        os.replace(tmp, write_dir / name)
    return chunks


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    chunks_path, manifest_path = OUT / "candidate_chunks.json", OUT / "candidate_provenance_manifest.json"
    if "--sources" in sys.argv:  # health topics and source files only; the drug labels are kept as they are
        chunks = rebuild_sources(OUT, OUT)
        # The evaluation index (evaluation/run_answer_facts.py) is not read by the app: --no-index skips it (DEC-089)
        return None if "--no-index" in sys.argv else build_index(chunks)
    if "--check" in sys.argv or "--index" in sys.argv:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        chunks = json.loads(chunks_path.read_text(encoding="utf-8"))
        check(chunks, manifest["labels"])
        return build_index(chunks) if "--index" in sys.argv else check_index(chunks)

    if not TOPICS_XML.exists():
        TOPICS_XML.parent.mkdir(parents=True, exist_ok=True)
        page = get("https://medlineplus.gov/xml.html").text
        TOPICS_XML.write_bytes(get(re.search(r'https://medlineplus\.gov/xml/mplus_topics_\d[^"]+\.xml', page).group(0)).content)
    chunks, labels, missing = [], {}, []
    names = catalogue()
    with cf.ThreadPoolExecutor(6) as pool:
        for drug, found in pool.map(find_labels, names):
            print(f"{drug}: " + ("; ".join(f"{l['title'][:70]} [{len(l['sections'])} sections]" for l in found) or "MISSING"), flush=True)
            if not found:
                missing.append(drug)
            for label in found:
                if label["set_id"] in labels:
                    print(f"  skipped: same label as {labels[label['set_id']]['drug']}")
                    continue
                chunks.extend(chunks_for(drug, names[drug], label))
                labels[label["set_id"]] = {
                    "drug": drug, "title": label["title"], "listed_as": label.get("listed_as", ""), "spl_version": label["version"],
                    "effective": label["effective"], "xml_sha256": label["xml_sha256"],
                    "ingredients": sorted(label["moieties"]), "routes": sorted(label["routes"]), "form": label["form"],
                    "doc_type": label["doc_type"], "approvals": label["approvals"],
                }
    brands = {}
    covered = [d for d in names if d not in missing]
    with cf.ThreadPoolExecutor(6) as pool:
        for drug, found in zip(covered, pool.map(brands_for, covered)):
            for brand in found:
                brands.setdefault(brand, drug)
    print(f"{len(brands)} brand names", flush=True)
    chunks.extend(topic_chunks())
    chunks.extend(source_chunks())
    check(chunks, labels)
    chunks_path.write_text(json.dumps(chunks, ensure_ascii=False, indent=0), encoding="utf-8")
    manifest_path.write_text(json.dumps({
        "corpus_version": f"real-{time.strftime('%Y-%m-%d')}",
        "total_chunks": len(chunks), "missing_drugs": missing, "brands": brands, "labels": labels, "sources": source_manifest(),
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(labels)} labels, {len(chunks)} passages, missing: {missing}", flush=True)

    build_index(chunks)


def build_index(chunks: list[dict]) -> None:
    import faiss
    import numpy as np
    from sentence_transformers import SentenceTransformer
    from rag_module.retrieval.bm25_retriever import BM25Retriever

    model = SentenceTransformer("BAAI/bge-small-en")
    print(f"indexing {len(chunks)} passages on {model.device}", flush=True)
    emb = model.encode([c["text"] for c in chunks], batch_size=64, normalize_embeddings=True, show_progress_bar=False)
    index = faiss.IndexFlatIP(emb.shape[1])
    index.add(np.asarray(emb, dtype=np.float32))
    faiss.write_index(index, str(OUT / "candidate_index.bin"))
    # The app finds each passage's vector by this hash, so passages published later do not make the index wrong (DEC-106)
    (OUT / "candidate_index_sha256.json").write_text(json.dumps([c["sha256_hash"] for c in chunks]), encoding="utf-8")
    bm25 = BM25Retriever()
    bm25.fit(chunks)
    bm25.save(OUT / "candidate_bm25.pkl")
    with open(OUT / "candidate_meta.pkl", "wb") as f:
        pickle.dump(chunks, f)
    check_index(chunks)


def check_index(chunks: list[dict]) -> None:
    import faiss
    from rag_module.retrieval.bm25_retriever import BM25Retriever

    with open(OUT / "candidate_meta.pkl", "rb") as f:
        meta = pickle.load(f)
    count = faiss.read_index(str(OUT / "candidate_index.bin")).ntotal
    assert [m["sha256_hash"] for m in meta] == [c["sha256_hash"] for c in chunks], "index is out of date"
    assert count == len(chunks) == BM25Retriever.load(OUT / "candidate_bm25.pkl").corpus_size, "index sizes differ"
    print(f"INDEX CHECK PASSED: {count} passages")


if __name__ == "__main__":
    main()
