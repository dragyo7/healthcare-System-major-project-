"""
Compares a new prescription with what is recorded about the patient, using the medicine's own FDA label (DEC-110).
Data: data/corpus_real/patient_quotes.json.gz, written by scripts/build_patient_quotes.py. Unreviewed label extracts.
Whatever cannot be compared is returned in `not_checked`, so silence never means "safe".
"""
import gzip
import json
import logging
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

from drug_module.label_evidence import keys

logger = logging.getLogger("drug_module.patient_checks")
QUOTES_FILE = Path(__file__).resolve().parent.parent / "data" / "corpus_real" / "patient_quotes.json.gz"
REDUCED_KIDNEY_FUNCTION = 60  # eGFR in mL/min/1.73 m2; below it FDA's renal guidance speaks of impairment

_AMOUNT = re.compile(r"(\d+(?:\.\d+)?)\s*(mcg|µg|mg|g|gm)\b(?!\s*/)", re.I)
_MG = {"mcg": 0.001, "µg": 0.001, "mg": 1, "g": 1000, "gm": 1000}
# The whole frequency must be one of these forms. Anything else ("morning, evening", "once every 3 days") is not readable.
_COUNTS = {"od": 1, "qd": 1, "hs": 1, "bd": 2, "bid": 2, "tds": 3, "tid": 3, "qid": 4, "qds": 4, "once": 1, "twice": 2, "thrice": 3,
           "one time": 1, "two times": 2, "three times": 3, "four times": 4, "five times": 5, "six times": 6, "daily": 1, "every day": 1}
_FREQUENCY = re.compile(
    rf"(?:(?P<word>{'|'.join(_COUNTS)})|(?P<count>[1-6]) times?|(?:every|q) ?(?P<hours>\d+) ?(?:h|hrs?|hours?|hourly)|(?P<hourly>\d+) hourly"
    r"|(?P<slots>\d ?- ?\d ?- ?\d(?: ?- ?\d)?))"
    r"(?: (?:daily|a day|per day|every day|each day))?"
    r"(?: (?:at night|at bedtime|in the morning|in the evening|(?:after|before|with) (?:food|meals?|breakfast|lunch|dinner)))?"
    r"(?: (?:for|x) \d+ (?:days?|weeks?|months?))?")


@lru_cache(maxsize=1)
def load() -> Dict[str, Any]:
    try:
        return json.loads(gzip.decompress(QUOTES_FILE.read_bytes()))["medicines"]
    except (OSError, ValueError, KeyError) as e:
        logger.error(f"Label quotes for patient checks unavailable, everything is reported as not checked: {e}")
        return {}


def label_says(ingredient: str) -> Dict[str, Any]:
    return next((load()[n] for k in keys(ingredient) for n in (k, f"{k} (oral)") if n in load()), {})


def mg_per_day(name: str, dosage: str, frequency: str) -> Optional[float]:
    """The prescribed daily amount in mg, or None when it is not plainly written. Never guessed."""
    f = _FREQUENCY.fullmatch(" ".join(frequency.replace(".", "").lower().split()))
    if not f:
        return None
    hours = int(f["hours"] or f["hourly"] or 0)
    times = _COUNTS[f["word"]] if f["word"] else int(f["count"]) if f["count"] else 24 / hours if hours else \
        sum(int(d) for d in re.findall(r"\d", f["slots"] or ""))
    one = _AMOUNT.fullmatch(dosage.strip())
    count = 1.0
    if not one:
        tablets = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(?:tab(?:let)?s?|cap(?:sule)?s?)", dosage.strip(), re.I)
        strengths = list(_AMOUNT.finditer(name))
        if not tablets or len(strengths) != 1 or re.search(r"\d\s*[/+]\s*\d", name):
            return None
        one, count = strengths[0], float(tablets[1])
    return float(one[1]) * _MG[one[2].lower()] * count * times or None


