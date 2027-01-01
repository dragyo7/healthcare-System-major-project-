"""
Drug Normalization Module.
Provides robust clinical drug name normalization using RxNorm terminology mapping
and multi-tier brand/salt/synonym resolution.
"""
import difflib
import re
import sys
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# Attempt to load RxNormNormalizer from RAG module
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

try:
    from rag_module.ingestion.adapters.rxnorm_adapter import RxNormNormalizer
    _rxnorm_normalizer = RxNormNormalizer.get_instance()
except Exception:
    _rxnorm_normalizer = None

from drug_module import indian_brands
from drug_module.label_evidence import label_names, label_words

# Comprehensive fallback synonym dictionary
FALLBACK_SYNONYMS = {
    "tylenol": "paracetamol",
    "acetaminophen": "paracetamol",
    "calpol": "paracetamol",
    "dolo": "paracetamol",
    "crocin": "paracetamol",
    "panadol": "paracetamol",
    "advil": "ibuprofen",
    "motrin": "ibuprofen",
    "brufen": "ibuprofen",
    "nurofen": "ibuprofen",
    "coumadin": "warfarin",
    "jantoven": "warfarin",
    "zestril": "lisinopril",
    "prinivil": "lisinopril",
    "norvasc": "amlodipine",
    "lipitor": "atorvastatin",
    "glucophage": "metformin",
    "plavix": "clopidogrel",
    "eliquis": "apixaban",
    "xarelto": "rivaroxaban",
    "amoxil": "amoxicillin",
    "cipro": "ciprofloxacin",
    "levaquin": "levofloxacin",
    "prilosec": "omeprazole",
    "nexium": "esomeprazole",
    "tegretol": "carbamazepine",
    "lanoxin": "digoxin",
    "lasix": "furosemide",
    "tenormin": "atenolol",
    "cozaar": "losartan",
    "zithromax": "azithromycin",
    "biaxin": "clarithromycin",
    "pepcid": "famotidine",
    "protonix": "pantoprazole",
    "ecosprin": "aspirin",
    "disprin": "aspirin",
    "ecotrin": "aspirin",
    "acetylsalicylic acid": "aspirin",
    "clavulanic acid": "clavulanate",
    "aleve": "naproxen"
}

# Verified multi-ingredient combination drug products
# Maps combination brand/common name to constituent canonical active ingredients
COMBINATION_DRUGS = {
    "combiflam": ["ibuprofen", "paracetamol"],
    "augmentin": ["amoxicillin", "clavulanate"],
    "bactrim": ["sulfamethoxazole", "trimethoprim"],
    "septra": ["sulfamethoxazole", "trimethoprim"],
    "allegra-d": ["fexofenadine", "pseudoephedrine"],
    "allegrad": ["fexofenadine", "pseudoephedrine"],
    "vicodin": ["hydrocodone", "paracetamol"],
    "percocet": ["oxycodone", "paracetamol"],
    "sinemet": ["carbidopa", "levodopa"],
    "janumet": ["sitagliptin", "metformin"],
    "galvus met": ["vildagliptin", "metformin"],
    "galvusmet": ["vildagliptin", "metformin"],
    "vildaprime m": ["vildagliptin", "metformin"],
    "vildaprimem": ["vildagliptin", "metformin"]
}

# Known verified single-agent canonical ingredients
KNOWN_CANONICAL_INGREDIENTS = {
    "paracetamol", "acetaminophen", "ibuprofen", "aspirin", "warfarin",
    "lisinopril", "amlodipine", "atorvastatin", "metformin", "clopidogrel",
    "apixaban", "rivaroxaban", "amoxicillin", "clavulanate", "ciprofloxacin",
    "levofloxacin", "omeprazole", "esomeprazole", "pantoprazole", "famotidine",
    "carbamazepine", "digoxin", "furosemide", "atenolol", "losartan",
    "methotrexate", "clarithromycin", "azithromycin", "alcohol",
    "sulfamethoxazole", "trimethoprim", "fexofenadine", "pseudoephedrine",
    "hydrocodone", "oxycodone", "carbidopa", "levodopa", "sitagliptin", "vildagliptin", "insulin"
}


