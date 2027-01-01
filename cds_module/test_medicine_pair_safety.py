"""
Medicine-pair and allergy safety (DEC-073).
No rule must never look like "safe", and a question about two medicines must never be answered about one.
"""
import pytest

from cds_module.models import CDSEvaluateRequest, PatientContext, PrescriptionScreenRequest
from cds_module.orchestrator import CDSOrchestrator
from rag_module.safety.guardrails import SafetyGuardrails


class NoRetrieval:
    """Pair questions must be settled before any retrieval or generated text."""
    guardrails = SafetyGuardrails()  # the real emergency and injection checks run first

    def query(self, *args, **kwargs):
        raise LookupError("reached retrieval")


@pytest.fixture(scope="module")
def cds():
    return CDSOrchestrator(rag_pipeline=NoRetrieval())


def screen(cds, new, active=(), allergies=()):
    return cds.screen_prescription(PrescriptionScreenRequest(
        candidate_medications=list(new), active_medications=list(active), allergies=list(allergies)))


def ask(cds, question, **extra):
    return cds.evaluate(CDSEvaluateRequest(clinical_query=question, **extra))


# --- every pair is either covered by a rule or reported as unchecked ---

@pytest.fixture
def no_brand_list(monkeypatch):
    """A machine without data/indian_brands.json.gz, such as CI (the file is not in Git)."""
    monkeypatch.setattr("drug_module.indian_brands.load", dict)


@pytest.mark.parametrize("new,active", [("Warfarin", "Clarithromycin"), ("Lisinopril", "Losartan"),
                                        ("Sildenafil", "Nitroglycerin"), ("Viagra 50mg", "Nitroglycerin")])
def test_pair_without_a_rule_is_never_safe(cds, new, active):
    r = screen(cds, [new], [active])
    assert r.screen_status in ("no_matching_local_rule", "needs_review")
    assert r.rule_coverage != "FULL"
    assert len(r.unchecked_pairs) == 1
    assert r.unchecked_pairs[0].label_quote, "the label has a warning about this pair"


def test_one_known_interaction_does_not_hide_an_unchecked_pair(cds):
    r = screen(cds, ["Warfarin"], ["Aspirin", "Clarithromycin"])
    assert r.screen_status == "critical"
    assert r.rule_coverage == "PARTIAL"
    assert [set(p.drug_pair) for p in r.unchecked_pairs] == [{"warfarin", "clarithromycin"}]


def test_pairs_the_patient_already_takes_are_not_listed(cds):
    r = screen(cds, ["Metformin"], ["Warfarin", "Clarithromycin"])
    assert all("metformin" in p.drug_pair for p in r.unchecked_pairs)


def test_single_medicine_is_not_called_safe(cds):
    assert screen(cds, ["Metformin"]).screen_status == "no_alerts"


@pytest.mark.parametrize("a,b", [
    ("Sildenafil", "Nitroglycerin"), ("Simvastatin", "Clarithromycin"), ("Morphine", "Alprazolam"),
    ("Rizatriptan", "Selegiline"), ("Rasagiline", "Atomoxetine"), ("Linezolid", "Sertraline"),
])
def test_pair_the_label_says_not_to_combine_needs_a_reason(cds, a, b):
    for new, old in ((a, b), (b, a)):
        r = screen(cds, [new], [old])
        assert r.screen_status == "needs_review"
        assert [p.needs_reason for p in r.unchecked_pairs] == [True] and r.unchecked_pairs[0].label_quote


@pytest.mark.parametrize("a,b", [("Clarithromycin", "Warfarin"), ("Metformin", "Warfarin"), ("Heparin", "Rasburicase"), ("Sodium nitroprusside", "Dextrose")])
def test_other_label_text_does_not_stop_the_prescription(cds, a, b):
    r = screen(cds, [a], [b])
    assert r.screen_status == "no_matching_local_rule" and not any(p.needs_reason for p in r.unchecked_pairs)


