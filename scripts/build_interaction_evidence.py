"""
Find what FDA labels themselves say about pairs of drugs, word for word.

Reads the label passages in data/corpus_real and writes data/corpus_real/interaction_evidence.json.
A record means "the label of `drug` says this about `other`". `via` is "name" when the sentence names
the drug, or the FDA class it names (the label says "NSAIDs" and ibuprofen is an NSAID).

No severity is assigned: only the label section the sentence comes from. These are unreviewed
extracts for a clinician to check, not rules. A pair with no record is NOT known to be safe.

It also writes pair_quotes.json.gz: the best two quotes per pair plus the drug names, small enough to
commit. That is the file the application reads (drug_module/label_evidence.py).

    venv/Scripts/python scripts/build_interaction_evidence.py            # build (needs the network)
    venv/Scripts/python scripts/build_interaction_evidence.py --pairs    # only rewrite pair_quotes.json.gz
    venv/Scripts/python scripts/build_interaction_evidence.py --check    # verify it and the rule files
"""
import collections
import concurrent.futures as cf
import gzip
import json
import re
import sys

from build_real_corpus import OUT, ROOT, RXNORM, get

sys.path.insert(0, str(ROOT))
from drug_module.label_evidence import needs_reason  # noqa: E402

EVIDENCE = OUT / "interaction_evidence.json"
PAIRS = OUT / "pair_quotes.json.gz"
RULES = ROOT / "data" / "rules" / "medication_interactions"
SECTIONS = ["Contraindications", "Boxed Warning", "Drug Interactions", "Warnings & Precautions"]

# How labels write a class -> the FDA class names (EPC) it stands for.
CLASS_TERMS = {
    r"nsaids?|non-?steroidal anti-?inflammatory": ["Nonsteroidal Anti-inflammatory Drug"],
    r"ace[ -]inhibitors?|angiotensin[ -]converting enzyme inhibitors?": ["Angiotensin Converting Enzyme Inhibitor"],
    r"angiotensin (ii )?receptor (antagonist|blocker)s?|arbs": ["Angiotensin 2 Receptor Blocker"],
    r"ssris?|selective serotonin reuptake inhibitors?": ["Serotonin Reuptake Inhibitor"],
    r"snris?": ["Serotonin and Norepinephrine Reuptake Inhibitor"],
    r"tricyclic antidepressants?": ["Tricyclic Antidepressant"],
    r"triptans?": ["Serotonin-1b and Serotonin-1d Receptor Agonist"],
    r"maois?|monoamine oxidase inhibitors?|mao inhibitors?": ["Monoamine Oxidase Inhibitor"],
    r"opioids?|opioid analgesics?": ["Opioid Agonist", "Partial Opioid Agonist"],
    r"benzodiazepines?": ["Benzodiazepine"],
    r"beta[ -](adrenergic )?blockers?|beta-adrenergic blocking agents?": ["beta-Adrenergic Blocker"],
    r"calcium channel blockers?": ["Calcium Channel Blocker", "Dihydropyridine Calcium Channel Blocker"],
    r"loop diuretics?": ["Loop Diuretic"],
    r"thiazides?|thiazide diuretics?": ["Thiazide Diuretic", "Thiazide-like Diuretic"],
    r"potassium[ -]sparing diuretics?": ["Potassium-sparing Diuretic", "Aldosterone Antagonist"],
    r"organic nitrates?|nitrates": ["Nitrate Vasodilator"],
    r"statins?|hmg-coa reductase inhibitors?": ["HMG-CoA Reductase Inhibitor"],
    r"proton pump inhibitors?|ppis?": ["Proton Pump Inhibitor"],
    r"sulfonylureas?": ["Sulfonylurea"],
    r"macrolides?|macrolide antibiotics?": ["Macrolide Antimicrobial", "Macrolide"],
    r"fluoroquinolones?|quinolones?": ["Fluoroquinolone Antibacterial"],
    r"tetracyclines": ["Tetracycline-class Drug"],
    r"penicillins": ["Penicillin-class Antibacterial"],
    r"aminoglycosides?": ["Aminoglycoside Antibacterial"],
    r"corticosteroids?": ["Corticosteroid"],
    r"azole antifungals?": ["Azole Antifungal"],
}
NO_EFFECT = re.compile(r"\b(no|not|without)\b[^.;]{0,60}\b(interaction|effect|affect|alter|change|influence|difference)", re.I)


def plain(name: str) -> str:
    return re.sub(r"\(.*?\)", "", name).strip().lower()


def fda_classes(drug: str) -> list[str]:
    r = get(f"{RXNORM}/rxclass/class/byDrugName.json", drugName=drug, relaSource="FDASPL", relas="has_epc")
    found = r.json().get("rxclassDrugInfoList", {}).get("rxclassDrugInfo", []) if r else []
    return sorted({i["rxclassMinConceptItem"]["className"] for i in found})