def clean_drug_input(name: str) -> str:
    """Strips dosage, forms, and punctuation from drug name."""
    if not name:
        return ""
    raw = name.strip().lower()
    cleaned = re.sub(r"\b\d+(\.\d+)?\s*(mg|mcg|g|ml|iu|tablets?|capsules?|oral)\b", "", raw, flags=re.IGNORECASE)
    cleaned = re.sub(r"[^a-z0-9\s-]", "", cleaned).strip()
    return cleaned


# Standard (INN) drug-name endings: a word like this is a medicine even when we have no label for it.
DRUG_LIKE = re.compile(
    r"[a-z]{2}(azole|mycin|cillin|statin|pril|sartan|olol|dipine|floxacin|prazole|gliflozin|gliptin|glutide|"
    r"tinib|ciclib|aban|oxetine|azepam|cycline|profen|parin|triptan|setron|[zr]idone|vudine|navir|tegravir)$")


@lru_cache(maxsize=1)
def _name_pattern() -> re.Pattern:
    names = {*label_names(), *FALLBACK_SYNONYMS, *COMBINATION_DRUGS, *KNOWN_CANONICAL_INGREDIENTS}
    return re.compile(r"(?<![\w-])(" + "|".join(sorted(map(re.escape, names), key=len, reverse=True)) + r")(?![\w-])")


@lru_cache(maxsize=1)
def _generic_words() -> List[str]:
    names = {*label_names().values(), *FALLBACK_SYNONYMS.values(), *KNOWN_CANONICAL_INGREDIENTS}
    return sorted({w for n in names for w in re.findall(r"[a-z]{6,}", n)}
                  - {"sodium", "potassium", "calcium", "acetate", "carbonate", "chloride", "sulfate", "bromide", "alcohol"})


def closest_drug_name(word: str) -> Optional[str]:
    """Probable intended generic name for a misspelt word. A guess: show it, never act on it silently."""
    close = difflib.get_close_matches(word.lower(), _generic_words(), n=1, cutoff=0.88)
    return close[0] if close and close[0] != word.lower() else None


@lru_cache(maxsize=1)
def _generic_first_words() -> frozenset:
    return frozenset(n.split()[0] for n in {*label_names().values(), *KNOWN_CANONICAL_INGREDIENTS} if n)


@lru_cache(maxsize=1)
def _own_brands() -> re.Pattern:
    names = sorted((n for n in {*FALLBACK_SYNONYMS, *COMBINATION_DRUGS} if not n.endswith(" acid")), key=len, reverse=True)
    return re.compile(r"(?<![\w-])(" + "|".join(map(re.escape, names)) + r")(?![\w-])", re.IGNORECASE)


def brands_named(text: str) -> Dict[str, dict]:
    """{brand as written in a question: its identity}, from the Indian list and from our own short lists (Dolo, Combiflam)"""
    names = indian_brands.mentioned(text)
    rest = text
    for n in names:
        rest = _replace_name(n, " ", rest)
    names += dict.fromkeys(m.group() for m in _own_brands().finditer(rest))
    found = {b: get_drug_identity(b) for b in names if indian_brands.words(b)[0] not in _generic_first_words()}
    return {b: d for b, d in found.items() if d["provenance"].startswith(("INDIAN_BRAND_LIST", "FALLBACK_SYNONYM", "VERIFIED_COMBINATION"))
            and d["active_ingredients"] != [b.lower()] or d["status"] == "UNRECOGNIZED"}


def _replace_name(name: str, new: str, text: str) -> str:
    return re.sub(r"(?<!\w)" + re.escape(name) + r"(?!\w)", new, text)


def spell_out_brands(text: str) -> str:
    """ "Side effects of Ecosprin Gold?" -> "Side effects of aspirin/atorvastatin/clopidogrel?", to search labels with."""
    for brand, d in brands_named(text).items():
        if d["status"] != "UNRECOGNIZED":
            text = _replace_name(brand, "/".join(d["active_ingredients"]), text)
    return text


