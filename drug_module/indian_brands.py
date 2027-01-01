"""
Ingredients of Indian brand names, from the Common Drug Codes for India (C-DAC, CC BY 4.0) (DEC-111).
Data: data/indian_brands.json.gz, written by scripts/build_indian_brands.py. Not in Git: its licence speaks of use within India.
Without the file, brands stay "not recognised".
"""
import gzip
import json
import logging
import re
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger("drug_module.indian_brands")
BRANDS_FILE = Path(__file__).resolve().parent.parent / "data" / "indian_brands.json.gz"

# Words that say how much or in what form, never what is in it. "mr" is absent: on Indian packs it can mean an added muscle relaxant.
NOT_AN_INGREDIENT = re.compile(
    r"\d+(mg|mcg|g|gm|ml|iu|k)?|mg|mcg|gm?|ml|iu|units?|tab(let)?s?|cap(sule)?s?|inj(ection)?|syp|syrup|susp(ension)?|drops?|cream|gel|"
    r"ointment|oral|ip|bp|usp|sr|er|xr|xl|cr|od|la|dt|ds|duo|retard")
# What a brand sold only for the nose, skin, eye, ear or mouth is called on a prescription (DEC-112)
LOCAL_FORM = re.compile(r"drops?|spray|cream|gel|ointment|lotion|shampoo|soap|powder|solution|mouthwash|nasal|nose|eye|ear|skin|topical")
TOKEN = re.compile(r"[a-z]{2,}(?=\d)|[a-z0-9]+")
FORM_FIRST = {"tab", "tabs", "tablet", "cap", "caps", "capsule", "inj", "injection", "syp", "syrup", "t", "c"}


@lru_cache(maxsize=1)
def _file() -> dict:
    try:
        return json.loads(gzip.decompress(BRANDS_FILE.read_bytes()))
    except (OSError, ValueError) as e:
        logger.warning(f"Indian brand list unavailable, brands are reported as not recognised: {e}")
        return {}


def load() -> Dict[str, List[List[str]]]:
    """{brand: [ingredients of each mix sold under that name]}"""
    return _file().get("brands", {})


def local_only() -> Dict[str, str]:
    """{brand listed only as a nose, skin, eye, ear or mouth product: which}"""
    return _file().get("local_only", {})


@lru_cache(maxsize=1)
def ordinary_words() -> frozenset:
    """First words of brands that are also ordinary words ("pan", "day")."""
    return frozenset(_file().get("ordinary", []))


def words(name: str) -> List[str]:
    """ "Glycomet-GP1" -> glycomet, gp, 1. The list and the lookup both use this, so they always agree."""
    return TOKEN.findall(name.lower())


def unread(rest: List[str]) -> List[str]:
    return [w for w in rest if not NOT_AN_INGREDIENT.fullmatch(w) and not LOCAL_FORM.fullmatch(w)]


def find(name: str) -> Optional[Tuple[str, List[str]]]:
    """(longest brand the name starts with, words left over that may mean another ingredient)"""
    written = words(name)
    if len(written) > 1 and written[0] in FORM_FIRST:
        written = written[1:]
    partly = None
    for seq in (written, unread(written)):  # the second finds "Telma 40 H" as "telma h"
        for n in range(len(seq), 0, -1):
            brand = " ".join(seq[:n])
            if brand in load():
                rest = unread(seq[n:])
                if not rest:
                    return brand, []
                partly = partly or (brand, rest)
                break
    return partly


# Around a medicine name: "side effects of mox", "mox 500", "mox ke side effects"
BEFORE_NAME = re.compile(r"\b(of|take|taking|what is)\s+$", re.IGNORECASE)
AFTER_NAME = re.compile(r"\s+(\d|side effect|dos(e|age)\b|tablet|capsule|k[eia]\b|safe\b)", re.IGNORECASE)


def mentioned(text: str) -> List[str]:
    """Brands named in free text, as written. A brand that is also an ordinary word counts only when written like a name
    ("Pan D", "Pan 40") and not at the start of a sentence."""
    spots, found, i = list(TOKEN.finditer(text.lower())), [], 0

    def joined(a, b):
        return re.fullmatch(r"[\s-]*", text[spots[a].end():spots[b].start()])

    while i < len(spots):
        end = i
        while end + 1 < min(i + 6, len(spots)) and joined(end, end + 1):
            end += 1
        for j in range(end, i - 1, -1):
            seq = [s[0] for s in spots[i:j + 1]]
            if len(seq[0]) < 3 or not unread(seq[:1]):  # "tablet can"
                continue
            if " ".join(seq) not in load() and (NOT_AN_INGREDIENT.fullmatch(seq[-1]) or " ".join(unread(seq)) not in load()):
                continue
            in_place = len(spots) == 1 or BEFORE_NAME.search(text[:spots[i].start()]) or AFTER_NAME.match(text[spots[j].end():])
            if seq[0] in ordinary_words() or len(seq[0]) == 3 and not in_place:  # three letters are often an abbreviation
                written = text[spots[i].start():spots[min(j + 1, end) if j == i else j].end()]
                if not re.fullmatch(r"[A-Z][a-z]+([\s-]*([A-Z]+|\d+))+", written) or re.search(r"(^|[.?!])\s*$", text[:spots[i].start()]):
                    continue
            while j < end and LOCAL_FORM.fullmatch(spots[j + 1][0]):  # "Volini gel" names the form too
                j += 1
            found.append(text[spots[i].start():spots[j].end()])
            i = j
            break
        i += 1
    return list(dict.fromkeys(found))