def quotes(passage: str) -> list[str]:
    """Whole lines when short, so a list keeps the sentence that introduces it; else sentences."""
    out = []
    for line in passage.split("\n"):
        out += [line] if len(line.split()) <= 80 else re.split(r"(?<=[.;])\s+(?=[A-Z(\u2022])", line)
    return [q.strip() for q in out if len(q.split()) >= 6]


def build() -> None:
    chunks = [c for c in json.loads((OUT / "candidate_chunks.json").read_text(encoding="utf-8")) if c["drug_name"]]
    spoken = {}
    for c in chunks:
        for n in (plain(c["drug_name"]), c["drug_alias"].lower()):
            if len(n) >= 5:
                spoken[n] = plain(c["drug_name"])
        # "diclofenac sodium" is written "diclofenac" in other labels
        short = re.sub(r" (sodium|potassium|carbonate|acetate|succinate|fumarate|decanoate|propionate|bromide)$", "", plain(c["drug_name"]))
        if len(short) >= 5:
            spoken.setdefault(short, plain(c["drug_name"]))
    singles = sorted({d for d in spoken.values() if "/" not in d})
    with cf.ThreadPoolExecutor(6) as pool:
        classes = dict(zip(singles, pool.map(fda_classes, singles)))
    members = collections.defaultdict(list)
    for drug, names in classes.items():
        for n in names:
            members[n].append(drug)
    by_name = re.compile(r"(?<![\w-])(" + "|".join(sorted(map(re.escape, spoken), key=len, reverse=True)) + r")(?![\w-])", re.I)
    by_class = [(re.compile(rf"(?<![\w-])({p})(?![\w-])", re.I), [m for k in ks for m in members[k]], ks) for p, ks in CLASS_TERMS.items()]

    records, seen = [], set()
    for c in chunks:
        if c["section"] not in SECTIONS:
            continue
        drug = plain(c["drug_name"])
        for q in quotes(c["raw_passage"]):
            hits = {spoken[m.group(1).lower()]: "name" for m in by_name.finditer(q)}
            for pattern, drugs, ks in by_class:
                if pattern.search(q):
                    for d in drugs:
                        hits.setdefault(d, ks[0])
            for other, via in hits.items():
                if other in drug.split("/") or other == drug or (drug, other, q) in seen:
                    continue
                seen.add((drug, other, q))
                records.append({"drug": drug, "other": other, "via": via, "section": c["section"], "quote": q,
                                "says_no_effect": bool(NO_EFFECT.search(q)), "chunk_id": c["chunk_id"],
                                "spl_set_id": c["spl_set_id"], "url": c["url"]})
    EVIDENCE.write_text(json.dumps({"review_status": "UNREVIEWED_LABEL_EXTRACTS", "fda_classes": classes,
                                    "records": records}, ensure_ascii=False, indent=0), encoding="utf-8")
    write_pairs()
    check()


# A sentence about being allergic to both drugs is not about taking them together.
NOT_ABOUT_THE_PAIR = re.compile(r"hypersensitiv|allerg|urticaria|anaphyla", re.I)
# Unless it is one contraindication list that names both the allergy and the other treatment.
ALSO_THE_PAIR = re.compile(r"concomitant (use|treatment|administration|therapy)|patients[^.;•]{0,20} taking|within 14 days", re.I)
WARNS = re.compile(r"contraindicat|avoid|increas|decreas|reduc|risk|monitor|toxicit|do not|should not|not recommended|"
                   r"potentiat|hypotens|bleed|caution|syndrome|death|fatal|sedation", re.I)
# "[See Warnings and Precautions (5.4)]" is not itself a warning.
CROSS_REFERENCE = re.compile(r"\[[^\]]*\]|\([^()]*\d\.\d[^()]*\)|\bsee (boxed )?warnings?( and precautions)?|^\W*warnings?( and precautions)?\W", re.I)

# Brands that are ordinary English. Label text cannot tell them apart: "reconcile" never appears there in lowercase,
# while "ella", a real brand, does.
WORDS_NOT_BRANDS = {"reconcile"}