def check(medicines: List[Dict[str, Any]], pregnancy: Optional[str], egfr: Optional[float], gender: Optional[str]) -> Dict[str, List]:
    """medicines: name, dosage, frequency, active_ingredients. Returns notes about them and what was not checked."""
    notes: List[Dict[str, Any]] = []
    no_label: Dict[str, List[str]] = {"pregnancy": [], "breastfeeding": [], "kidney": []}
    warned: Dict[str, List[str]] = {"pregnancy": [], "kidney": []}
    dose_not_compared = []
    prescribed: Dict[str, List] = {}  # ingredient -> its rows as (medicine, mg a day), added up below

    def note(medicine: Dict, topic: str, finding: str, quote: Dict, needs_reason: bool) -> None:
        if not any(n["check"] == topic and n["label_quote"] == quote["quote"] for n in notes):
            notes.append({"medication": medicine["name"], "check": topic, "finding": finding, "needs_reason": needs_reason,
                          "label_quote": quote["quote"], "label_section": quote["section"], "label_url": quote["url"]})

    male = (gender or "").strip().lower() in ("male", "m")
    for medicine in medicines:
        name = medicine["name"]
        labels = [label_says(i) for i in medicine["active_ingredients"]] or [{}]
        for says in labels:
            if pregnancy in ("pregnant", "breastfeeding") and not male:
                topic = "pregnancy" if pregnancy == "pregnant" else "breastfeeding"
                if topic in says:
                    note(medicine, topic, f"The patient is recorded as {pregnancy}.", says[topic], says[topic]["against"])
                else:
                    no_label[topic].append(name)
            elif says.get("pregnancy", {}).get("against"):
                warned["pregnancy"].append(name)

            limit = says.get("kidney_limit")
            if egfr is None:
                warned["kidney"] += [name] if limit else []
            elif limit and egfr < limit["egfr_below"]:
                note(medicine, "kidney", f"The recorded eGFR is {egfr:g}.", limit, True)
            elif egfr < REDUCED_KIDNEY_FUNCTION:
                if "kidney" in says or limit:
                    note(medicine, "kidney", f"The recorded eGFR is {egfr:g}.", says.get("kidney") or limit, False)
                else:
                    no_label["kidney"].append(name)

        mg = mg_per_day(name, medicine["dosage"], medicine["frequency"])
        if mg and len(labels) == 1 and "max_dose" in labels[0]:
            prescribed.setdefault(medicine["active_ingredients"][0], []).append((medicine, mg))
        else:
            dose_not_compared.append(name)

    for ingredient, taken in prescribed.items():
        most, total = label_says(ingredient)["max_dose"], sum(mg for _, mg in taken)
        medicine = {"name": " + ".join(dict.fromkeys(m["name"] for m, _ in taken))}
        if total > most["highest_mg_per_day"]:
            note(medicine, "dose", f"Prescribed: {total:g} mg a day. The highest daily amount in the label's dosing section is "
                                   f"{most['highest_mg_per_day']:g} mg.", most, True)
        elif total > most["mg_per_day"]:
            note(medicine, "dose", f"Prescribed: {total:g} mg a day. That is above the limit quoted here. The label's dosing section also names up to "
                                   f"{most['highest_mg_per_day']:g} mg, for example for another use. Check which applies.", most, False)

    def names(found: List[str]) -> str:
        return ", ".join(dict.fromkeys(found))

    not_checked = []
    if dose_not_compared:
        not_checked.append(f"Dose: {names(dose_not_compared)} (daily dose not readable, or no daily maximum found in the label)")
    not_checked.append("Duration of treatment")
    if not pregnancy and not male:
        extra = f". The label warns about pregnancy: {names(warned['pregnancy'])}" if warned["pregnancy"] else ""
        not_checked.append(f"Pregnancy and breastfeeding: not recorded{extra}")
    for topic, title in (("pregnancy", "Pregnancy"), ("breastfeeding", "Breastfeeding"), ("kidney", "Kidney function")):
        if no_label[topic]:
            not_checked.append(f"{title}: no clear label advice found for {names(no_label[topic])}")
    if egfr is None:
        extra = f". The label sets a kidney limit: {names(warned['kidney'])}" if warned["kidney"] else ""
        not_checked.append(f"Kidney function: eGFR not recorded{extra}")
    return {"notes": notes, "not_checked": not_checked + ["Liver function", "Age and weight"]}
