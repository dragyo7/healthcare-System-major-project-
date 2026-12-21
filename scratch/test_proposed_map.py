import re
from multilingual_module.canonicalizer import (
    CLINICAL_INTENT_MAP,
    match_corpus_drug_phonetically,
    extract_dosage_tokens,
    transliterate_token,
    CORPUS_DRUGS_SET
)

MAP = dict(CLINICAL_INTENT_MAP)
# 1. Unlink permissibility from co-prescribe:
MAP["घेता येईल का"] = "can take"
MAP["घेऊ शकतो का"] = "can take"
MAP["घेऊ शकते का"] = "can take"
MAP["घेता येईल"] = "can take"
MAP["ले सकते हैं"] = "can take"
MAP["ले सकता हूँ"] = "can take"
MAP["ले सकती हूँ"] = "can take"
MAP["दे सकते हैं"] = "can administer"
MAP["le sakte hain"] = "can take"
MAP["gheu shakto ka"] = "can take"
MAP["lai shakay"] = "can take"
MAP["લઈ શકાય"] = "can take"

# 2. Add allergy tokens:
MAP["पेनिसिलिनची ऍलर्जी"] = "penicillin allergy"
MAP["पेनिसिलिनची ऍलर्जी आहे"] = "penicillin allergy"
MAP["पेनिसिलिन ऍलर्जी"] = "penicillin allergy"
MAP["पेनिसिलिन"] = "penicillin"
MAP["पेन्सिलिन"] = "penicillin"
MAP["penisilin"] = "penicillin"
MAP["સલ્ફા"] = "sulfa"
MAP["सल्फा"] = "sulfa"
MAP["slpha"] = "sulfa"
MAP["ऍलर्जी"] = "allergy"
MAP["अलर्जी"] = "allergy"
MAP["एलर्जी"] = "allergy"
MAP["એલર્જી"] = "allergy"
MAP["elrji"] = "allergy"
MAP["alerji"] = "allergy"

# 3. Add frequency and timing:
MAP["दिन में दो बार"] = "twice daily"
MAP["din me do baar"] = "twice daily"
MAP["दिवसातून दोनदा"] = "twice daily"
MAP["divsatun donda"] = "twice daily"
MAP["દિવસમાં બે વાર"] = "twice daily"

MAP["दिन में एक बार"] = "once daily"
MAP["din me ek baar"] = "once daily"
MAP["दिवसातून एकदा"] = "once daily"
MAP["divsatun ekda"] = "once daily"
MAP["દિવસમાં એક વાર"] = "once daily"

MAP["दिन में तीन बार"] = "three times daily"
MAP["दिवसातून तीन वेळा"] = "three times daily"
MAP["દિવસમાં ત્રણ વાર"] = "three times daily"

MAP["din me kitni baar"] = "daily dosage frequency"
MAP["दिन में कितनी बार"] = "daily dosage frequency"
MAP["कितनी बार"] = "dosage frequency"
MAP["kitni baar"] = "dosage frequency"
MAP["किती वेळा"] = "dosage frequency"
MAP["કેટલી વાર"] = "dosage frequency"

MAP["खाली पेट"] = "on an empty stomach"
MAP["khali pet"] = "on an empty stomach"
MAP["उपाशी पोटी"] = "on an empty stomach"
MAP["upashi poti"] = "on an empty stomach"
MAP["ભૂખ્યા પેટે"] = "on an empty stomach"

MAP["सोने से पहले"] = "at bedtime"
MAP["sone se pehle"] = "at bedtime"
MAP["झोपण्यापूर्वी"] = "at bedtime"
MAP["ઊંઘતા પહેલા"] = "at bedtime"

MAP["शराब के साथ"] = "with alcohol"
MAP["sharab ke sath"] = "with alcohol"
MAP["अल्कोहोलसोबत"] = "with alcohol"
MAP["alcohol ke sath"] = "with alcohol"
MAP["દારૂ સાથે"] = "with alcohol"

MAP["डोस विसरल्यास"] = "missed dose"
MAP["डोस चुकल्यास"] = "missed dose"
MAP["खुराक भूल जाने पर"] = "missed dose"

def canonicalize_test(raw):
    raw = raw.strip()
    extracted_dosages = extract_dosage_tokens(raw)
    working_text = raw
    extracted_drugs = []
    for indic_phrase, english_equiv in sorted(MAP.items(), key=lambda x: -len(x[0])):
        pattern = re.compile(rf"(?<![^\s\.,\?!।\(\)]){re.escape(indic_phrase)}(?![^\s\.,\?!।\(\)])", re.IGNORECASE)
        if pattern.search(working_text):
            working_text = pattern.sub(f" {english_equiv} ", working_text)
    tokens = working_text.split()
    processed = []
    for tok in tokens:
        clean = re.sub(r"^[\s,.!?।;:\"\'\(\)\[\]{}]+|[\s,.!?।;:\"\'\(\)\[\]{}]+$", "", tok)
        matched = match_corpus_drug_phonetically(clean)
        if matched:
            if matched not in extracted_drugs:
                extracted_drugs.append(matched)
            processed.append(matched)
        else:
            if re.search(r"[a-zA-Z0-9]", tok):
                processed.append(tok)
            else:
                trans = transliterate_token(clean)
                if trans:
                    processed.append(trans)
    return " ".join(processed), extracted_drugs, extracted_dosages

test_queries = [
    ("Hindi alcohol negation", "क्या मेटफॉर्मिन को शराब के साथ नहीं लेना चाहिए?"),
    ("Hindi dosage & frequency", "मेटफॉर्मिन 500mg दिन में दो बार कैसे लें?"),
    ("Marathi empty stomach", "पँटोप्राझोल उपाशी पोटी घ्यावी का?"),
    ("Marathi allergy inquiry", "मला पेनिसिलिनची ऍलर्जी आहे, मी अमोक्सिसिलिन घेऊ शकतो का?"),
    ("Hindi allergy inquiry", "सल्फा एलर्जी होने पर क्या सावधानी रखें?"),
    ("Hinglish transliterated", "metformin 500mg din me kitni baar lena chahiye"),
    ("Romanized Marathi", "lisinopril 10mg kadhi ghyave"),
    ("Marathi missed dose", "डोस विसरल्यास डबल डोस घेऊ नका")
]

for name, q in test_queries:
    canon, drugs, dosages = canonicalize_test(q)
    print(f"[{name}]")
    print("  Input:", q)
    print("  Canonical:", canon)
    print("  Drugs:", drugs, "Dosages:", dosages)
    print()