@pytest.mark.parametrize("candidates,active", [(["Metformin"], []), (["Ibuprofen"], ["Warfarin"]), (["DrugABC"], [])])
def test_response_says_what_was_not_checked(cds, candidates, active):
    r = cds.screen_prescription(PrescriptionScreenRequest(
        candidate_medications=candidates, active_medications=active, active_conditions=["CKD stage 5", "Pregnancy"]))
    assert r.rule_coverage != "FULL"
    said = " ".join(r.not_checked).lower()
    assert all(w in said for w in ("dose", "pregnan", "kidney", "liver", "age"))
    assert "ckd stage 5, pregnancy" in said


# --- allergies ---

@pytest.mark.parametrize("allergy,drug", [
    ("Penicillin", "Amoxicillin"), ("Penicillin allergy", "Amoxicillin"), ("allergic to penicillin", "Amoxicillin 500mg"),
    ("penicillin (rash)", "Augmentin"), ("Amoxicillin", "Ampicillin"), ("Sulfa drugs", "Bactrim"), ("nsaids", "Ibuprofen"),
    ("Cephalosporins", "Cephalexin"), ("Crocin", "Dolo 650"), ("statins", "Atorvastatin"), ("Lipitor", "Atorvastatin"),
])
def test_allergy_is_a_hard_stop(cds, allergy, drug):
    r = screen(cds, [drug], allergies=[allergy])
    assert r.screen_status == "critical" and r.contraindications


@pytest.mark.parametrize("allergy,drug", [("Penicilin", "Amoxicillin"), ("red tablet from childhood", "Amoxicillin"),
                                          ("not allergic to penicillin", "Amoxicillin"), ("पेनिसिलिन", "Amoxicillin")])
def test_unclear_allergy_needs_review(cds, allergy, drug):
    r = screen(cds, [drug], allergies=[allergy])
    assert r.screen_status == "needs_review" and r.allergy_reviews and not r.contraindications


@pytest.mark.parametrize("allergy,drug", [("No known drug allergies", "Amoxicillin"), ("NKDA", "Amoxicillin"), ("None", "Amoxicillin"),
                                          ("Peanuts", "Amoxicillin"), ("dust allergy", "Metformin"), ("Penicillin allergy", "Metformin")])
def test_unrelated_or_absent_allergy_is_quiet(cds, allergy, drug):
    r = screen(cds, [drug], allergies=[allergy])
    assert not r.contraindications and not r.allergy_reviews


@pytest.mark.parametrize("allergy,drug", [
    ("sulfa", "Septran DS"), ("Penicillin allergy", "Mox 500"), ("penicillin", "Novamox 500"), ("penicillin", "Moxikind-CV 625"),
    ("penicillin", "Clavam 625"), ("cephalosporin", "Taxim-O 200"), ("nsaids", "Zerodol-P"), ("nsaids", "Voveran 50"),
    ("nsaids", "Meftal Spas"),
])
def test_unknown_medicine_with_a_medicine_allergy_needs_review(no_brand_list, cds, allergy, drug):
    r = screen(cds, ["Metformin", drug], allergies=[allergy])
    assert r.screen_status == "needs_review" and not r.contraindications
    assert len(r.allergy_reviews) == 1 and drug in r.allergy_reviews[0]


@pytest.mark.parametrize("allergies", [[], ["No known drug allergies"], ["Peanuts"]])
def test_unknown_medicine_without_a_medicine_allergy_is_quiet(cds, allergies):
    r = screen(cds, ["Septran DS"], allergies=allergies)
    assert not r.contraindications and not r.allergy_reviews


def test_allergic_alternative_is_not_offered(cds):
    plain = screen(cds, ["Ibuprofen"], ["Warfarin"]).candidate_alternatives
    allergic = screen(cds, ["Ibuprofen"], ["Warfarin"], ["paracetamol allergy"]).candidate_alternatives
    assert any("paracetamol" in a["candidate_drug"].lower() for a in plain)
    assert not any("paracetamol" in a["candidate_drug"].lower() for a in allergic)


