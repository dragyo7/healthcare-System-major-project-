"""Indian brand names (DEC-111). Uses a small list, because the full one is not in Git."""
import pytest

from drug_module import indian_brands
from drug_module.allergy import check_allergies
from drug_module.normalizer import _ingredient, find_medicines, get_drug_identity, spell_out_brands

FULL_LIST = indian_brands.load
LIST = {
    "glycomet": [["metformin hydrochloride"]], "glycomet gp": [["glimepiride", "metformin hydrochloride"]],
    "ecosprin gold": [["aspirin", "atorvastatin calcium", "clopidogrel bisulfate"]],
    "telma": [["telmisartan"]], "telma h": [["hydrochlorothiazide", "telmisartan"]],
    "omez": [["omeprazole"], ["omeprazole magnesium"]],
    "zerodol p": [["aceclofenac", "paracetamol"]],
    "meftal spas": [["dicycloverine hydrochloride", "mefenamic acid"], ["dicycloverine hydrochloride"]],
    "sefdin": [["cefdinir"], ["cefepime hydrochloride"]],
    "septran": [["sulfamethoxazole", "trimethoprim"]],
    "metformin": [["metformin hydrochloride", "glimepiride"]],
    "sinarest": [["oxymetazoline hydrochloride"]], "volini": [["diclofenac sodium"]],
    "can": [["ketoconazole"]], "glp": [["glimepiride"]], "nac": [["acetylcysteine"]], "glucosamine": [["glucosamine"]], "pan": [["pantoprazole sodium"]], "pan d": [["domperidone", "pantoprazole sodium"]], "day": [["omeprazole"]],
}
LOCAL = {"sinarest": "nose", "volini": "skin"}


@pytest.fixture(autouse=True)
def small_list(monkeypatch):
    monkeypatch.setattr(indian_brands, "load", lambda: LIST)
    monkeypatch.setattr(indian_brands, "local_only", lambda: LOCAL)
    monkeypatch.setattr(indian_brands, "ordinary_words", lambda: frozenset({"pan", "day", "can"}))


@pytest.mark.parametrize("written, ingredients", [
    ("Glycomet 500", {"metformin"}), ("Tab. Glycomet-500 mg SR", {"metformin"}), ("GLYCOMET500", {"metformin"}),
    ("Glycomet-GP 1", {"glimepiride", "metformin"}), ("Telma 40 H", {"telmisartan", "hydrochlorothiazide"}),
    ("Telma 40", {"telmisartan"}), ("Omez 20 cap", {"omeprazole"}),
    ("Ecosprin Gold 10", {"aspirin", "atorvastatin", "clopidogrel"}),  # was read as aspirin alone
])
def test_brand_is_read_as_all_its_ingredients(written, ingredients):
    found = get_drug_identity(written)
    assert set(found["active_ingredients"]) == ingredients
    assert found["status"] in ("IDENTIFIED", "LABEL_ONLY")


@pytest.mark.parametrize("written, sure, said", [
    ("Crocin Cold", ["paracetamol"], "cold"), ("Glycomet Trio", ["metformin"], "trio"),      # an unread word may be another ingredient
    ("Meftal Spas", ["dicyclomine"], "mefenamic acid"),                                      # sold with two different mixes
    ("Zerodol-P", ["aceclofenac", "paracetamol"], "aceclofenac"),                            # no label for one ingredient
])
def test_a_partly_read_name_says_so(written, sure, said):
    found = get_drug_identity(written)
    assert (found["status"], found["active_ingredients"]) == ("PARTIAL", sure)
    assert said in found["note"]


def test_a_name_sold_as_two_unrelated_medicines_is_not_guessed():
    found = get_drug_identity("Sefdin 300")
    assert found["status"] == "UNRECOGNIZED" and "cefdinir" in found["note"] and "cefepime" in found["note"]


@pytest.mark.parametrize("substance, name", [
    ("polyvinyl alcohol", "polyvinyl alcohol"), ("calcium carbonate", "calcium carbonate"), ("metoprolol succinate", "metoprolol"),
    ("cefpodoxime proxetil", "cefpodoxime"), ("clavulanate potassium", "clavulanate"), ("glibenclamide", "glyburide")])
