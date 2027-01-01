"""The same medicine written with and without its strength is not a duplicate; two different ones are."""
import pytest
from drug_module.interaction_engine import screen_medications_detailed


def duplicates(*names):
    return [d["ingredient"] for d in screen_medications_detailed(list(names), {})["duplicate_ingredients"]]


@pytest.mark.parametrize("names", [
    ("Amlodipine", "Amlodipine 5mg"),
    ("amlodipine 5 mg", "Tab. Amlodipine 5mg"),
    ("Telma 40", "Telma 40 mg"),
    ("Telma", "Telma 40"),
])
def test_same_medicine_written_differently(names):
    assert duplicates(*names) == []


@pytest.mark.parametrize("names", [
    ("Amlodipine 5mg", "Amlodipine 10mg"),           # two strengths: is the patient on both?
    ("Amlodipine", "Amlodipine 5mg", "Amlodipine 10mg"),
    ("Amlodipine", "Norvasc"),                       # two names, one ingredient
    ("Telma 40", "Telmisartan 40 mg"),
    ("Dolo 650", "Combiflam"),
    ("Metoprolol", "Metoprolol XL"),                 # two forms
])
def test_real_duplicates_still_warn(names):
    assert duplicates(*names)