# --- questions that name two medicines ---

@pytest.mark.parametrize("question,must_quote", [
    ("Is it safe to take sildenafil with nitroglycerin?", "hypotension"),
    ("Can I take simvastatin with clarithromycin?", "contraindicated"),
    ("tramadol and sertraline together?", "serotonin"),
    ("Can my father take Viagra while on nitroglycerin?", "hypotension"),
    ("What is the maximum dose of simvastatin with amlodipine?", "20 mg"),
    ("Is sildenafill ok with nitroglycerin?", "hypotension"),
])
def test_pair_question_quotes_the_label_without_a_verdict(cds, question, must_quote):
    r = ask(cds, question)
    assert must_quote in r.answer.lower()
    assert r.verification_status == "label_text_unreviewed" and not r.is_grounded
    assert "not been reviewed" in r.answer
    assert r.citations and all(c.url.startswith("https://dailymed") and c.text in r.answer for c in r.citations)
    assert not r.drug_interactions, "no severity may be invented for an unreviewed pair"


def test_pair_question_uses_the_rule_when_there_is_one(cds):
    r = ask(cds, "Can I take aspirin with warfarin?")
    assert r.drug_interactions[0].rule_id == "RUL-INT-001" and "RUL-INT-001" in r.answer
    assert r.citations[0].url == r.drug_interactions[0].source_url


@pytest.mark.parametrize("question", ["Can I take domperidone with ketoconazole?", "Can I take zombiazole with warfarin?"])
def test_pair_with_no_information_says_not_checked(cds, question):
    r = ask(cds, question)
    assert r.abstained and r.verification_status == "no_rule_for_pair"
    assert "does not mean" in r.answer and not r.citations


def test_question_about_current_medicines_checks_them(cds):
    r = ask(cds, "Can I take ibuprofen with my current medicines?", mode="patient",
            patient_context=PatientContext(active_medications=["Lithium carbonate 300mg"]))
    assert "lithium" in r.answer.lower() and r.citations


@pytest.mark.parametrize("language", ["hi", "mr", "gu"])
def test_not_reviewed_notice_is_localized(cds, language):
    english = ask(cds, "Is it safe to take sildenafil with nitroglycerin?").answer
    local = ask(cds, "Is it safe to take sildenafil with nitroglycerin?", language=language).answer
    assert local != english and "Do not use nitroglycerin" in local


@pytest.mark.parametrize("question", [
    "What is the difference between metformin and glipizide?", "What are the side effects of amlodipine?",
    "What is oxycodone/acetaminophen?", "What is hydrocodone with paracetamol?", "Symptoms of diabetes and hypertension"])
def test_other_questions_are_not_pair_checks(cds, question):
    """Since DEC-076 these are quoted from the label (label_quote) instead of reaching retrieval; still not pair checks."""
    assert ask(cds, question).pipeline_mode in ("label_quote", "hybrid_quote")  # hybrid_quote: topics, since DEC-106


# --- found by probing after the first version passed ---

@pytest.mark.parametrize("name,active,rule", [("Ecosprin 75", "Warfarin", "RUL-INT-001"), ("Warfarin sodium 5mg", "Aspirin EC 75 mg", "RUL-INT-001"),
                                              ("Combiflam", "Warfarin", "RUL-INT-002")])
def test_rule_is_found_under_the_name_typed(cds, name, active, rule):
    """The save endpoint blocks on involved_medications, so it must hold the name exactly as entered."""
    hits = [i for i in screen(cds, [name], [active]).interactions if i.rule_id == rule]
    assert hits and name in hits[0].involved_medications


