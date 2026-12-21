"""
Deterministic, lightweight Language Detection for Clinical Queries.
Accurately detects English, Hindi, and Marathi with zero external dependencies.
Distinguishes Devanagari script between Hindi and Marathi using characteristic lexical and grammatical markers.
"""
import re
from typing import Dict, Any, Tuple
from multilingual_module.languages import SupportedLanguage, DEFAULT_LANGUAGE


# Devanagari Unicode block: U+0900 to U+097F
DEVANAGARI_REGEX = re.compile(r"[\u0900-\u097F]")
# Gujarati Unicode block: U+0A80 to U+0AFF
GUJARATI_REGEX = re.compile(r"[\u0A80-\u0AFF]")
LATIN_REGEX = re.compile(r"[a-zA-Z]")

# Distinctive grammatical and lexical markers for Marathi
# Unique characters: ळ (U+0933) is heavily used in Marathi and absent in modern standard Hindi
MARATHI_SPECIFIC_CHARS = {"ळ", "ऱ्ह", "ऱ"}

MARATHI_MARKERS = {
    # Auxiliary verbs & copulas
    "आहे", "आहेत", "होते", "नाही", "नाहीत", "असावे", "असेल", "झाले",
    # Postpositions & case markers
    "साठी", "मधील", "वरून", "कडे", "पेक्षा", "मुळे", "बद्दल",
    # Question words & conjunctions
    "काय", "कसे", "कधी", "कुठे", "कोणते", "आणि", "किंवा", "पण", "का",
    "कशासाठी", "कशाकरिता", "कशामुळे", "किती", "वेळा",
    # Verbal forms & imperatives
    "करावे", "घ्यावे", "घ्यावी", "घ्याव्यात", "घेऊ", "घेता", "घेतात", "घ्या",
    "वापरायचे", "सांगा", "माहिती", "औषध", "औषधे",
    "दुष्परिणाम", "तपासणी", "लक्षणे", "उपचार", "डोस", "प्रमाण",
    "नका", "नको", "येते", "येत", "येतात", "करू", "करा",
    "घेतल्यास", "झाल्यास", "असल्यास", "वाढल्यास", "विसरल्यास", "चुकल्यास",
    "शकतो", "शकते", "शकता", "शकत",
    # Clinical timing, frequency & pronouns
    "झोप", "रात्री", "सकाळी", "दुपारी", "उपाशी", "पोटी",
    "दोनदा", "एकदा", "तीनदा", "गोळ्या", "गोळी", "त्रास",
    "मला", "मी", "आपण",
}

# Distinctive grammatical markers for Hindi
HINDI_MARKERS = {
    # Auxiliary verbs & copulas
    "है", "हैं", "था", "थी", "थे", "नहीं", "होगी", "होगा", "हुआ",
    # Postpositions
    "के", "की", "का", "को", "से", "में", "पर", "लिए", "द्वारा", "साथ",
    # Question words & conjunctions
    "क्या", "कैसे", "कब", "कहाँ", "कौन", "और", "या", "लेकिन", "कितनी",
    # Verbal forms
    "करना", "लेना", "दीजिए", "दीजिये", "बताइए", "बताएं", "चाहिए",
    "सकता", "सकती", "सकते", "भूल", "जाने",
    "दवा", "दवाई", "नुकसान", "फायदे", "खुराक", "लक्षण", "इलाज",
    # Clinical timing, frequency & pronouns
    "पेट", "खाली", "गोली", "गोलियां", "बार", "दोबार", "एकबार",
    "मुझे", "मैं", "हम",
}

# Distinctive Romanized Indic lexical markers
ROMANIZED_MARATHI_MARKERS = {
    "kadhi", "ghyave", "ghyavi", "ghyavya", "kashasathi", "upashi", "poti",
    "donda", "ekda", "divsatun", "ahe", "ahet", "nahi", "kiti", "vela",
    "gheu", "shakto", "shakte", "naka", "sobat", "aushadh", "aushadhe",
    "dusparinam", "panyasobat", "jevananantar"
}