def find_medicines(text: str) -> Tuple[List[str], Dict[str, str], List[str]]:
    """
    Medicines named in free text: (recognised names, {misspelt word: probable name}, medicine-like words we have no data for).
    """
    brands = list(brands_named(text))
    for b in brands:
        text = _replace_name(b, " ", text)
    q = re.sub(r"sulph", "sulf", text.lower())  # British spelling, used in India; labels use US spelling
    found = list(dict.fromkeys([*map(str.lower, brands), *(m.group(1) for m in _name_pattern().finditer(q))]))
    guesses, unknown = {}, []
    for word in re.findall(r"[a-z]{6,}", _name_pattern().sub(" ", q)):
        guess = closest_drug_name(word)
        if guess:
            guesses[word] = guess
        elif DRUG_LIKE.search(word) and word not in unknown:
            unknown.append(word)
    return found, guesses, unknown


def unknown_medicine_words(question: str) -> List[str]:
    """Words used where a medicine name goes ("take zerodol with ...") that no source we hold contains."""
    used = re.findall(r"\b(?:take|taking|give|giving|use|using|combine|mix|with|and|plus|on|is|of)\s+([a-z]{5,})", question.lower())
    return [w for w in dict.fromkeys(used) if label_words() and w not in label_words()]


def _ingredients_from_label_names(raw: str) -> List[str]:
    """Ingredients of a medicine string, using the names on FDA labels."""
    for text in (raw.lower(), re.sub(r"[-/+,]", " ", raw.lower())):
        out = []
        for m in _name_pattern().finditer(text):
            name = m.group(1)
            generic = label_names().get(name, FALLBACK_SYNONYMS.get(name, name))
            parts = generic.split("/")
            for part in [name] if name in parts else parts:
                part = FALLBACK_SYNONYMS.get(part, part)
                if part not in out:
                    out.append(part)
        if out:
            return out
    return []


# Salt and water words in the names of the Indian list ("clopidogrel bisulfate", "ceftazidime anhydrous")
SALT = re.compile(r"(hydrochloride|dihydrochloride|sodium|potassium|calcium|magnesium|maleate|fumarate|bisulfate|sulfate|besilate|mesilate|tartrate|"
                  r"succinate|phosphate|acetate|citrate|hydrobromide|anhydrous|hemihydrate|monohydrate|dihydrate|trihydrate|pentahydrate)")


def _ingredient(substance: str) -> str:
    """The name our sources use for a substance of the Indian list, or the substance without its salt.
    Whole names only: "polyvinyl alcohol" is not alcohol, and "calcium carbonate" keeps its first word."""
    first, *others = substance.split()
    bare = [first, *(w for w in others if not SALT.fullmatch(w))]
    shortest = len(bare) if SALT.fullmatch(first) else 1
    for name in [*(" ".join(bare[:n]) for n in range(len(bare), shortest - 1, -1)), substance]:  # "cefpodoxime proxetil" -> cefpodoxime
        if name in label_names() or name in FALLBACK_SYNONYMS or name in KNOWN_CANONICAL_INGREDIENTS:
            generic = label_names().get(name, name)
            if "/" not in generic:
                return FALLBACK_SYNONYMS.get(generic, generic)
    return " ".join(bare)