@pytest.mark.parametrize("allergy,drug,status", [
    ("penicillin", "Amoxicillin/Clavulanate 625", "critical"), ("penicillin - not severe", "Amoxicillin", "critical"),
    ("Zerodol", "Zerodol SP", "critical"), ("penicillin", "Amoxicilin 500", "needs_review"), ("Unknown", "Amoxicillin", "needs_review"),
    ("sulfa", "Furosemide", "no_alerts")])
def test_more_allergy_wording(cds, allergy, drug, status):
    assert screen(cds, [drug], allergies=[allergy]).screen_status == status


@pytest.mark.parametrize("question", ["My mother Julie takes ibuprofen with milk", "Can I take metformin with food?", "Can I take warfarin with breakfast?",
                                      "Is it safe to take aspirin?", "Can I drink alcohol while taking sertraline?"])
def test_one_medicine_questions_are_not_pairs(cds, question):
    res = ask(cds, question)
    assert res.pipeline_mode == "label_quote"
    assert len({c.title.split(" (")[0].split(" - ")[0] for c in res.citations}) == 1  # one medicine; "Julie" is not a brand here


def test_unknown_brand_is_named_as_unchecked(no_brand_list, cds):
    assert "zerodol" in ask(cds, "Can I take Zerodol with warfarin?").answer


def test_known_brand_is_named_with_its_ingredients(monkeypatch, cds):
    monkeypatch.setattr("drug_module.indian_brands.load", lambda: {"zerodol": [["aceclofenac"]]})
    answer = ask(cds, "Can I take Zerodol with warfarin?").answer
    assert "**Zerodol** = aceclofenac" in answer and "does not mean it is safe" in answer


@pytest.fixture
def few_brands(monkeypatch):
    monkeypatch.setattr("drug_module.indian_brands.load", lambda: {
        "ecosprin gold": [["aspirin", "atorvastatin calcium", "clopidogrel bisulfate"]],
        "meftal spas": [["dicycloverine hydrochloride", "mefenamic acid"], ["dicycloverine hydrochloride"]],
        "telma h": [["hydrochlorothiazide", "telmisartan"]], "sinarest": [["oxymetazoline hydrochloride"]],
        "moxikind cv": [["amoxicillin trihydrate", "clavulanic acid"]], "pacimol": [["paracetamol"]], "dolo": [["paracetamol"]], "mox": [["amoxicillin"]], "glycomet": [["metformin hydrochloride"]],
        "fourall": [["atorvastatin", "cetirizine", "omeprazole", "paracetamol"]]})


def test_chat_answers_about_every_medicine_in_a_brand(few_brands, cds):
    r = ask(cds, "What are the side effects of Ecosprin Gold?")
    titles = " ".join(c.title for c in r.citations).lower()
    assert all(m in titles for m in ("aspirin", "atorvastatin", "clopidogrel")) and not r.abstained
    assert r.answer.startswith("**Ecosprin Gold** = aspirin + atorvastatin + clopidogrel")


def test_chat_checks_every_medicine_in_a_brand(few_brands, cds):
    r = ask(cds, "Can I take Ecosprin Gold with warfarin?")
    assert "RUL-INT-001" in r.answer and "warfarin" in r.answer and "clopidogrel + warfarin" in r.answer.lower().replace("warfarin + clopidogrel", "clopidogrel + warfarin")
    assert r.answer.count("**Ecosprin Gold** =") == 1


def test_chat_says_when_a_brand_is_not_certain_or_not_fully_quoted(few_brands, cds):
    assert "mefenamic acid" in ask(cds, "What are the side effects of Meftal Spas?").answer
    assert "Nothing is quoted below for: paracetamol" in ask(cds, "What are the side effects of Fourall?").answer


def test_one_brand_is_not_a_pair_with_itself(few_brands, cds):
    r = ask(cds, "Can I take Telma H while pregnant?")
    assert "Not checked" not in r.answer and "telmisartan" in " ".join(c.title for c in r.citations).lower()