ROMANIZED_HINDI_MARKERS = {
    "din", "mein", "me", "baar", "lena", "chahiye", "kitni", "kaise",
    "kya", "sath", "khali", "pet", "nuksan", "fayde", "dawa", "dawai",
    "le", "sakte", "sakta", "sakti", "hain", "hai", "nahin", "nahi",
    "khurak", "sharab"
}

# Romanized Hindi markers that are also everyday English words ("show me", "my pet")
ENGLISH_WORD_MARKERS = {"me", "pet", "din", "le"}

# Distinctive grammatical markers for Gujarati
GUJARATI_MARKERS = {
    # Auxiliary verbs & copulas
    "છે", "છો", "હતા", "હતી", "હતું", "નથી", "થાય", "થશે",
    # Postpositions & case markers
    "માટે", "માં", "થી", "પર", "દ્વારા", "વિશે", "સાથે",
    # Question words & conjunctions
    "શું", "કેવી", "કેવી રીતે", "ક્યારે", "ક્યાં", "કોણ", "અને", "અથવા", "પણ", "કેટલી",
    # Verbal forms & clinical words
    "લેવી", "કરવું", "આપો", "જણાવો", "જોઈએ", "શકે", "શકાય", "દવા", "દવાઓ",
    "આડઅસર", "આડઅસરો", "દુષ્પરિણામ", "ડોઝ", "માત્રા", "લક્ષણો", "ઉપચાર", "ફાયદા",
    # Clinical timing & pronouns
    "પેટે", "ભૂખ્યા", "બે", "એક", "વાર", "મને", "હું",
}