def write_pairs() -> None:
    evidence = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    chunks = json.loads((OUT / "candidate_chunks.json").read_text(encoding="utf-8"))
    topic_words = {w for c in chunks if not c["drug_name"] for w in re.findall(r"[a-z]+", c["raw_passage"].lower())}
    names = {}
    for c in chunks:
        if c["drug_name"]:
            drug = plain(c["drug_name"])
            names[drug] = drug
            if len(c["drug_alias"]) >= 4:
                names.setdefault(c["drug_alias"].lower(), drug)
    for drug in list(names.values()):
        short = re.sub(r" (sodium|potassium|carbonate|acetate|succinate|fumarate|decanoate|propionate|bromide)$", "", drug)
        if len(short) >= 5:
            names.setdefault(short, drug)
    manifest = json.loads((OUT / "candidate_provenance_manifest.json").read_text(encoding="utf-8"))
    for brand, generic in manifest["brands"].items():
        if len(brand) >= 4 and brand not in topic_words and plain(generic) in names:  # "today" is a brand and a word
            names.setdefault(brand, plain(generic))
    # Hormone brands are mostly first names and everyday words (Julie, Heather, Restart): useless in free text.
    hormones = re.compile("estradiol|norethindrone|levonorgestrel|norgest|drospirenone|desogestrel|ethynodiol")
    names = {n: d for n, d in names.items() if n not in WORDS_NOT_BRANDS and not (hormones.search(d) and " " not in n and n not in d)}
    # An ingredient sold only in a combination (sulfamethoxazole) is found under that combination.
    for drug in sorted({d for d in names.values() if "/" in d}, key=lambda d: (d.count("/"), d)):
        for part in drug.split("/"):
            if len(part) >= 5:
                names.setdefault(part, drug)

    # Every word the sources use. A word used as a medicine but found nowhere here is one we know nothing about.
    words = {w for c in chunks for w in re.findall(r"[a-z]{5,}", c["raw_passage"].lower())}

    pairs = collections.defaultdict(list)
    for r in evidence["records"]:
        if not NOT_ABOUT_THE_PAIR.search(r["quote"]) or (r["section"] == "Contraindications" and ALSO_THE_PAIR.search(r["quote"])):
            pairs["|".join(sorted((r["drug"], r["other"])))].append(r)

    def rank(r: dict) -> tuple:
        q = r["quote"]
        return (r["says_no_effect"], not needs_reason(r), not WARNS.search(CROSS_REFERENCE.sub(" ", q)), r["via"] != "name", SECTIONS.index(r["section"]),
                abs(len(q.split()) - 35), q)

    best = {}
    for key, rows in sorted(pairs.items()):
        rows.sort(key=rank)
        # Each label is written about its own drug: when both speak about the pair, quote both, not two from one.
        first_of_each = list({r["drug"]: r for r in reversed(rows)}.values())
        chosen = sorted(first_of_each, key=rank)[:2]
        chosen += [r for r in rows if r not in chosen][:2 - len(chosen)]
        best[key] = [{k: r[k] for k in ("drug", "via", "section", "quote", "url", "chunk_id")} for r in chosen]
    body = json.dumps({"review_status": evidence["review_status"], "names": names, "words": sorted(words),
                       "fda_classes": evidence["fda_classes"], "pairs": best}, ensure_ascii=False, sort_keys=True)
    PAIRS.write_bytes(gzip.compress(body.encode("utf-8"), mtime=0))
    print(f"{PAIRS.name}: {len(best)} pairs, {len(names)} names, {PAIRS.stat().st_size / 1e6:.1f} MB")


def check() -> None:
    chunks = {c["chunk_id"]: c for c in json.loads((OUT / "candidate_chunks.json").read_text(encoding="utf-8"))}
    records = json.loads(EVIDENCE.read_text(encoding="utf-8"))["records"]
    for r in records:
        assert r["quote"] in chunks[r["chunk_id"]]["raw_passage"], f"quote not in label: {r}"
    for rows in json.loads(gzip.decompress(PAIRS.read_bytes()))["pairs"].values():
        for r in rows:
            assert r["quote"] in chunks[r["chunk_id"]]["raw_passage"], f"pair quote not in label: {r}"
    labels = collections.defaultdict(str)
    for c in chunks.values():
        labels[c["spl_set_id"]] += " " + " ".join(c["raw_passage"].split())
    problems = []
    rules = json.loads((RULES / "medication_interactions.json").read_text(encoding="utf-8"))["rules"]
    alternatives = json.loads((RULES / "candidate_alternatives.json").read_text(encoding="utf-8"))
    for name, ev in [(r["rule_id"], r) for r in rules] + [("alternative " + a["rule_id"], a["clinical_evidence"]) for a in alternatives]:
        sid = ev["source_url"].split("setid=")[-1]
        if ev.get("verbatim_passage", "").strip() == "" or " ".join(ev.get("verbatim_passage", "").split()) not in labels.get(sid, ""):
            problems.append(f"{name}: quote not found in label {sid}")
    pairs = {tuple(sorted((r["drug"], r["other"]))) for r in records}
    print(f"{len(records)} label sentences, {len(pairs)} drug pairs; "
          f"{len({tuple(sorted((r['drug'], r['other']))) for r in records if r['via'] == 'name'})} pairs named directly")
    print("\n".join(problems) or "RULE CHECK PASSED: every rule quotes a real label")
    if problems:
        sys.exit(1)


if __name__ == "__main__":
    check() if "--check" in sys.argv else write_pairs() if "--pairs" in sys.argv else build()
