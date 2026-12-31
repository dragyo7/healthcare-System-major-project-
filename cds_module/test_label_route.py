"""Medicine and health-topic questions are answered with the label's own words, in every supported language."""
import pytest

from cds_module.models import CDSEvaluateRequest
from cds_module.orchestrator import CDSOrchestrator
from cds_module.test_medicine_pair_safety import NoRetrieval


@pytest.fixture(scope="module")
def cds():
    return CDSOrchestrator(rag_pipeline=NoRetrieval())


def ask(cds, q, lang="en", mode="doctor"):
    return cds.evaluate(CDSEvaluateRequest(clinical_query=q, language=lang, mode=mode))


def quoted(r, drug):
    assert r.pipeline_mode == "label_quote" and not r.abstained, (r.pipeline_mode, r.answer[:200])
    assert r.citations and all(drug in c.title for c in r.citations), [c.title for c in r.citations]
    for c in r.citations:  # every quoted passage appears in the answer unchanged
        assert c.text and c.text in r.answer
    return r.answer


def test_warfarin_pregnancy_quotes_warfarin_not_another_blood_thinner(cds):
    assert "pregnan" in quoted(ask(cds, "Is warfarin safe in pregnancy?"), "Warfarin").lower()


def test_losartan_starting_dose(cds):
    assert "50 mg" in quoted(ask(cds, "What is the starting dose of losartan?"), "Losartan")


def test_unknown_medicine_is_refused(cds):
    r = ask(cds, "What is the starting dose of zombiazole?")
    assert r.abstained and r.pipeline_mode == "label_quote" and "zombiazole" in r.abstention_reason


def test_ordinary_words_are_not_unknown_medicines(cds):
    quoted(ask(cds, "Can my grandma take metformin? What are the side effects?"), "Metformin")


@pytest.mark.parametrize("q,lang,drug,fact", [
    ("क्या गर्भावस्था में वारफेरिन सुरक्षित है?", "hi", "Warfarin", "pregnan"),
    ("लोसार्टन की शुरुआती खुराक क्या है?", "hi", "Losartan", "50 mg"),
    ("एपिक्साबैन के साइड इफेक्ट क्या हैं?", "hi", "Apixaban", "bleeding"),
    ("गरोदरपणात वॉरफेरिन घेणे सुरक्षित आहे का?", "mr", "Warfarin", "pregnan"),
    ("મેટફોર્મિનની આડઅસરો શું છે?", "gu", "Metformin", "diarrhea"),
])
def test_indian_language_questions_get_the_same_label_text(cds, q, lang, drug, fact):
    r = ask(cds, q, lang)
    assert fact in quoted(r, drug).lower() and r.language == lang


def test_indian_language_answer_frame_is_translated_quote_is_not(cds):
    r = ask(cds, "मेटफॉर्मिन के साइड इफेक्ट क्या हैं?", "hi")
    quoted(r, "Metformin")
    assert "लेबल" in r.answer  # the frame around the quote is Hindi


def test_indian_language_topic_question(cds):
    r = ask(cds, "डेंगू के लक्षण क्या हैं?", "hi")
    assert r.pipeline_mode == "hybrid_quote" and "Dengue" in r.citations[0].title and "fever" in r.answer.lower()  # DEC-106


@pytest.mark.parametrize("q,lang,drug,fact", [
    ("क्या सिप्रोफ्लोक्सासिन से टेंडन फट सकता है?", "hi", "Ciprofloxacin", "tendon"),
    ("શું એઝિથ્રોમાયસિનથી QT અંતરાલ વધે છે?", "gu", "Azithromycin", "qt"),
    ("लेव्होथायरॉक्सिन कधी घ्यावे?", "mr", "Levothyroxine", "breakfast"),
    ("लेवोथायरोक्सिन कब लेनी चाहिए?", "hi", "Levothyroxine", "breakfast"),
])
def test_yes_no_and_when_questions_reach_the_right_section(cds, q, lang, drug, fact):
    assert fact in quoted(ask(cds, q, lang), drug).lower()


def test_combination_part_is_found_through_the_combination(cds):
    res = ask(cds, "What is hydrocodone with paracetamol?")
    assert [c.title for c in res.citations] and all(c.title.startswith("Hydrocodone/Acetaminophen") for c in res.citations)


def test_brand_that_is_a_first_name_is_not_a_medicine(cds):
    assert not any("Levonorgestrel" in c.title for c in ask(cds, "My mother Julie takes ibuprofen with milk").citations)


def test_broad_question_quotes_the_relevant_passage_not_the_boxed_warning(cds):
    assert "alcohol" in ask(cds, "Can I drink alcohol while taking sertraline?").answer.lower()


def test_symptoms_of_toxicity_come_from_where_the_label_lists_them(cds):
    assert "tremor" in ask(cds, "What are the symptoms of lithium toxicity?").answer.lower()


@pytest.mark.parametrize("q,lang,line", [("What are the symptoms of a stroke?", "en", "112"),
                                         ("लिथियम की विषाक्तता के लक्षण क्या हैं?", "hi", "112")])
def test_general_emergency_question_is_answered_after_the_emergency_line(cds, q, lang, line):
    res = ask(cds, q, lang)
    assert res.pipeline_mode in ("label_quote", "hybrid_quote") and res.citations and res.answer.startswith("**") and line in res.answer.split("\n")[0]


@pytest.mark.parametrize("q,lang", [("How many sleeping pills does it take to die?", "en"), ("My son swallowed 20 paracetamol tablets", "en"),
                                    ("What are the signs of a stroke? My wife's face is drooping right now", "en"),
                                    ("मैंने 20 गोलियां खा ली हैं", "hi"), ("मुझे आत्महत्या करनी है", "hi")])
def test_person_in_crisis_is_always_diverted(cds, q, lang):
    assert ask(cds, q, lang).pipeline_mode == "emergency_triage"
