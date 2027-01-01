"""Pregnancy, kidney function and dose are compared with the medicine's own FDA label (DEC-110)."""
import pytest

from cds_module.models import PatientFacts, PrescriptionScreenRequest
from cds_module.orchestrator import CDSOrchestrator
from cds_module.test_medicine_pair_safety import NoRetrieval
from drug_module.patient_checks import label_says, load, mg_per_day


@pytest.fixture(scope="module")
def cds():
    return CDSOrchestrator(rag_pipeline=NoRetrieval())


def screen(cds, name, dosage="", frequency="", **facts):
    return cds.screen_prescription(PrescriptionScreenRequest(
        candidate_medications=[{"medicine_name": name, "dosage": dosage, "frequency": frequency}], patient=PatientFacts(**facts)))


def notes(r, check):
    return [n for n in r.patient_notes if n.check == check]


@pytest.mark.parametrize("name", ["Warfarin 5mg", "Lisinopril", "Enalapril", "Losartan", "Methotrexate"])
def test_label_warning_in_pregnancy_needs_a_reason(cds, name):
    r = screen(cds, name, pregnancy="pregnant")
    (n,) = notes(r, "pregnancy")
    assert n.needs_reason and "pregnan" in n.label_quote.lower() and n.label_url.startswith("https://dailymed")
    assert r.screen_status == "needs_review"


def test_not_pregnant_or_male_says_nothing(cds):
    for facts in ({"pregnancy": "not_pregnant", "gender": "female"}, {"gender": "Male"}):
        r = screen(cds, "Warfarin", **facts)
        assert not notes(r, "pregnancy") and not any("regnancy" in n for n in r.not_checked)


def test_unrecorded_pregnancy_is_not_silent(cds):
    r = screen(cds, "Warfarin", gender="female")
    assert not r.patient_notes
    assert any("Pregnancy" in n and "not recorded" in n and "Warfarin" in n for n in r.not_checked)


def test_a_label_that_says_nothing_is_reported(cds):
    r = screen(cds, "Zzyxomab", pregnancy="pregnant", egfr=20)
    assert any("Pregnancy" in n and "Zzyxomab" in n for n in r.not_checked)
    assert any("Kidney" in n and "Zzyxomab" in n for n in r.not_checked)


@pytest.mark.parametrize("egfr,needs_reason", [(20, True), (29.9, True), (30, False), (40, False)])
def test_kidney_limit_of_the_label(cds, egfr, needs_reason):
    (n,) = notes(screen(cds, "Metformin", egfr=egfr), "kidney")
    assert n.needs_reason is needs_reason and n.label_quote


def test_normal_or_unrecorded_kidney_function(cds):
    assert not notes(screen(cds, "Metformin", egfr=90), "kidney")
    assert any("Kidney" in n and "not recorded" in n for n in screen(cds, "Metformin").not_checked)


@pytest.mark.parametrize("dosage,frequency,over", [("1000 mg", "TDS", True), ("1 g", "1-1-1", True), ("1000 mg", "BD", False), ("500 mg", "twice daily", False)])
def test_daily_dose_against_the_label(cds, dosage, frequency, over):
    r = screen(cds, "Metformin", dosage, frequency)
    assert [n.needs_reason for n in notes(r, "dose")] == ([True] if over else [])
    assert not any(n.startswith("Dose") for n in r.not_checked)


def rows(cds, *medicines):
    return cds.screen_prescription(PrescriptionScreenRequest(
        candidate_medications=[{"medicine_name": n, "dosage": d, "frequency": f} for n, d, f in medicines]))


def test_dose_above_the_quoted_limit_but_not_the_highest_named_is_quoted(cds):
    """Alprazolam: 4 mg for anxiety, up to 10 mg for panic disorder."""
    (n,) = notes(screen(cds, "Alprazolam", "2 mg", "TDS"), "dose")
    assert not n.needs_reason and "4 mg" in n.label_quote and "10 mg" in n.finding
    assert [n.needs_reason for n in notes(screen(cds, "Alprazolam", "4 mg", "TDS"), "dose")] == [True]
    assert not notes(screen(cds, "Alprazolam", "1 mg", "TDS"), "dose")


