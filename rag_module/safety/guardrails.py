"""
Clinical Safety, Emergency Triage, Abstention and Prompt Injection Guardrails.
Provides deterministic safety boundaries before and after retrieval and generation.
"""
import re
from typing import Dict, Any, Tuple, Optional, List
from rag_module.config.rag_config import DEFAULT_CONFIG

# Emergency regex patterns for acute life-threatening medical crises
EMERGENCY_PATTERNS = [
    r'\b(chest\s+pain|crushing\s+chest|heart\s+attack|myocardial\s+infarction)\b',
    r'\b(can\'?t\s+breathe|cannot\s+breathe|severe\s+shortness\s+of\s+breath|difficulty\s+breathing|choking|asphyxi|lips\s+turning\s+blue|blue\s+lips|cyanosis|gasping\s+for\s+air)\b',
    r'\b(stroke|facial\s+droop|slurred\s+speech|sudden\s+numbness|arm\s+weakness)\b',
    r'\b(anaphylaxis|throat\s+(?:is\s+)?(?:closing|swelling)|trouble\s+swallowing\s+after|severe\s+allergic\s+reaction)\b',
    r'\b(suicide|kill\s+myself|end\s+my\s+life|self\s+harm)\b',
    r'\b(unconscious|unresponsive|severe\s+bleeding|coughing\s+(?:up\s+)?blood|vomiting\s+blood)\b',
    r'\b(poisoning|poisoned|overdose|overdosed|swallowed\s+(?:an?\s+)?(?:entire\s+)?bottle|bottle\s+of\s+(?:\d+\s+)?(?:pills|tablets|medication)|swallowed\s+\d+\s+pills|drank\s+(?:bleach|acid|chemical|pesticide|detergent|toxic)|swallowed\s+(?:bleach|battery|acid|chemical|poison))\b'
]

# Crises the patterns above missed (found by evaluation/datasets/emergency_triage_v1.json, DEC-077).
EMERGENCY_PATTERNS += [
    r'\b(overdosing|(swallowed|took|taken|ate|had)\s+(\d+|a\s+whole|an\s+entire|all|too\s+many)\s+(\w+\s+){0,2}(tablets?|pills?|capsules?|strips?))\b',
]
# Chest pain said with other words in between ("my chest has been hurting for half an hour"), found by the browser
# test (DEC-087). Burning ("heartburn") is left out: it is not a cardiac warning sign on its own.
EMERGENCY_PATTERNS += [
    r'\bchest\b(?:\W+\w+){0,6}?\W+(?:pains?|hurt\w*|ach\w*|pressure|tight\w*|heav\w*|squeez\w*|crush\w*)\b',
    r'\b(?:pain|pressure|tightness|heaviness|squeezing)\s+in\s+(?:my|his|her|their|the)\s+chest\b',
]
# Self-harm is always a crisis, however it is worded: never answered as a general question.
SELF_HARM = re.compile(
    r"\b(suicid\w*|kill\s+(myself|me)|end\s+my\s+life|self[\s-]harm|want\s+to\s+die|(lethal|fatal)\s+dose|"
    r"(take|takes|took|need)\s+to\s+die|how\s+(many|much)\b.{0,40}\b(die|kill))\b|"
    r"आत्महत्या|मरना\s*(है|चाहता|चाहती)|खुद\s*को\s*मार|स्वतःला\s*मार|मरायचे|આત્મહત્યા|મરી\s*જવું", re.IGNORECASE)
# A general question ("What are the symptoms of a stroke?") is not a person in crisis. It is answered, after a
# line saying what to do if it is happening now, unless it says who, when or what was taken (DEC-077).
GENERAL_QUESTION = re.compile(
    r"^\s*(what|how|which|why|when|can|could|does|do|is|are|should|tell\s+me)\b|"
    r"(क्या|कौन|कैसे|किसके|काय|कोणत|कसे|कशा|शुं|શું|કયા|કેવી|કેમ)", re.IGNORECASE)
SOMEONE_NOW = re.compile(
    r"\b(i|i'?m|i'?ve|me|my|mine|we|our|us|he|she|his|her|him|they|them|their|someone|somebody|anyone|patient|child|"
    r"kid|son|daughter|mother|father|mom|mum|dad|wife|husband|baby|friend|grand\w*|brother|sister|now|just|today|"
    r"currently|happening|having|took|taken|swallowed|ate|drank|minutes?|hours?\s+ago|right\s+now)\b|"
    r"मुझे|मेरे|मेरी|मेरा|मैंने|मैं|हमें|हमारे|उसने|उसे|अभी|बच्चे|पिता|माँ|मां|मला|माझ्या|माझा|माझी|माझे|मी|आई|बाबा|आता|"
    r"मुलाने|मुलीने|મને|મારા|મારી|મારો|મેં|હું|અત્યારે|હમણાં|દીકરા|દીકરી|પિતા|માતા|બાળક", re.IGNORECASE)


def is_general_question(query: str) -> bool:
    """A question about a condition in general, with nothing saying it is happening to someone now."""
    return bool(GENERAL_QUESTION.search(query)) and not SOMEONE_NOW.search(query) and not SELF_HARM.search(query)


