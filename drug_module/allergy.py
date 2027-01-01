"""
The one allergy check. Reads allergies the way they are typed ("Penicillin allergy", "sulfa drugs (rash)").

contraindications: the allergy clearly covers a proposed medicine. Never overridable.
reviews: the allergy is misspelt, negated or not understood, or the medicine is not one we know.
A person must decide; it is never treated as "no allergy".
"""
import difflib
import re
from typing import Dict, List, Optional, Set, Tuple

from drug_module.label_evidence import drugs_in_class
from drug_module.normalizer import closest_drug_name, find_medicines, get_drug_identity

# class -> (how people write it, FDA class, members we must catch even without the label file, do members cross-react?)
CLASSES: Dict[str, Tuple[str, str, List[str], bool]] = {
    "penicillin": (r"penicillins?", "Penicillin-class Antibacterial",
                   ["penicillin", "amoxicillin", "ampicillin", "piperacillin", "cloxacillin", "dicloxacillin", "methicillin", "benzylpenicillin"], True),
    "sulfa": (r"sul(?:f|ph)a|sul(?:f|ph)onamides?", "Sulfonamide Antibacterial",
              ["sulfamethoxazole", "sulfasalazine", "sulfadiazine"], True),
    "cephalosporin": (r"cephalosporins?", "Cephalosporin Antibacterial", ["cephalexin", "cefixime", "ceftriaxone"], True),
    "nsaid": (r"nsaids?|non-?steroidal anti-?inflammator(?:y|ies)", "Nonsteroidal Anti-inflammatory Drug",
              ["aspirin", "ibuprofen", "naproxen", "diclofenac", "meloxicam", "indomethacin", "celecoxib", "ketorolac"], True),
    "statin": (r"statins?", "HMG-CoA Reductase Inhibitor",
               ["atorvastatin", "simvastatin", "rosuvastatin", "pravastatin", "lovastatin", "fluvastatin"], False),
    "macrolide": (r"macrolides?", "Macrolide Antimicrobial", ["erythromycin", "clarithromycin", "azithromycin"], False),
}
NO_ALLERGY = re.compile(r"(no|none|nil|nill|na|n/a|nka|nkda|-+|none known|not known|"
                        r"no (known |documented |reported )?((drug|food|medicine|medication|or|and|/) ?)*allerg(y|ies)( known| reported)?)\.?")
NEGATED = re.compile(r"\b(no|not|never)\b.{0,20}allerg|\b(denies|ruled out|negative)\b")
FILLER = {"allergy", "allergies", "allergic", "to", "severe", "mild", "moderate", "food", "the", "a", "of", "reaction", "reactions"}
NOT_MEDICINES = {"peanut", "peanuts", "nut", "nuts", "cashew", "cashews", "almond", "almonds", "dust", "mite", "mites", "pollen", "latex",
                 "egg", "eggs", "milk", "lactose", "shellfish", "fish", "prawn", "prawns", "shrimp", "seafood", "soy", "soya", "wheat",
                 "gluten", "mold", "mould", "animal", "animals", "cat", "cats", "dog", "dogs", "bee", "bees", "insect", "insects",
                 "grass", "nickel", "perfume", "smoke", "dander", "fur", "sting", "stings", "bite", "bites"}


def _members(name: str) -> Set[str]:
    _, fda_class, always, _ = CLASSES[name]
    return {*always, *drugs_in_class(fda_class)}


def _covered_by(allergy: str) -> Dict[str, str]:
    """{ingredient: why} for everything this allergy text clearly rules out."""
    covered: Dict[str, str] = {}
    for name, (written, *_rest) in CLASSES.items():
        if re.search(rf"\b(?:{written})\b", allergy):
            covered.update({m: f"cross-reactive with '{name}' class" for m in _members(name)})
    named = {i for n in find_medicines(allergy)[0] for i in get_drug_identity(n)["active_ingredients"]}
    brand = get_drug_identity(" ".join(w for w in allergy.split() if w not in FILLER))
    if brand["provenance"] == "INDIAN_BRAND_LIST":  # every ingredient is known
        named.update(brand["active_ingredients"])
    for ingredient in named:
        for name in CLASSES:
            if CLASSES[name][3] and ingredient in _members(name):
                for m in _members(name):
                    covered.setdefault(m, f"cross-reactive with '{name}' class")
        covered[ingredient] = "same ingredient"
    return covered


