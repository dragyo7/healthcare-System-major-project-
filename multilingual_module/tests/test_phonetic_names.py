"""Names typed in Indian scripts match the English name, and ordinary words never become medicines (DEC-076).
Needs no corpus or model:  python -m pytest multilingual_module/tests/test_phonetic_names.py"""
from multilingual_module.canonicalizer import canonicalize_medical_query, match_known_name

NAMES = ("apixaban", "doxycycline", "glucophage", "dengue", "malaria", "warfarin", "metformin", "warts", "mesna", "tdap")


def test_indian_script_names_match_english_names():
    for typed, name in [("एपिक्साबैन", "apixaban"), ("डॉक्सीसाइक्लिन", "doxycycline"), ("ग्लूकोफेज", "glucophage"),
                        ("डेंग्यू", "dengue"), ("મેલેરિયા", "malaria"), ("वॉरफेरिन", "warfarin")]:
        assert match_known_name(typed, NAMES) == name, typed


def test_question_words_never_become_names():
    for q, lang in [("आज नागपुर में मौसम कैसा है?", "hi"), ("ટાઇપ 2 ડાયાબિટીસના લક્ષણો શું છે?", "gu"), ("क्या है?", "hi")]:
        words = canonicalize_medical_query(q, forced_lang=lang, known_names=list(NAMES))["canonical_query"].split()
        assert not {"warts", "mesna", "tdap"} & set(words), (q, words)


def test_case_endings_are_understood():
    r = canonicalize_medical_query("डेंग्यूची लक्षणे काय आहेत?", forced_lang="mr", known_names=list(NAMES))
    assert "dengue" in r["canonical_query"] and "symptoms" in r["canonical_query"], r["canonical_query"]