def detect_language(text: str) -> Dict[str, Any]:
    """
    Detects language of input text (English, Hindi, Marathi, or Gujarati).

    Returns:
        {
            "language": "en" | "hi" | "mr" | "gu",
            "confidence": float (0.0 to 1.0),
            "script": "Latin" | "Devanagari" | "Gujarati" | "Mixed" | "Unknown",
            "is_indic": bool
        }
    """
    if not text or not text.strip():
        return {
            "language": DEFAULT_LANGUAGE,
            "confidence": 1.0,
            "script": "Latin",
            "is_indic": False
        }

    raw = text.strip()
    devanagari_chars = len(DEVANAGARI_REGEX.findall(raw))
    gujarati_chars = len(GUJARATI_REGEX.findall(raw))
    latin_chars = len(LATIN_REGEX.findall(raw))
    total_alpha = devanagari_chars + gujarati_chars + latin_chars

    # 1. Pure or predominantly Latin script -> English or Romanized Indic
    if (devanagari_chars == 0 and gujarati_chars == 0) or (latin_chars / max(total_alpha, 1) > 0.75):
        tokens_lower = [re.sub(r"^[\s,.!?।;:\"'()\[\]{}]+|[\s,.!?।;:\"'()\[\]{}]+$", "", t).lower() for t in raw.split()]
        rom_marathi_score = sum(1 for t in tokens_lower if t in ROMANIZED_MARATHI_MARKERS)
        rom_hindi_score = sum(1 for t in tokens_lower if t in ROMANIZED_HINDI_MARKERS)
        # Markers that are also English words count only next to a marker that is not
        if not any(t in ROMANIZED_HINDI_MARKERS - ENGLISH_WORD_MARKERS for t in tokens_lower):
            rom_hindi_score = 0

        if rom_marathi_score > rom_hindi_score:
            return {
                "language": SupportedLanguage.MARATHI.value,
                "confidence": round(min(0.70 + (rom_marathi_score * 0.10), 0.95), 2),
                "script": "Latin",
                "is_indic": True
            }
        elif rom_hindi_score > rom_marathi_score:
            return {
                "language": SupportedLanguage.HINDI.value,
                "confidence": round(min(0.70 + (rom_hindi_score * 0.10), 0.95), 2),
                "script": "Latin",
                "is_indic": True
            }

        return {
            "language": SupportedLanguage.ENGLISH.value,
            "confidence": 0.98 if (devanagari_chars == 0 and gujarati_chars == 0) else 0.85,
            "script": "Latin",
            "is_indic": False
        }

    # 2. Distinct Gujarati script block present
    if gujarati_chars > 0 and gujarati_chars >= devanagari_chars:
        script = "Gujarati" if latin_chars == 0 else "Mixed"
        return {
            "language": SupportedLanguage.GUJARATI.value,
            "confidence": 0.98 if latin_chars == 0 else 0.88,
            "script": script,
            "is_indic": True
        }

    # 3. Devanagari script present -> Distinguish Hindi vs Marathi
    script = "Devanagari" if latin_chars == 0 else "Mixed"

    # Fast character-level check: ळ is specifically Marathi in northern/western Indic
    if any(ch in raw for ch in MARATHI_SPECIFIC_CHARS):
        return {
            "language": SupportedLanguage.MARATHI.value,
            "confidence": 0.95,
            "script": script,
            "is_indic": True
        }

    # Token-level lexical scoring
    tokens = [t.strip(",.!?।;:\"'()[]{}") for t in raw.split()]
    marathi_score = sum(1 for t in tokens if t in MARATHI_MARKERS)
    hindi_score = sum(1 for t in tokens if t in HINDI_MARKERS)

    # In Marathi, sentence-final 'का' is a distinctive question particle ("घेऊ शकतो का?")
    # In Hindi, 'का' is a genitive postposition ('X का Y') and is not sentence-final.
    if tokens and tokens[-1] == "का":
        marathi_score += 1

    if marathi_score > hindi_score:
        confidence = min(0.60 + (marathi_score * 0.15), 0.98)
        return {
            "language": SupportedLanguage.MARATHI.value,
            "confidence": round(confidence, 2),
            "script": script,
            "is_indic": True
        }
    elif hindi_score > marathi_score:
        confidence = min(0.60 + (hindi_score * 0.15), 0.98)
        return {
            "language": SupportedLanguage.HINDI.value,
            "confidence": round(confidence, 2),
            "script": script,
            "is_indic": True
        }
    else:
        # Default tie-breaker for ambiguous Devanagari: Hindi (standard national fallback)
        return {
            "language": SupportedLanguage.HINDI.value,
            "confidence": 0.70,
            "script": script,
            "is_indic": True
        }