def test_substances_are_matched_by_whole_name(substance, name):
    assert _ingredient(substance) == name


def test_a_generic_name_is_never_read_as_a_brand():
    assert get_drug_identity("Metformin 500")["active_ingredients"] == ["metformin"]


@pytest.mark.parametrize("written", ["Warfarin sodium 5", "Augmentin 625 Duo", "Dolo 650", "Lipitor 10 mg"])
def test_names_known_before_stay_fully_known(written):
    assert get_drug_identity(written)["status"] in ("IDENTIFIED", "LABEL_ONLY")


def test_allergies_work_with_brands_in_either_place():
    assert check_allergies(["Septran DS"], ["sulfa"])["contraindications"]
    assert check_allergies(["Sulfamethoxazole"], ["Allergic to Septran"])["contraindications"]


@pytest.mark.parametrize("medicine", ["Zerodol-P", "Crocin Cold", "Meftal Spas"])
def test_a_partly_read_medicine_still_asks_for_an_allergy_review(medicine):
    found = check_allergies([medicine], ["penicillin"])
    assert not found["contraindications"] and medicine in found["reviews"][0]


def test_without_the_list_brands_are_unrecognised_not_wrong(monkeypatch):
    monkeypatch.setattr(indian_brands, "load", dict)
    assert get_drug_identity("Glycomet 500")["status"] == "UNRECOGNIZED"
    assert get_drug_identity("Ecosprin Gold")["status"] == "PARTIAL"


@pytest.mark.parametrize("allergy, brand", [("penicillin", "Mox 500"), ("penicillin", "Moxikind-CV 625"), ("cephalosporin", "Taxim-O 200"),
                                            ("nsaids", "Voveran 50"), ("sulfa", "Septran DS")])
def test_the_full_list_turns_a_brand_into_a_firm_allergy_stop(monkeypatch, allergy, brand):
    if not FULL_LIST():
        pytest.skip("data/indian_brands.json.gz is not built here")
    monkeypatch.setattr(indian_brands, "load", FULL_LIST)
    assert check_allergies([brand], [allergy])["contraindications"]


# --- a brand listed only as a nose, skin or eye product ---

def test_a_brand_listed_only_as_a_nose_product_says_so():
    found = get_drug_identity("Sinarest")  # the tablet holds other medicines
    assert found["status"] == "PARTIAL" and "nose" in found["note"]


@pytest.mark.parametrize("written", ["Sinarest nasal spray", "Volini gel", "Volini Gel 30 g"])
def test_no_warning_when_the_written_form_matches(written):
    note = get_drug_identity(written)["note"]
    assert "listed only" not in note and "but not the word" not in note


# --- brands inside a chat question ---

@pytest.mark.parametrize("question, brand", [
    ("What are the side effects of Ecosprin Gold?", "ecosprin gold"), ("can i take telma 40 h with milk", "telma 40 h"),
    ("Is Glycomet-GP safe?", "glycomet-gp"), ("Dose of Glycomet 500 mg", "glycomet"),
    ("Can I take Glycomet? GP said so", "glycomet"),                       # two sentences, not Glycomet GP
    ("Is Pan D safe with milk?", "pan d"), ("Can I take Pan 40 daily?", "pan"),
])
def test_a_brand_in_a_question_is_found_whole(question, brand):
    assert find_medicines(question)[0] == [brand]


@pytest.mark.parametrize("question", ["Can I pan fry food?", "Can I take it on day 10?", "Is it safe per day?", "Day 1 of fever",
                                      "Which water tablet can cause gout?", "Are GLP-1 medicines safe?", "Is nac useful?", "Is glucosamine useful?"])
def test_an_ordinary_word_is_not_a_brand(question):
    assert find_medicines(question)[0] == []


def test_a_question_is_searched_by_ingredients():
    assert spell_out_brands("Side effects of Ecosprin Gold?") == "Side effects of aspirin/atorvastatin/clopidogrel?"
    assert spell_out_brands("Side effects of Sefdin?") == "Side effects of Sefdin?"  # two unrelated medicines: not guessed
    assert spell_out_brands("Side effects of metformin SR?") == "Side effects of metformin SR?"