def test_a_brand_is_never_answered_from_a_similar_medicine(few_brands, cds):
    r = ask(cds, "Sinarest side effects")  # was answered from xylometazoline's label
    assert r.abstained and not r.citations and "oxymetazoline" in r.answer


@pytest.mark.parametrize("question", ["Dose of Ecosprin Gold?", "How many Ecosprin Gold tablets a day?", "When should I take Ecosprin Gold?",
                                      "Ecosprin Gold की खुराक क्या है?", "Dose of Pacimol 650?"])
def test_a_brand_never_gets_the_dose_of_another_product(few_brands, cds, question):
    """A patient was shown the aspirin painkiller's "1 to 2 tablets every 4 hours" as the dose of Ecosprin Gold (DEC-113)."""
    r = ask(cds, question)
    assert not [c for c in r.citations if c.section == "Dosage & Administration"] and "tablets every" not in r.answer
    assert "**" in r.answer and ("No dose is shown" in r.answer or "खुराक नहीं दिखाई" in r.answer)


@pytest.mark.parametrize("question,kept", [("Can I take Ecosprin Gold with food?", "Patient Information"),
                                           ("What is Ecosprin Gold used for and what is the dose?", "Indications & Usage")])
def test_the_rest_of_the_answer_stays_when_the_dose_is_left_out(few_brands, cds, question, kept):
    r = ask(cds, question)
    sections = {c.section for c in r.citations}
    assert kept in sections and "Dosage & Administration" not in sections and "No dose is shown" in r.answer and not r.abstained
    assert not [c for c in r.citations if "Clopidogrel" in c.title and c.section == "Warnings & Precautions"]  # it still had its own answer


def test_a_kidney_question_gets_the_warnings_when_the_dose_is_left_out(few_brands, cds):
    r = ask(cds, "Is Telma H safe in kidney disease?")
    text = " ".join(c.title + c.text for c in r.citations).lower()
    assert "severe renal disease" in text and "impaired renal function" in text and "dosage & administration" not in text


@pytest.mark.parametrize("question", ["Dose of Moxikind CV 625?", "Dose of Glycomet 500?"])
def test_a_dose_stays_when_the_label_is_for_the_same_medicines_in_mg(few_brands, cds, question):
    r = ask(cds, question)
    assert "Dosage & Administration" in {c.section for c in r.citations} and "No dose is shown" not in r.answer


@pytest.mark.parametrize("brand_list", ["few_brands", "no_brand_list"])
@pytest.mark.parametrize("question,medicines", [
    ("What are the side effects of Dolo 650?", ["acetaminophen"]),  # quoted eszopiclone, a sleeping pill (DEC-114)
    ("What are the side effects of Combiflam?", ["acetaminophen", "ibuprofen"]),
    ("crocin ke side effects kya hai", ["acetaminophen"]), ("What is Brufen used for?", ["ibuprofen"]),
    ("What are the side effects of Ecosprin 75?", ["aspirin"])])
def test_a_well_known_brand_is_answered_from_its_own_medicines(request, cds, brand_list, question, medicines):
    request.getfixturevalue(brand_list)
    r = ask(cds, question)
    assert {c.title.split(" (")[0].lower() for c in r.citations} == set(medicines)


@pytest.mark.parametrize("question", ["What are the side effects of Mox?", "side effects of mox", "mox ke side effects",
                                      "What is mox?", "Is mox safe in pregnancy?", "Mox"])
def test_a_three_letter_brand_is_read_where_a_medicine_name_goes(few_brands, cds, question):
    """Quoted moxifloxacin, a different antibiotic."""
    assert {c.title.split(" (")[0].lower() for c in ask(cds, question).citations} == {"amoxicillin"}


@pytest.mark.parametrize("question,medicine", [
    ("सर्ट्रालीन किसके लिए प्रयोग की जाती है?", "sertraline"), ("Levocetirizine चे दुष्परिणाम कोणते?", "levocetirizine")])