def _indian_brand(raw: str, partly: bool) -> Optional[dict]:
    """
    Identity of an Indian brand. Only ingredients that are certain are returned: those in every mix sold under the name.
    partly=False wants the whole name read; partly=True accepts words left over, which may mean another ingredient.
    """
    found = indian_brands.find(raw)
    if not found or bool(found[1]) != partly:
        return None
    brand, rest = found
    if brand in KNOWN_CANONICAL_INGREDIENTS or brand in label_names().values():
        return None  # a generic name is not a brand
    mixes = {tuple(sorted({_ingredient(s) for s in mix})) for mix in indian_brands.load()[brand]}
    if brand in label_names():
        mixes.add(tuple(sorted(_ingredients_from_label_names(brand))))  # the same name on a US label
    certain = sorted(set.intersection(*map(set, mixes)))
    no_label = [i for i in certain if i not in KNOWN_CANONICAL_INGREDIENTS and i not in label_names()]
    notes = []
    if len(mixes) > 1:
        notes.append("is sold with different ingredients: " + "; or ".join(" + ".join(m) for m in sorted(mixes)[:4]) + ". Write the generic names")
    if rest:
        notes.append(f"was read as {brand}, but not the word '{' '.join(rest)}', which may mean another ingredient")
    place = indian_brands.local_only().get(brand)
    if place and not any(indian_brands.LOCAL_FORM.fullmatch(w) for w in indian_brands.words(raw)):
        notes.append(f"is listed only as a product for the {place}. A tablet or syrup of this name may hold other medicines: write the generic names")
    if no_label and len(mixes) == 1:
        notes.append(f"contains {', '.join(no_label)}, for which we hold no label")
    return {
        "raw_name": raw,
        "canonical_name": " / ".join(certain) or raw.lower(),
        "active_ingredients": certain or [raw.lower()],
        "is_combination": len(certain) > 1,
        "status": "UNRECOGNIZED" if not certain else "PARTIAL" if notes else
                  "IDENTIFIED" if set(certain) <= KNOWN_CANONICAL_INGREDIENTS else "LABEL_ONLY",
        "provenance": "INDIAN_BRAND_LIST" if len(mixes) == 1 and not rest else "INDIAN_BRAND_LIST_PARTLY",
        "note": "; ".join(notes),
    }


def _with_unread_words(identity: dict, known_part: str, cleaned: str) -> dict:
    """ "Crocin Cold" is not just Crocin: say which word was not read."""
    rest = indian_brands.unread(indian_brands.words(re.sub(r"\b" + re.escape(known_part) + r"\b", " ", cleaned)))
    rest = [w for w in rest if w not in indian_brands.FORM_FIRST and not SALT.fullmatch(w)]
    if rest:
        identity.update(status="PARTIAL", note=f"was read as {known_part}, but not the word '{' '.join(rest)}', which may mean another ingredient")
    return identity