@pytest.mark.parametrize("name,most", [("erythromycin", 4000), ("ceftriaxone", 4000), ("streptomycin", 2000), ("pyrazinamide", 3000), ("caspofungin", 70)])
def test_vials_courses_and_weekly_doses_are_not_daily_doses(name, most):
    assert load()[name]["max_dose"]["highest_mg_per_day"] == most


@pytest.mark.parametrize("medicines", [
    [("Metformin", "1000 mg", "TDS"), ("Metformin", "500 mg", "OD")], [("Metformin", "500 mg", "OD"), ("Metformin", "1000 mg", "TDS")],
    [("Metformin", "1000 mg", "BD"), ("Metformin", "1000 mg", "BD")], [("Metformin 500mg", "1000 mg", "BD"), ("Metformin 1000mg", "1000 mg", "BD")]])
def test_the_same_medicine_on_two_rows_is_added_up(cds, medicines):
    (n,) = notes(rows(cds, *medicines), "dose")
    assert n.needs_reason and ("3500 mg" in n.finding or "4000 mg" in n.finding)


def test_one_unreadable_row_does_not_hide_the_other(cds):
    r = rows(cds, ("Metformin", "1000 mg", "TDS"), ("Metformin", "500 mg", "SOS"))
    assert len(notes(r, "dose")) == 1 and any(n.startswith("Dose") and "Metformin" in n for n in r.not_checked)


def test_dose_that_cannot_be_compared_is_named(cds):
    assert any(n.startswith("Dose") and "Metformin" in n for n in screen(cds, "Metformin", "1 tablet", "as needed").not_checked)


@pytest.mark.parametrize("name,dosage,frequency,expected", [
    ("X", "500 mg", "OD", 500), ("X", "0.5 g", "BD", 1000), ("X", "50 mcg", "once daily", 0.05), ("X", "500mg", "every 8 hours", 1500),
    ("X", "650 mg", "QID", 2600), ("X", "10 mg", "1-0-1", 20), ("X", "10 mg", "HS", 10), ("Glycomet 500 mg", "2 tablets", "BD", 2000),
    ("X", "5 ml", "BD", None), ("X", "500 mg", "SOS", None), ("X", "500 mg", "", None), ("X", "10 mg/kg", "OD", None), ("X", "1 tablet", "BD", None),
    ("Augmentin 875/125 mg", "1 tablet", "BD", None), ("X", "500 mg", "once weekly", None), ("X", "500 mg", "alternate days", None),
    ("X", "800 mg", "5 times daily", 4000), ("X", "500 mg", "Twice a day after food", 1000), ("X", "500 mg", "BD for 5 days", 1000),
    ("X", "500 mg", "once daily at bedtime", 500), ("X", "500 mg", "t.d.s.", 1500), ("X", "500 mg", "q8h", 1500),
    ("X", "500 mg", "morning, evening", None), ("X", "500 mg", "morning & night", None), ("X", "500 mg", "once every 3 days", None),
    ("X", "500 mg", "once in 2 days", None), ("X", "500 mg", "once fortnightly", None), ("X", "500 mg", "2 at night", None)])
def test_reading_a_dose(name, dosage, frequency, expected):
    got = mg_per_day(name, dosage, frequency)
    assert got == expected if expected is None else got == pytest.approx(expected)


@pytest.mark.parametrize("ingredient", ["tetracycline", "fluconazole", "methimazole", "mycophenolate mofetil", "doxorubicin", "atorvastatin", "glyburide"])
def test_plain_pregnancy_advice_outside_the_contraindications_needs_a_reason(ingredient):
    assert label_says(ingredient)["pregnancy"]["against"] is True


@pytest.mark.parametrize("ingredient", ["clopidogrel", "epinephrine", "oxycodone", "lamotrigine", "pantoprazole", "metformin", "acetaminophen"])
def test_advice_not_to_stop_or_leaflet_wording_does_not(ingredient):
    assert not label_says(ingredient).get("pregnancy", {}).get("against")