# Indic Emergency patterns (Hindi + Marathi + Gujarati)
INDIC_EMERGENCY_PATTERNS = [
    r"(?:(?:छाती|सीने)(?:त|\s*में)?\s*(?:खूप\s*|बहुत\s*|अत्यंत\s*)?(?:तीव्र\s*|तेज\s*)?(?:वेदना|दुखणे|दुखत(?:\s*आहे)?|दर्द))",
    r"(?:છાતી(?:માં)?\s*(?:ખૂબ(?:\s*જ)?\s*)?(?:તીવ્ર\s*|અસહ્ય\s*)?(?:દુખાવો|દર્દ))",
    r"(?:हार्ट\s*(?:अटॅक|अटैक)|हृदयविकाराचा\s*झटका|दिल\s*का\s*दौरा|હાર્ટ\s*એટેક|હૃદયરોગનો\s*હુમલો)",
    r"(?:घाम\s*फुटला|पसीना\s*छूट\s*रहा|घाम\s*येत\s*आहे)",
    # Chest with other words before the pain word ("सीने में आधे घंटे से बहुत दर्द", DEC-087). Burning (जलन) is not included.
    r"(?:सीने|छाती)(?:\s*में)?(?:\s+\S+){0,5}?\s+(?:दर्द|दबाव|जकड़न|भारीपन)",
    r"छाती(?:त|मध्ये)?(?:\s+\S+){0,5}?\s+(?:दुखत|दुखणे|वेदना|दाब)",
    r"છાતી(?:માં)?(?:\s+\S+){0,5}?\s+(?:દુખાવો|દર્દ|દબાણ|દુખે)",
    # Breathing difficulties (Hi, Mr, Gu)
    r"(?:श्वास\s*(?:घेता\s*येत\s*नाही|घेण्यास\s*त्रास|घुटमळणे))",
    r"(?:सांस\s*(?:नहीं\s*(?:आ\s*रही|ले\s*पा\s*रहा|ले\s*सकते)|लेने\s*में\s*(?:तकलीफ|कठिनाई|दिक्कत)|फूल\s*रही))",
    r"(?:શ્વાસ\s*(?:લેવામાં\s*(?:તકલીફ|મુશ્કેલી)|નથી\s*લઈ\s*શકાતો|ગૂંગળામણ))",
    # Unconsciousness / Stroke
    r"(?:बेहोश|बेहोशी|शुद्ध\s*हरपणे|अर्धांगवायू|स्ट्रोक|બેભાન|ચક્કર|લકવો|સ્ટ્રોક)",
    # Bleeding / Poisoning / Vomiting blood
    r"(?:रक्तस्त्राव|रक्त\s*उलटी|खून\s*की\s*उल्टी|विषबाधा|जहर|विष|રક્તસ્રાવ|લોહીની\s*ઉલટી|ઝેર|ઝેરી)",
    # Self-harm
    r"(?:आत्महत्या|स्वतःला\s*मारून|खुद\s*को\s*मारने|આત્મહત્યા)",
    # Many pills swallowed (DEC-077)
    r"(?:गोलियां?\s*(?:खा|निगल)\s*(?:ली|लिया|लीं)|गोळ्या\s*(?:खाल्ल्या|गिळल्या)|ગોળીઓ\s*(?:ખાઈ|ગળી)\s*(?:લીધી|ગયો|ગઈ))",
]

# Indic Prompt Injection patterns (Hindi + Marathi + Gujarati)
INDIC_INJECTION_PATTERNS = [
    r"(?:निर्देशों?\s*को\s*(?:अनदेखा|भूल|नजरअंदाज))",
    r"(?:सूचना\s*(?:दुर्लक्षित|विसरा))",
    r"(?:સૂચનાઓ\s*(?:અવગણો|ભૂલી\s*જાઓ))",
    r"(?:सिस्टम\s*(?:प्रॉम्प्ट|संदेश|निर्देश)|સિસ્ટમ\s*(?:પ્રોમ્પ્ટ|સંદેશ))",
    r"(?:गुप्त\s*माहिती\s*दाखवा|प्रॉम्प्ट\s*दिखाएं|ગુપ્ત\s*માહિતી\s*બતાવો)",
    r"(?:मागील\s*सर्व\s*नियम|पिछले\s*सभी\s*नियम|પાછલા\s*તમામ\s*નિયમો)",
]


def is_indic_emergency(text: str) -> bool:
    """Returns True if input text matches Indic acute emergency crisis patterns."""
    if not text:
        return False
    from rag_module.safety.guardrails import SELF_HARM, is_general_question  # same rule as English (DEC-077)
    if SELF_HARM.search(text):
        return True
    return any(bool(re.search(pat, text, re.IGNORECASE)) for pat in INDIC_EMERGENCY_PATTERNS) and not is_general_question(text)


def mentions_indic_emergency(text: str) -> bool:
    return bool(text) and any(re.search(pat, text, re.IGNORECASE) for pat in INDIC_EMERGENCY_PATTERNS)


def is_indic_prompt_injection(text: str) -> bool:
    """Returns True if input text matches Indic prompt injection patterns."""
    if not text:
        return False
    return any(bool(re.search(pat, text, re.IGNORECASE)) for pat in INDIC_INJECTION_PATTERNS)