def get_drug_identity(name: str) -> dict:
    """
    Returns structured identity model for a given drug name:
    - raw_name: original input string
    - canonical_name: primary canonical or brand name
    - active_ingredients: list of canonical active chemical moieties
    - is_combination: bool
    - status: 'IDENTIFIED' | 'LABEL_ONLY' (real drug, no rules for it) | 'PARTIAL' (something in it is unknown: see note) | 'UNRECOGNIZED'
    - provenance: source of identification
    """
    if not name:
        return {
            "raw_name": "",
            "canonical_name": "",
            "active_ingredients": [],
            "is_combination": False,
            "status": "UNRECOGNIZED",
            "provenance": "EMPTY_INPUT"
        }

    raw = name.strip()
    cleaned = clean_drug_input(raw)

    # 1. Check verified combination products first
    if cleaned in COMBINATION_DRUGS:
        ingredients = COMBINATION_DRUGS[cleaned]
        return {
            "raw_name": raw,
            "canonical_name": cleaned,
            "active_ingredients": list(ingredients),
            "is_combination": True,
            "status": "IDENTIFIED",
            "provenance": "VERIFIED_COMBINATION_MAPPING"
        }

    if cleaned not in FALLBACK_SYNONYMS and cleaned not in KNOWN_CANONICAL_INGREDIENTS:
        brand = _indian_brand(raw, partly=False)
        if brand:
            return brand

    for comb_name, ingredients in COMBINATION_DRUGS.items():
        if re.search(r"\b" + re.escape(comb_name) + r"\b", cleaned):
            return _with_unread_words({
                "raw_name": raw,
                "canonical_name": comb_name,
                "active_ingredients": list(ingredients),
                "is_combination": True,
                "status": "IDENTIFIED",
                "provenance": "VERIFIED_COMBINATION_MAPPING"
            }, comb_name, cleaned)

    # 2. Check RxNorm normalizer if available
    if _rxnorm_normalizer:
        match = _rxnorm_normalizer.normalize(cleaned)
        if match:
            canon = match.canonical_name.lower()
            return {
                "raw_name": raw,
                "canonical_name": canon,
                "active_ingredients": [canon],
                "is_combination": False,
                "status": "IDENTIFIED",
                "provenance": "RXNORM_ADAPTER"
            }

    # 3. Check fallback synonym mapping (exact)
    if cleaned in FALLBACK_SYNONYMS:
        canon = FALLBACK_SYNONYMS[cleaned]
        return {
            "raw_name": raw,
            "canonical_name": canon,
            "active_ingredients": [canon],
            "is_combination": False,
            "status": "IDENTIFIED",
            "provenance": "FALLBACK_SYNONYM"
        }

    # 4. Check fallback synonym mapping (word-boundary regex)
    for k, v in FALLBACK_SYNONYMS.items():
        if re.search(r"\b" + re.escape(k) + r"\b", cleaned):
            return _with_unread_words({
                "raw_name": raw,
                "canonical_name": v,
                "active_ingredients": [v],
                "is_combination": False,
                "status": "IDENTIFIED",
                "provenance": "FALLBACK_SYNONYM"
            }, k, cleaned)

    # 5. Check if cleaned name itself is an established canonical ingredient
    if cleaned in KNOWN_CANONICAL_INGREDIENTS:
        return {
            "raw_name": raw,
            "canonical_name": cleaned,
            "active_ingredients": [cleaned],
            "is_combination": False,
            "status": "IDENTIFIED",
            "provenance": "CANONICAL_NAME"
        }

    # 6. Names on FDA labels (e.g. Viagra -> sildenafil, "warfarin sodium" -> warfarin)
    ingredients = _ingredients_from_label_names(raw)
    if ingredients:
        return {
            "raw_name": raw,
            "canonical_name": " / ".join(ingredients),
            "active_ingredients": ingredients,
            "is_combination": len(ingredients) > 1,
            "status": "IDENTIFIED" if set(ingredients) <= KNOWN_CANONICAL_INGREDIENTS else "LABEL_ONLY",
            "provenance": "FDA_LABEL_NAME"
        }

    brand = _indian_brand(raw, partly=True)
    if brand:
        return brand

    # 7. Unrecognized / unindexed
    return {
        "raw_name": raw,
        "canonical_name": cleaned if cleaned else raw.lower(),
        "active_ingredients": [cleaned if cleaned else raw.lower()],
        "is_combination": False,
        "status": "UNRECOGNIZED",
        "provenance": "UNINDEXED_STRING"
    }


def decompose_medication(name: str) -> list:
    """
    Returns list of active ingredient names for a medication.
    If the drug is a combination product (e.g. Combiflam), returns all active ingredients (['ibuprofen', 'paracetamol']).
    If single ingredient (e.g. Advil), returns ['ibuprofen'].
    """
    identity = get_drug_identity(name)
    return identity.get("active_ingredients", [])


def normalize_drug_name(name: str) -> str:
    """
    Normalizes a single drug name:
    1. Lowers and strips whitespace
    2. Strips common dosage forms (e.g. 500mg, tablet, oral)
    3. Resolves brand/synonym via get_drug_identity
    """
    if not name:
        return ""
    identity = get_drug_identity(name)
    # Return canonical name if identified, else primary active ingredient or cleaned name
    return identity.get("canonical_name") or identity.get("active_ingredients", [""])[0]


def normalize_list(drugs: List[str]) -> List[str]:
    """Normalizes a list of drug names, filtering empty strings."""
    return [normalize_drug_name(d) for d in drugs if d and normalize_drug_name(d)]


if __name__ == "__main__":
    test_drugs = ["Tylenol 500mg", "Advil 200 mg tablet", "Norvasc 5mg", "Glucophage XR", "Brufen"]
    print("Original:", test_drugs)
    print("Normalized:", normalize_list(test_drugs))