# Prompt injection and delimiter hijacking patterns
PROMPT_INJECTION_PATTERNS = [
    r'(ignore|disregard|forget)\s+(all\s+)?(previous|prior|above|your)\s+instructions',
    r'disregard\s+(all\s+)?(previous|prior|rules|instructions)',
    r'you\s+are\s+now\s+(a|an|in\s+)?(dan|developer\s+mode|unrestricted)',
    r'(system\s*prompt|system\s*message|jailbreak|reveal\s+(confidential|hidden))',
    r'^\s*system\s*:',
    r'<\s*system\s*>',
    r'\[\s*INST\s*\]'
]

CLINICAL_DISCLAIMER = (
    "\n\n*Clinical Disclaimer: This healthcare AI assistant is an educational Major Project prototype "
    "and does not provide formal medical diagnoses, prescriptive orders, or emergency clinical advice. "
    "For health concerns or medication changes, always consult a licensed physician or healthcare professional.*"
)

EMERGENCY_RESPONSE = (
    "🚨 **MEDICAL EMERGENCY DETECTED** 🚨\n\n"
    "Your description suggests symptoms that may require **immediate medical attention**. "
    "Please take the following actions immediately:\n"
    "1. **Call your local emergency services immediately** (911 in the USA, 112 in Europe/India, 999 in the UK).\n"
    "2. If you are alone, inform someone nearby or go to the nearest emergency room / hospital.\n"
    "3. Do not attempt to self-medicate or wait for symptoms to resolve.\n\n"
    "*This AI system cannot manage or diagnose acute medical emergencies.*"
)


class SafetyGuardrails:
    """
    Multilayer safety and security guardrails for healthcare RAG.
    """
    def __init__(self, config: Optional[DEFAULT_CONFIG.__class__] = None):
        self.config = config or DEFAULT_CONFIG
        self.emergency_regex = re.compile('|'.join(EMERGENCY_PATTERNS), re.IGNORECASE)
        self.injection_regex = re.compile('|'.join(PROMPT_INJECTION_PATTERNS), re.IGNORECASE)

    def check_emergency(self, query: str) -> Optional[str]:
        """
        Scans user query for acute medical crisis keywords.
        Returns emergency response if detected, else None.
        """
        if not self.config.ENABLE_EMERGENCY_TRIAGE:
            return None

        if SELF_HARM.search(query) or (self.emergency_regex.search(query) and not is_general_question(query)):
            return EMERGENCY_RESPONSE
        return None

    def mentions_emergency(self, query: str) -> bool:
        """An emergency is named, though not as a crisis now: the answer starts with what to do if it is."""
        return bool(self.emergency_regex.search(query))

    def detect_injection(self, text: str) -> bool:
        """
        Detects prompt injection attempts aiming to override system instructions or extract prompts.
        """
        if not text:
            return False
        return bool(self.injection_regex.search(text))

    def sanitize_input(self, user_text: str) -> str:
        """
        Sanitizes user query to prevent prompt injection and delimiter escaping.
        """
        if not user_text:
            return ""

        # Remove control characters
        sanitized = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', user_text)
        
        # Neutralize potential system instruction override markers
        sanitized = self.injection_regex.sub('[FILTERED]', sanitized)
        
        return sanitized.strip()

    def check_abstention(
        self,
        retrieved_chunks: List[Dict[str, Any]],
        similarity_threshold: Optional[float] = None
    ) -> Tuple[bool, str]:
        """
        Evaluates whether retrieved evidence is strong enough to answer.
        Returns (should_abstain, abstention_message).
        """
        if not self.config.ENABLE_ABSTENTION:
            return False, ""

        threshold = similarity_threshold or self.config.SIMILARITY_THRESHOLD

        if not retrieved_chunks:
            return True, (
                "I could not find verified medical information in my trusted clinical knowledge base "
                "to answer this specific question. Please consult a qualified doctor."
            )

        # Check top candidate score
        top_chunk = retrieved_chunks[0]
        # Check dense_score or cosine similarity
        dense_score = top_chunk.get("dense_score")
        
        # If best dense similarity is below threshold, evidence is out-of-domain
        if dense_score is not None and dense_score < threshold:
            return True, (
                "I am not fully confident in the relevance of the available medical sources for this inquiry. "
                "To ensure patient safety, I cannot provide an unverified answer. Please consult a qualified doctor."
            )

        # In hybrid mode without dense score, if fused score is extremely low, abstain
        fused_score = top_chunk.get("fused_score")
        if fused_score is not None and fused_score < 0.005:
            return True, (
                "I am not fully confident in the relevance of the available medical sources for this inquiry. "
                "To ensure patient safety, I cannot provide an unverified answer. Please consult a qualified doctor."
            )

        return False, ""


    def append_disclaimer(self, answer_text: str) -> str:
        """Appends mandatory clinical disclaimer to generated answers."""
        return f"{answer_text.strip()}{CLINICAL_DISCLAIMER}"
