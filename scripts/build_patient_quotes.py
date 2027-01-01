"""
Pull out what each FDA label says about pregnancy, breastfeeding, kidney function and the highest daily dose.

Reads data/corpus_real/candidate_chunks.json, writes data/corpus_real/patient_quotes.json.gz (small enough to
commit), which drug_module/patient_checks.py reads. Every quote is word for word. Extracts, not reviewed rules.

    venv/Scripts/python scripts/build_patient_quotes.py
"""
import gzip
import json
import re
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "data" / "corpus_real"
AGAINST = ("Contraindications", "Boxed Warning")
KIDNEY = re.compile(r"\brenal|kidney|creatinine clearance|\bcrcl\b|\begfr\b|glomerular", re.I)
TOPICS = {
    "pregnancy": re.compile(r"pregnan", re.I),
    "breastfeeding": re.compile(r"breast-?\s?feed|breastfed|lactat|nursing (mother|infant|wom|period)|human milk", re.I),
}
# How plainly a sentence advises, plainest first. A sentence with none of these is background and is not quoted.
ADVICE = [re.compile(p, re.I) for p in (
    r"contraindicat|(should|must) not|do not|not recommended|\bavoid|not be used",
    r"(can|may) (cause|result in) fetal|fetal (harm|toxicity)|discontinue|birth defects? (and|have)|teratogenic",
    r"only if|caution|decision should|advise|insufficient|no adequate|not (been )?established|inform|no available data|not known")]
# Some labels keep their boxed warning under another heading (lisinopril), so this wording counts wherever it stands.
PLAIN_WARNING = re.compile(r"pregnancy is detected,? discontinue|contraindicated (in|during|for use in)[^.;]{0,40}pregnan|"
                           r"cause fetal harm when administered to a pregnant", re.I)
# The same advice in the label's other professional sections. Leaflets are left out: "may harm your unborn baby" is in most of them.
ADVISED_AGAINST = re.compile(
    r"(should|must) not be (used|taken|given|administered)[^.;]{0,60}pregnan|(do not|avoid) (the )?(use|using|taking)[^.;]{0,60}pregnan|"
    r"(not recommended|should be avoided)[^.;]{0,50}pregnan|use in pregnancy should be avoided|not be given to (a )?pregnan|"
    r"can cause (embryo-?\s?)?fetal harm|cause (embryo-?\s?)?fetal harm,? when administered[^.;]{0,30}pregnan", re.I)
NOT_ADVICE_AGAINST = re.compile(r"withheld|delayed|labor|abruptly|extensively|dietary allowance|nonobstetrical|once daily|oral solution|"
                                r"inform (female )?patients|pyrazinamide", re.I)
NOT_A_WARNING = re.compile(r"not known|administered with|other cytotoxic", re.I)  # unknown, or about another medicine
HEADING = re.compile(r"^\d+(\.\d+)*\s")
KIDNEY_ADVICE = [re.compile(p, re.I) for p in (
    r"contraindicat|(should|must) not|do not|not recommended|\bavoid",
    r"reduc|adjust|lower|half|maximum|initial dose|every \d+|no more than|not exceed",
    r"caution|monitor")]
# Animal studies, general statistics, and pregnancy or a kidney problem named as something else than the patient's state.
BACKGROUND = re.compile(r"\brats?\b|\bmice\b|\bmouse\b|rabbit|animal|\bcats\b|background risk|observational|little or no|ectopic|jaundice of pregnancy|"
                        r"cholestatic jaundice|previous term|pyelonephritis of pregnancy|this pregnancy|elderly|kidney development|toxic to the kidney", re.I)
CROSS_REFERENCE = re.compile(r"\[[^\]]*\]|\((see|[^()]*\d\.\d)[^()]*\)|\bsee [A-Z][^.;]*", re.I)
# eGFR limits when a label names a degree and no number: FDA's renal impairment guidance (severe < 30, any impairment < 60).
LIMIT = re.compile(r"(?:egfr|gfr|crcl|cl\s?cr|ccr|creatinine clearance|filtration rate)[^.;]{0,60}?(?:below|less than|under|<|≤)\s*(?:or equal to\s*)?(\d{2})", re.I)
SEVERE = re.compile(r"(severe|advanced|end[- ]stage)[^.;]{0,40}(renal|kidney)", re.I)
IMPAIRED = re.compile(r"(renal|kidney) (impairment|insufficiency|disease|dysfunction)", re.I)
NOT_BEFOREHAND = re.compile(r"develop|although|polycystic", re.I)  # kidney trouble that starts during treatment, or a use of the drug
AMOUNT = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(mcg|micrograms?|mg|milligrams?|g|grams?)\b(?!\s*/\s*(?:kg|m\s?2|m²|ml|min|hour|hr))(?!\s*per\s*(?:kg|kilogram|m\s?2))", re.I)
MAXIMUM = re.compile(r"maximum|not (to )?exceed|no more than|do not take more than", re.I)
DAILY = re.compile(r"per day|daily|/\s?day|a day|24[- ]hours?|in divided doses", re.I)
NOT_THE_ADULT_MAXIMUM = re.compile(r"\||/\s?kg|age group|for ages|inhibitor|metabolizer|maximum (benefit|effect|of \d+ (week|cycle|day|dose))|pediatric|child|adolescen|years of age|infant|initial|starting|renal|hepatic|impairment|crcl|creatinine|"
                                   r"table \d|concomitant|coadminist|co-administ|taking|geriatric|elderly", re.I)

# Amounts that are not one day's dose: a vial, a whole course, a weekly dose.
NOT_A_DAILY_DOSE = re.compile(r"\bvials?\b|reconstitut|dilut|over a period|course of therapy|weekly|a week\b", re.I)