def _probable_meaning(allergy: str) -> str:
    """The medicine or class a misspelt allergy probably means, or ''."""
    for word in re.findall(r"[a-z]{5,}", allergy):
        close = difflib.get_close_matches(word, list(CLASSES), n=1, cutoff=0.85)
        guess = close[0] if close else closest_drug_name(word)
        if guess:
            return guess
    return ""


def allergy_status(allergies: Optional[List[str]]) -> str:
    """'not_recorded' (never asked), 'none_known' (asked: no allergies) or 'recorded'."""
    texts = [str(a or "").strip().lower() for a in allergies or []]
    texts = [t for t in texts if t]
    if not texts:
        return "not_recorded"
    return "none_known" if all(NO_ALLERGY.fullmatch(t) for t in texts) else "recorded"


def check_allergies(medicines: List[str], allergies: Optional[List[str]]) -> Dict[str, List[str]]:
    contraindications: List[str] = []
    reviews: List[str] = []
    entries: List[str] = []
    for text in allergies or []:
        text = str(text or "").strip().lower()
        if text and not NO_ALLERGY.fullmatch(text):
            entries += [e.strip() for e in re.split(r"[,;/\n&|+]|\band\b", text)]
    for allergy in dict.fromkeys(entries):
        if not allergy or NO_ALLERGY.fullmatch(allergy):
            continue
        if NEGATED.search(allergy):
            reviews.append(f"ALLERGY NEEDS REVIEW: the record says '{allergy}'. Confirm with the patient and correct the record.")
            continue
        covered = _covered_by(allergy)
        if covered:
            for medicine in medicines:
                hit = next((i for i in get_drug_identity(medicine)["active_ingredients"] if i in covered), None) \
                    or next((c for c in sorted(covered) if c in medicine.lower()), None)
                if hit:
                    contraindications.append(
                        f"ALLERGY CONTRAINDICATION: Patient has documented allergy to '{allergy}', matching proposed drug "
                        f"'{medicine}' (active ingredient '{hit}', {covered[hit]}).")
                    continue
                identity = get_drug_identity(medicine)
                if identity.get("note"):
                    reviews.append(f"ALLERGY NEEDS REVIEW: '{medicine}' {identity['note']}. It could not be fully checked against the "
                                   f"documented allergy to '{allergy}'. Confirm it is safe for this patient.")
                elif identity["status"] == "UNRECOGNIZED":
                    guess = next((g for g in map(closest_drug_name, re.findall(r"[a-z]{6,}", medicine.lower())) if g in covered), None)
                    reviews.append(f"ALLERGY NEEDS REVIEW: '{medicine}' is not a medicine name we know"
                                   + (f". If it means '{guess}', it conflicts with the documented allergy to '{allergy}'. Correct the name."
                                      if guess else f", so it could not be checked against the documented allergy to '{allergy}'. "
                                                    "Enter its generic name, or confirm it is safe for this patient."))
            continue
        words = set(re.findall(r"\w+", allergy))
        core = " ".join(w for w in allergy.split() if w not in FILLER)
        same_text = [m for m in medicines if len(core) >= 4 and (core in m.lower() or m.lower().strip() in allergy)]
        if same_text:
            contraindications += [f"ALLERGY CONTRAINDICATION: Patient has documented allergy to '{allergy}', matching proposed drug '{m}'."
                                  for m in same_text]
        elif words & NOT_MEDICINES and words <= NOT_MEDICINES | FILLER:
            continue
        else:
            guess = _probable_meaning(allergy)
            reviews.append(f"ALLERGY NEEDS REVIEW: '{allergy}' could not be checked against this prescription."
                           + (f" Did you mean '{guess}'?" if guess else "")
                           + " Confirm with the patient and correct the record.")
    return {"contraindications": list(dict.fromkeys(contraindications)), "reviews": list(dict.fromkeys(reviews))}