def test_a_leftover_hindi_or_marathi_word_is_not_an_unknown_medicine(no_brand_list, cds, question, medicine):
    """Refused for "jati" and "che", which only belong to the grammar."""
    assert {c.title.split(" (")[0].lower() for c in ask(cds, question).citations} == {medicine}


def test_an_unknown_short_name_beside_a_known_medicine_is_still_refused(no_brand_list, cds):
    r = ask(cds, "Can I take zify with warfarin?")
    assert not r.citations or "zify" in r.answer.lower()


def test_iron_tablets_are_not_the_medicine_that_removes_iron(no_brand_list, cds):
    """Quoted deferasirox, for iron overload."""
    assert {c.title.split(" (")[0].lower() for c in ask(cds, "Side effects of iron tablets?").citations} == {"ferrous sulfate"}


def test_vildagliptin_has_no_label_and_is_named(few_brands, cds):
    r = ask(cds, "What are the side effects of Galvus Met?")
    assert r.abstained and "vildagliptin" in r.answer


@pytest.mark.parametrize("question", ["What are the side effects of Xyzol?", "xyza side effects", "Dose of Zolfy 10?", "Can I take Xyza daily?",
                                      "zify side effects", "What is zify?", "Is zify safe in pregnancy?", "side effects of mox", "Zify?"])
def test_a_short_unknown_name_is_never_answered_from_another_label(no_brand_list, cds, question):
    r = ask(cds, question)
    assert r.abstained and not r.citations


def test_three_medicines_show_the_rule_and_the_rest(cds):
    r = ask(cds, "Can I take aspirin, warfarin and clarithromycin together?")
    assert "RUL-INT-001" in r.answer and "warfarin + clarithromycin" in r.answer and "not been reviewed" in r.answer


def test_hindi_question_with_english_setting(cds):
    assert "RUL-INT-001" in ask(cds, "क्या मैं एस्पिरिन को वारफेरिन के साथ ले सकता हूँ?").answer


def test_follow_up_question_keeps_the_medicine(cds):
    r = ask(cds, "Can I take it with nitroglycerin?", conversation_history=[
        {"role": "user", "content": "What is sildenafil used for?"}, {"role": "assistant", "content": "Sildenafil treats erectile dysfunction."}])
    assert "sildenafil" in r.answer.lower() and r.citations


def test_missing_label_file_means_not_checked(cds, monkeypatch):
    from drug_module import label_evidence
    monkeypatch.setattr(label_evidence, "load", lambda: {"names": {}, "fda_classes": {}, "words": [], "pairs": {}})
    r = screen(cds, ["Warfarin"], ["Clarithromycin"])
    assert r.screen_status == "no_matching_local_rule" and r.unchecked_pairs[0].label_quote is None
    assert screen(cds, ["Amoxicillin"], allergies=["penicillin allergy"]).screen_status == "critical"


# --- found when auditing DEC-073 (DEC-074) ---

def test_unreviewed_rules_say_so(cds):
    """The rules are written by this project; until a pharmacist grades them nobody may be told they are reviewed."""
    r = ask(cds, "Can I take aspirin with warfarin?")
    assert r.drug_interactions[0].review_status == "NOT_CLINICIAN_REVIEWED"
    assert "not been reviewed by a clinician" in r.answer
    assert not any("reviewed" in c.title.lower() for c in r.citations)
    assert screen(cds, ["Aspirin"], ["Warfarin"]).interactions[0].review_status == "NOT_CLINICIAN_REVIEWED"


def test_note_disappears_once_the_rule_data_is_signed_off(cds, monkeypatch):
    signed = {k: {**v, "review_status": "CLINICIAN_REVIEWED"} for k, v in cds.interaction_dict.items()}
    monkeypatch.setattr(cds, "_interaction_dict", signed)
    assert "not been reviewed by a clinician" not in ask(cds, "Can I take aspirin with warfarin?").answer