TIMES = [(re.compile(r"\s*(?:tablets?|orally|by mouth|given|administered|[,(\s])*(?:" + p + ")", re.I), n) for p, n in (
    (r"twice|two times|2 times|b\.?i\.?d|every 12 hours", 2), (r"three times|3 times|t\.?i\.?d|every 8 hours", 3),
    (r"four times|(3 or )?4 times|q\.?i\.?d|every 6 hours", 4), (r"every 4 hours", 6))]


def highest(text: str) -> float:
    """The highest daily amount named, in mg: "1000 mg twice daily" is 2000."""
    best = 0.0
    for m in AMOUNT.finditer(text):
        n, unit = float(m[1].replace(",", "")), m[2].lower()
        mg = n / 1000 if unit.startswith(("mc", "mic")) else n if unit.startswith("m") else n * 1000
        best = max(best, mg * next((k for p, k in TIMES if p.match(text, m.end())), 1))
    return best


def sentences(text: str) -> list[str]:
    return [s.strip(" •\t") for s in re.split(r"(?<=[.;])\s+(?=[A-Z(•])|\n|•", text) if len(s.strip(" •\t")) > 5]


def build() -> dict:
    labels: dict = {}
    for c in json.loads((OUT / "candidate_chunks.json").read_text(encoding="utf-8")):
        if c["drug_name"]:
            labels.setdefault(c["drug_name"].lower(), []).append(c)
    result = {}
    for drug, chunks in sorted(labels.items()):
        rows = [(c, s) for c in chunks for s in sentences(c["raw_passage"])]
        found = {}

        def keep(topic: str, candidates: list, advice: list, **more) -> None:
            """The plainest advice among the candidates. A short item of a contraindication list is advice as it stands."""
            graded = []
            for c, s in candidates:
                level = next((i for i, p in enumerate(advice) if p.search(s)), None)
                if level is None and c["section"] == "Contraindications" and len(s) < 80:
                    level = 1
                if level is not None and not BACKGROUND.search(s):
                    graded.append((bool(HEADING.match(s)), level, len(s) > 400, abs(len(s) - 130), c, s))
            if graded and topic not in found:
                *_, c, s = min(graded, key=lambda g: g[:4])
                found[topic] = {"quote": s, "section": c["section"], "url": c["url"], "chunk_id": c["chunk_id"], **more}

        for topic, about in TOPICS.items():
            said = [(c, s) for c, s in rows if about.search(CROSS_REFERENCE.sub(" ", s))]
            keep(topic, [r for r in said if r[0]["section"] == "Contraindications"], ADVICE, against=True)
            keep(topic, [r for r in said if r[0]["section"] == "Boxed Warning"], ADVICE[:2], against=True)
            keep(topic, [r for r in said if topic == "pregnancy" and PLAIN_WARNING.search(r[1]) and not NOT_A_WARNING.search(r[1])], ADVICE, against=True)
            keep(topic, [r for r in said if topic == "pregnancy" and not r[0]["section"].startswith("Patient") and ADVISED_AGAINST.search(r[1])
                         and not NOT_A_WARNING.search(r[1]) and not NOT_ADVICE_AGAINST.search(r[1])], ADVICE, against=True)
            for section in ("Use in Specific Populations", "Warnings & Precautions"):
                keep(topic, [r for r in said if r[0]["section"] == section], ADVICE, against=False)

        kidney = [(c, s) for c, s in rows if KIDNEY.search(CROSS_REFERENCE.sub(" ", s)) and not re.search("pediatric|neonat", s, re.I)]
        limits = []
        for c, s in kidney:
            if c["section"] == "Contraindications" and not NOT_BEFOREHAND.search(s):
                numbers = [int(n) for n in LIMIT.findall(s)]
                limit = max(numbers) if numbers else 30 if SEVERE.search(s) else 60 if IMPAIRED.search(s) else 0
                if limit:
                    limits.append((limit, c, s))
        if limits:
            top = max(limit for limit, _, _ in limits)
            keep("kidney_limit", [(c, s) for limit, c, s in limits if limit == top], [re.compile("")], egfr_below=top)
        for section in ("Dosage & Administration", "Use in Specific Populations", "Warnings & Precautions"):
            keep("kidney", [r for r in kidney if r[0]["section"] == section], KIDNEY_ADVICE)

        dosing = [(c, s) for c, s in rows if c["section"] == "Dosage & Administration"]
        adult = [(c, s) for c, s in dosing if MAXIMUM.search(s) and DAILY.search(s) and highest(s) and not NOT_THE_ADULT_MAXIMUM.search(s)]
        if adult and "/" not in drug:
            best = max(highest(s) for _, s in adult)
            # The highest amount named for any use: only above it is a reason asked, so a use with a higher dose is no false alarm.
            most = max([best, *(highest(s) for _, s in dosing if not NOT_A_DAILY_DOSE.search(s))])
            keep("max_dose", [r for r in adult if highest(r[1]) == best], [MAXIMUM], mg_per_day=best, highest_mg_per_day=most)
        if found:
            result[drug] = found
    return result


if __name__ == "__main__":
    data = build()
    body = json.dumps({"review_status": "UNREVIEWED_LABEL_EXTRACTS", "medicines": data}, ensure_ascii=False, sort_keys=True)
    path = OUT / "patient_quotes.json.gz"
    path.write_bytes(gzip.compress(body.encode("utf-8"), mtime=0))
    print(f"{path.name}: {len(data)} medicines, {path.stat().st_size / 1e6:.2f} MB")
