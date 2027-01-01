"""
What FDA labels themselves say about two drugs, word for word. Unreviewed: no severity, no advice.
Data: data/corpus_real/pair_quotes.json.gz, written by scripts/build_interaction_evidence.py.
If the file is missing every lookup is empty, so callers report "not checked", never "safe".
"""
import gzip
import json
import logging
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List

logger = logging.getLogger("drug_module.label_evidence")
PAIRS_FILE = Path(__file__).resolve().parent.parent / "data" / "corpus_real" / "pair_quotes.json.gz"


# The label's own words for "do not combine these", used to ask the prescriber for a written reason (DEC-105).
_CO_USE = r"(?:concomitant|concurrent|co-?administ\w*|combin\w*|simultaneous)"
_TOGETHER = re.compile(rf"{_CO_USE}|co-?prescri|together|(?:used|use|taken|given) with", re.I)
_DO_NOT_COMBINE = re.compile(
    rf"\bavoid(?:ed)?\b (?:the )?{_CO_USE}"
    rf"|{_CO_USE}[^.;:]{{0,60}}\b(?:should be avoided|(?:is|are) (?:contraindicated|not recommended))"
    rf"|\bdo not (?:co-?administer|use [^.;]{{0,40}}{_CO_USE})"
    rf"|should not be (?:co-?administered|used {_CO_USE}|taken with|given with|combined)|contraindicated (?:with|in patients taking)", re.I)


def needs_reason(quote: Dict[str, Any]) -> bool:
    """True when the label tells people not to combine the pair: any Contraindications text, a Boxed Warning about
    combined use, or "avoid concomitant use" wording elsewhere. It reads wording only; it is not a severity grade."""
    if quote["section"] == "Contraindications":
        return True
    wording = _TOGETHER if quote["section"] == "Boxed Warning" else _DO_NOT_COMBINE
    return bool(wording.search(quote["quote"]))


@lru_cache(maxsize=1)
def load() -> Dict[str, Any]:
    try:
        return json.loads(gzip.decompress(PAIRS_FILE.read_bytes()))
    except (OSError, ValueError) as e:
        logger.error(f"Label evidence unavailable, pairs will be reported as not checked: {e}")
        return {"names": {}, "fda_classes": {}, "words": [], "pairs": {}}


@lru_cache(maxsize=1)
def label_names() -> Dict[str, str]:
    """Generic, brand and short names found on labels, plus the local names in scripts/corpus_drug_names.txt
    -> the drug name used in the evidence."""
    from cds_module.label_answerer import name_aliases
    names = dict(load()["names"])
    for alias, drug in name_aliases().items():
        drug = re.sub(r"\(.*?\)", "", drug).strip().lower()
        if drug in names.values():
            names.setdefault(alias, drug)
    return names


@lru_cache(maxsize=1)
def label_words() -> frozenset:
    """Every ordinary word the sources use; empty when the file is missing."""
    return frozenset(load()["words"])


def drugs_in_class(fda_class: str) -> List[str]:
    return [d for d, classes in load()["fda_classes"].items() if fda_class in classes]


def keys(drug: str) -> List[str]:
    """The names a drug may be stored under."""
    drug = "acetaminophen" if drug == "paracetamol" else drug
    return list(dict.fromkeys([drug, label_names().get(drug, drug)]))


def classes_of(drug: str) -> List[str]:
    """FDA pharmacologic classes (EPC, from NIH RxClass). Empty: no class on record, which says nothing about the drug."""
    return next((c for k in keys(drug) if (c := load()["fda_classes"].get(k))), [])


def label_quotes(drug_a: str, drug_b: str) -> List[Dict[str, str]]:
    """Best quotes about taking drug_a with drug_b (each has drug, section, quote, url, chunk_id)."""
    for a in keys(drug_a):
        for b in keys(drug_b):
            found = load()["pairs"].get("|".join(sorted((a, b))))
            if found:
                return found
    return []