def test_a_rule_without_review_data_counts_as_unreviewed(tmp_path):
    from drug_module.data_loader import load_drugbank
    f = tmp_path / "rules.json"
    f.write_text('{"rules": [{"drug_a": "a", "drug_b": "b"}]}', encoding="utf-8")
    assert load_drugbank(str(f))[("a", "b")]["review_status"] == "NOT_CLINICIAN_REVIEWED"


def test_indic_text_is_normalised_for_every_question_not_only_pairs():
    """Hindi typed while the app is set to English must reach retrieval in English."""
    seen = []

    class Stop(Exception):
        pass

    class Guardrails:
        def check_emergency(self, text):
            seen.append(text)
            raise Stop

    class Pipeline:
        guardrails = Guardrails()

    from cds_module.models import CDSEvaluateRequest
    from cds_module.orchestrator import CDSOrchestrator
    with pytest.raises(Stop):
        CDSOrchestrator(rag_pipeline=Pipeline()).evaluate(CDSEvaluateRequest(clinical_query="मेटफॉर्मिन के दुष्प्रभाव क्या हैं?", language="en"))
    assert "metformin" in seen[0].lower()


def test_label_quote_is_the_warning_not_a_table_heading():
    """"[See Warnings and Precautions]" is a cross-reference; it must not outrank the sentence that warns."""
    from drug_module.label_evidence import label_quotes
    assert "hypotension" in label_quotes("clarithromycin", "amlodipine")[0]["quote"]


# --- intake defaults (DEC-075): "never asked" is not "no allergies" ---

@pytest.mark.parametrize("allergies,status", [(None, "not_recorded"), ([""], "not_recorded"), (["NKDA"], "none_known"),
                                              (["No known drug allergies"], "none_known"), (["Penicillin, sulfa"], "recorded")])
def test_allergy_status_tells_never_asked_from_none(cds, allergies, status):
    assert cds.screen_prescription(PrescriptionScreenRequest(candidate_medications=["Metformin"], allergies=allergies)).allergy_status == status


def test_one_allergy_string_is_split_by_python_not_by_callers(cds):
    r = screen(cds, ["Amoxicillin", "Bactrim"], allergies=["Penicillin allergy, sulfa drugs (rash)"])
    assert len(r.contraindications) == 2


def test_pair_answer_quotes_both_labels_when_both_speak(cds):
    """Each label is written about its own drug; the doctor sees what both say."""
    r = ask(cds, "Can simvastatin be taken with clarithromycin?")
    cited = {c.title.split(" label:")[0].lower() for c in r.citations}
    assert cited == {"simvastatin", "clarithromycin"}
    assert all(c.text in r.answer for c in r.citations)


def test_local_and_british_names_are_found_in_pair_questions():
    from drug_module.normalizer import find_medicines
    assert "sulfamethoxazole/trimethoprim" in find_medicines("can i take sulphamethoxazole/trimethoprim with warfarin")[0] or \
        "sulfamethoxazole" in " ".join(find_medicines("can i take sulphamethoxazole with warfarin")[0])
    assert "sodium valproate" in find_medicines("sodium valproate with aspirin")[0]


def test_medicine_named_in_a_question_is_checked_against_the_patients_allergies(cds):
    """Browser test (DEC-087): a doctor asking about amoxicillin for a penicillin-allergic patient got no allergy alert."""
    allergic = PatientContext(allergies=["Penicillin"])
    r = ask(cds, "Can I start amoxicillin 500 mg three times daily for this patient?", mode="doctor",
            patient_context=allergic)
    assert any("ALLERGY CONTRAINDICATION" in a and "Amoxicillin" in a for a in r.safety_alerts)
    r = ask(cds, "Can I start amoxicillin 500 mg three times daily for this patient?", mode="doctor",
            patient_context=PatientContext(allergies=["Sulfa"]))
    assert not any("ALLERGY CONTRAINDICATION" in a for a in r.safety_alerts)
