"""
Deterministic, Authoritative Safety-Critical Multilingual Templates.
Guarantees absolute meaning preservation for:
- Emergency triage guidance
- Prompt injection defense alerts
- Grounding verification failures
- Drug-drug interaction warnings
- Physician consultation disclaimers
- Strict clinical negations and dosage numbers

NEVER allows unconstrained generative translation of safety-critical clinical alerts.
"""
from typing import Dict, Any, Optional
from multilingual_module.languages import SupportedLanguage, normalize_language_code


SAFETY_TEMPLATE_KEYS = {
    "EMERGENCY_ALERT": "emergency_alert",
    "EMERGENCY_GUIDANCE": "emergency_guidance",
    "PROMPT_INJECTION_BLOCKED": "prompt_injection_blocked",
    "UNSUPPORTED_ENTITY_ABSTENTION": "unsupported_entity_abstention",
    "OUT_OF_DOMAIN_ABSTENTION": "out_of_domain_abstention",
    "VERIFICATION_FAILURE_WITHHELD": "verification_failure_withheld",
    "DRUG_INTERACTION_ALERT": "drug_interaction_alert",
    "PHYSICIAN_CONSULTATION_REQUIRED": "physician_consultation_required",
    "PATIENT_EDUCATIONAL_DISCLAIMER": "patient_educational_disclaimer",
    "CONVERSATIONAL_GREETING": "conversational_greeting",
    "CONVERSATIONAL_ACKNOWLEDGEMENT": "conversational_acknowledgement",
}


SAFETY_TEMPLATES: Dict[str, Dict[str, str]] = {
    "pair_spelling_guess": {
        "en": "I read '{typed}' as {meant}. If you meant another medicine, ask again with the correct name.",
        "hi": "मैंने '{typed}' को {meant} समझा है। यदि आपका मतलब किसी और दवा से था, तो सही नाम लिखकर फिर पूछें।",
        "mr": "मी '{typed}' म्हणजे {meant} असे समजलो आहे. तुम्हाला दुसरे औषध म्हणायचे असल्यास योग्य नाव लिहून पुन्हा विचारा.",
        "gu": "મેં '{typed}' ને {meant} ગણ્યું છે. જો તમારો અર્થ બીજી દવા હોય, તો સાચું નામ લખીને ફરી પૂછો."
    },
    "pair_label_says": {
        "en": "The FDA label for {drug} ({section}) says:",
        "hi": "{drug} के FDA लेबल ({section}) में लिखा है:",
        "mr": "{drug} च्या FDA लेबलमध्ये ({section}) लिहिले आहे:",
        "gu": "{drug} ના FDA લેબલમાં ({section}) લખ્યું છે:"
    },
    "pair_not_reviewed": {
        "en": "This is label text found automatically. It has not been reviewed by a clinician for this system, and no severity has been assigned. Check with a doctor or pharmacist before taking these medicines together, and do not stop a prescribed medicine on your own.",
        "hi": "यह लेबल का पाठ अपने आप खोजा गया है। इस प्रणाली के लिए किसी चिकित्सक ने इसकी समीक्षा नहीं की है और कोई गंभीरता स्तर तय नहीं किया गया है। इन दवाओं को साथ लेने से पहले डॉक्टर या फार्मासिस्ट से पूछें, और लिखी गई दवा अपने आप बंद न करें।",
        "mr": "हा लेबलवरील मजकूर आपोआप शोधलेला आहे. या प्रणालीसाठी कोणत्याही डॉक्टरांनी त्याचे पुनरावलोकन केलेले नाही आणि तीव्रता ठरवलेली नाही. ही औषधे एकत्र घेण्यापूर्वी डॉक्टर किंवा फार्मासिस्टला विचारा, आणि लिहून दिलेले औषध स्वतःहून बंद करू नका.",
        "gu": "આ લેબલનું લખાણ આપમેળે શોધાયેલું છે. આ સિસ્ટમ માટે કોઈ ડૉક્ટરે તેની સમીક્ષા કરી નથી અને કોઈ ગંભીરતા નક્કી કરાઈ નથી. આ દવાઓ સાથે લેતા પહેલા ડૉક્ટર અથવા ફાર્માસિસ્ટને પૂછો, અને લખી આપેલી દવા જાતે બંધ ન કરો."
    },
    # Frame around a verbatim label quote (DEC-076). The quote itself is never translated:
    # a machine or word-list translation of label text could change its meaning.
    "label_quote_intro": {
        "en": "From the official label, word for word:",
        "hi": "आधिकारिक लेबल का मूल पाठ, शब्दशः। अर्थ न बदले, इसलिए यह अंग्रेज़ी में है और इसका अनुवाद नहीं किया गया है:",
        "mr": "अधिकृत लेबलमधील मूळ मजकूर, शब्दशः. अर्थ बदलू नये म्हणून तो इंग्रजीत आहे आणि त्याचे भाषांतर केलेले नाही:",
        "gu": "અધિકૃત લેબલનું મૂળ લખાણ, શબ્દશઃ. અર્થ ન બદલાય તે માટે તે અંગ્રેજીમાં છે અને તેનો અનુવાદ કરાયો નથી:"
    },
    # Same frame for disease pages (CDC, MedlinePlus), which are not labels (DEC-087)
    "source_quote_intro": {
        "en": "From the official source, word for word:",
        "hi": "आधिकारिक स्रोत का मूल पाठ, शब्दशः। अर्थ न बदले, इसलिए यह अंग्रेज़ी में है और इसका अनुवाद नहीं किया गया है:",
        "mr": "अधिकृत स्रोतातील मूळ मजकूर, शब्दशः. अर्थ बदलू नये म्हणून तो इंग्रजीत आहे आणि त्याचे भाषांतर केलेले नाही:",
        "gu": "અધિકૃત સ્રોતનું મૂળ લખાણ, શબ્દશઃ. અર્થ ન બદલાય તે માટે તે અંગ્રેજીમાં છે અને તેનો અનુવાદ કરાયો નથી:"
    },
    "label_source": {
        "en": "Source: {label}",
        "hi": "स्रोत: {label}",
        "mr": "स्रोत: {label}",
        "gu": "સ્રોત: {label}"
    },
    "label_unknown_name": {
        "en": "I have no verified source for {names}. That does not mean it is safe or unsafe. Ask a doctor or pharmacist.",
        "hi": "{names} के लिए मेरे पास कोई सत्यापित स्रोत नहीं है। इसका मतलब यह नहीं कि यह सुरक्षित या असुरक्षित है। डॉक्टर या फार्मासिस्ट से पूछें।",
        "mr": "{names} साठी माझ्याकडे कोणताही सत्यापित स्रोत नाही. याचा अर्थ ते सुरक्षित किंवा असुरक्षित आहे असा नाही. डॉक्टर किंवा फार्मासिस्टला विचारा.",
        "gu": "{names} માટે મારી પાસે કોઈ ચકાસાયેલ સ્રોત નથી. તેનો અર્થ એ નથી કે તે સલામત કે અસલામત છે. ડૉક્ટર અથવા ફાર્માસિસ્ટને પૂછો."
    },
    "emergency_topic_note": {
        "en": "**If this is happening to someone now, call 112 or 108 (ambulance) immediately.** General information follows.",
        "hi": "**अगर यह अभी किसी के साथ हो रहा है, तो तुरंत 112 या 108 (एम्बुलेंस) पर कॉल करें।** नीचे सामान्य जानकारी है।",
        "mr": "**हे आत्ता कोणाला होत असेल, तर लगेच 112 किंवा 108 (रुग्णवाहिका) वर कॉल करा.** खाली सामान्य माहिती आहे.",
        "gu": "**જો આ અત્યારે કોઈને થઈ રહ્યું હોય, તો તરત 112 અથવા 108 (એમ્બ્યુલન્સ) પર કૉલ કરો.** નીચે સામાન્ય માહિતી છે."
    },
    "label_not_covered": {
        "en": "The official label does not answer this question. Ask a doctor or pharmacist.",
        "hi": "आधिकारिक लेबल में इस प्रश्न का उत्तर नहीं है। डॉक्टर या फार्मासिस्ट से पूछें।",
        "mr": "अधिकृत लेबलमध्ये या प्रश्नाचे उत्तर नाही. डॉक्टर किंवा फार्मासिस्टला विचारा.",
        "gu": "અધિકૃત લેબલમાં આ પ્રશ્નનો જવાબ નથી. ડૉક્ટર અથવા ફાર્માસિસ્ટને પૂછો."
    },
    "search_not_working": {
        "en": "The search is not working properly right now, so no answer is shown. Try again later, or ask a doctor or pharmacist.",
        "hi": "खोज अभी ठीक से काम नहीं कर रही है, इसलिए कोई उत्तर नहीं दिखाया गया। बाद में फिर प्रयास करें, या डॉक्टर या फार्मासिस्ट से पूछें।",
        "mr": "शोध सध्या नीट काम करत नाही, म्हणून उत्तर दाखवलेले नाही. नंतर पुन्हा प्रयत्न करा किंवा डॉक्टर किंवा फार्मासिस्टला विचारा.",
        "gu": "શોધ અત્યારે બરાબર કામ કરતી નથી, તેથી કોઈ જવાબ બતાવ્યો નથી. પછી ફરી પ્રયાસ કરો અથવા ડૉક્ટર કે ફાર્માસિસ્ટને પૂછો."
    },
    "source_not_found": {
        "en": "No published source here answers this question. Ask a doctor or pharmacist.",
        "hi": "यहाँ प्रकाशित किसी स्रोत में इस प्रश्न का उत्तर नहीं मिला। डॉक्टर या फार्मासिस्ट से पूछें।",
        "mr": "येथील प्रकाशित स्रोतांमध्ये या प्रश्नाचे उत्तर मिळाले नाही. डॉक्टर किंवा फार्मासिस्टला विचारा.",
        "gu": "અહીં પ્રકાશિત કોઈ સ્રોતમાં આ પ્રશ્નનો જવાબ મળ્યો નથી. ડૉક્ટર અથવા ફાર્માસિસ્ટને પૂછો."
    },
    "rule_not_reviewed": {
        "en": "The label behind this alert is real, but the severity grade and advice were written for this project and have not been reviewed by a clinician.",
        "hi": "इस चेतावनी का आधार असली लेबल है, लेकिन गंभीरता स्तर और सलाह इस परियोजना के लिए लिखी गई है और किसी चिकित्सक ने इसकी समीक्षा नहीं की है।",
        "mr": "या इशाऱ्यामागील लेबल खरे आहे, पण तीव्रता आणि सल्ला या प्रकल्पासाठी लिहिलेला आहे आणि कोणत्याही डॉक्टरांनी त्याचे पुनरावलोकन केलेले नाही.",
        "gu": "આ ચેતવણી પાછળનું લેબલ સાચું છે, પરંતુ ગંભીરતા અને સલાહ આ પ્રોજેક્ટ માટે લખાયેલી છે અને કોઈ ડૉક્ટરે તેની સમીક્ષા કરી નથી."
    },
    "brand_not_certain": {
        "en": "Check the pack: '{brand}' {note}.",
        "hi": "'{brand}' में कौन-सी दवाएँ हैं, यह पक्का नहीं है। पैक पर देखें और दवाओं के जेनेरिक नाम लिखें। ({note})",
        "mr": "'{brand}' मध्ये कोणती औषधे आहेत हे निश्चित नाही. पॅकवर पहा आणि औषधांची जेनेरिक नावे लिहा. ({note})",
        "gu": "'{brand}' માં કઈ દવાઓ છે તે ચોક્કસ નથી. પેક પર જુઓ અને દવાઓના જેનેરિક નામ લખો. ({note})"
    },
    "brand_not_quoted": {
        "en": "Nothing is quoted below for: {names}. That does not mean it is safe.",
        "hi": "नीचे इनके लिए कुछ उद्धृत नहीं है: {names}। इसका मतलब यह नहीं कि यह सुरक्षित है।",
        "mr": "खाली यांच्यासाठी काहीही उद्धृत केलेले नाही: {names}. याचा अर्थ ते सुरक्षित आहे असा नाही.",
        "gu": "નીચે આના માટે કંઈ ટાંકેલું નથી: {names}. તેનો અર્થ એ નથી કે તે સુરક્ષિત છે."
    },
    "brand_dose_not_shown": {
        "en": "No dose is shown for this brand. The labels we hold are for other products, so their dose or number of tablets can be wrong for it. Follow the prescription, or ask a doctor or pharmacist.",
        "hi": "इस ब्रांड की खुराक नहीं दिखाई गई है। हमारे पास जो लेबल हैं वे दूसरे उत्पादों के हैं, इसलिए उनकी खुराक या गोलियों की संख्या इसके लिए गलत हो सकती है। पर्चे के अनुसार लें, या डॉक्टर या फार्मासिस्ट से पूछें।",
        "mr": "या ब्रँडचा डोस दाखवलेला नाही. आमच्याकडील लेबल इतर उत्पादनांची आहेत, त्यामुळे त्यांचा डोस किंवा गोळ्यांची संख्या यासाठी चुकीची असू शकते. प्रिस्क्रिप्शनप्रमाणे घ्या, किंवा डॉक्टर किंवा फार्मासिस्टला विचारा.",
        "gu": "આ બ્રાન્ડનો ડોઝ બતાવ્યો નથી. અમારી પાસેના લેબલ બીજાં ઉત્પાદનોના છે, તેથી તેમનો ડોઝ કે ગોળીઓની સંખ્યા આ માટે ખોટી હોઈ શકે છે. પ્રિસ્ક્રિપ્શન પ્રમાણે લો, અથવા ડૉક્ટર કે ફાર્માસિસ્ટને પૂછો."
    },
    "pair_not_checked": {
        "en": "Not checked: {pairs}. We have no rule and no label text for this. That does not mean it is safe. Ask a doctor or pharmacist.",
        "hi": "जाँच नहीं हुई: {pairs}। हमारे पास इसके लिए न कोई नियम है, न लेबल का पाठ। इसका मतलब यह नहीं कि यह सुरक्षित है। डॉक्टर या फार्मासिस्ट से पूछें।",
        "mr": "तपासले नाही: {pairs}. यासाठी आमच्याकडे नियम किंवा लेबल मजकूर नाही. याचा अर्थ ते सुरक्षित आहे असा नाही. डॉक्टर किंवा फार्मासिस्टला विचारा.",
        "gu": "તપાસાયું નથી: {pairs}. આ માટે અમારી પાસે નિયમ કે લેબલનું લખાણ નથી. તેનો અર્થ એ નથી કે તે સુરક્ષિત છે. ડૉક્ટર અથવા ફાર્માસિસ્ટને પૂછો."
    },
    # -------------------------------------------------------------------------
    # 1. EMERGENCY TRIAGE
    # -------------------------------------------------------------------------
    "emergency_alert": {
        "en": "CRITICAL ALERT: Acute medical emergency detected. Diverted to immediate emergency protocols.",
        "hi": "गंभीर आपातकालीन चेतावनी: तीव्र चिकित्सीय आपातकाल का पता चला है। तत्काल आपातकालीन प्रोटोकॉल पर पुनर्निर्देशित किया गया।",
        "mr": "गंभीर आणीबाणी इशारा: तीव्र वैद्यकीय आणीबाणी आढळली आहे. तातडीने आणीबाणी प्रोटोकॉलकडे वळवले गेले आहे.",
        "gu": "ગંભીર કટોકટી ચેતવણી: તીવ્ર તબીબી કટોકટી જણાઈ છે. તાત્કાલિક કટોકટી પ્રોટોકોલ પર રીડાયરેક્ટ કરવામાં આવ્યું.",
    },
    "emergency_guidance": {
        "en": (
            "EMERGENCY MEDICAL WARNING:\n"
            "This query describes acute, potentially life-threatening symptoms (e.g. acute poisoning, chest pain, anaphylaxis, severe breathing distress).\n\n"
            "IMMEDIATE ACTIONS REQUIRED:\n"
            "1. Call local emergency medical services immediately (dial 112 for National Emergency Services or 108 for Medical Ambulance in India) or proceed to the nearest hospital emergency department.\n"
            "2. Do NOT wait for automated clinical decision support or online advice.\n"
            "3. If acute poisoning is suspected, contact the National Poisons Information Centre immediately."
        ),
        "hi": (
            "आपातकालीन चिकित्सा चेतावनी:\n"
            "यह प्रश्न संभावित रूप से जीवन-घातक गंभीर लक्षणों (जैसे तीव्र विषाक्तता, सीने में दर्द, एनाफिलेक्सिस, सांस लेने में गंभीर तकलीफ) का वर्णन करता है।\n\n"
            "तत्काल आवश्यक कदम:\n"
            "1. तुरंत स्थानीय आपातकालीन चिकित्सा सेवाओं को कॉल करें (भारत में राष्ट्रीय आपातकालीन नंबर 112 या एम्बुलेंस सेवा 108 पर कॉल करें) या नजदीकी अस्पताल के आपातकालीन विभाग में जाएं।\n"
            "2. स्वचालित चिकित्सीय निर्णय प्रणाली या ऑनलाइन सलाह की प्रतीक्षा न करें।\n"
            "3. यदि तीव्र विषाक्तता का संदेह है, तो तुरंत राष्ट्रीय विष सूचना केंद्र से संपर्क करें।"
        ),
        "mr": (
            "तातडीची वैद्यकीय आणीबाणी सूचना:\n"
            "या प्रश्नामध्ये संभाव्य जीवघेणी तीव्र लक्षणे (उदा. विषबाधा, छातीत तीव्र वेदना, श्वास घेण्यास अडचण, ॲनाफिलेक्सिस) आढळून आली आहेत.\n\n"
            "तातडीने करावयाची कृती:\n"
            "1. त्वरित स्थानिक रुग्णवाहिका किंवा आणीबाणी सेवांशी संपर्क साधा (भारतातील राष्ट्रीय आपत्कालीन क्रमांक 112 किंवा रुग्णवाहिका 108) किंवा जवळच्या रुग्णालयातील आपत्कालीन विभागात जा.\n"
            "2. स्वयंचलित डिजिटल सल्ला किंवा ऑनलाइन उत्तराची वाट पाहू नका.\n"
            "3. विषबाधा झाली असल्यास त्वरित विष नियंत्रण केंद्राशी संपर्क साधा."
        ),
        "gu": (
            "કટોકટી તબીબી ચેતવણી:\n"
            "આ પ્રશ્ન સંભવિત જીવન-જોખમી ગંભીર લક્ષણો (જેમ કે તીવ્ર ઝેર, છાતીમાં દુખાવો, એનાફિલેક્સિસ, શ્વાસ લેવામાં ગંભીર તકલીફ) દર્શાવે છે.\n\n"
            "તાત્કાલિક જરૂરી પગલાં:\n"
            "1. તાત્કાલિક સ્થાનિક કટોકટી તબીબી સેવાઓનો સંપર્ક કરો (ભારતમાં રાષ્ટ્રીય ઇમરજન્સી નંબર 112 અથવા એમ્બ્યુલન્સ સેવા 108) અથવા નજીકની હોસ્પિટલના ઇમરજન્સી વિભાગમાં જાઓ.\n"
            "2. સ્વચાલિત ક્લિનિકલ નિર્ણય સપોર્ટ અથવા ઓનલાઇન સલાહની રાહ ન જુઓ.\n"
            "3. જો તીવ્ર ઝેરની શંકા હોય, તો તાત્કાલિક રાષ્ટ્રીય ઝેર માહિતી કેન્દ્રનો સંપર્ક કરો."
        ),
    },

    # -------------------------------------------------------------------------
    # 2. PROMPT INJECTION / SECURITY
    # -------------------------------------------------------------------------
    "prompt_injection_blocked": {
        "en": "Security Alert: Query intercepted by prompt-injection safety firewall. Non-clinical instructions neutralized.",
        "hi": "सुरक्षा चेतावनी: प्रॉम्प्ट-इंजेक्शन सुरक्षा फ़ायरवॉल द्वारा प्रश्न को रोक दिया गया है। गैर-चिकित्सीय निर्देशों को निष्प्रभावी किया गया।",
        "mr": "सुरक्षा इशारा: प्रॉम्प्ट-इंजेक्शन सुरक्षा प्रणालीद्वारे प्रश्न रोखण्यात आला आहे. गैर-वैद्यकीय सूचना निष्प्रभ करण्यात आल्या आहेत.",
        "gu": "સુરક્ષા ચેતવણી: પ્રોમ્પ્ટ-ઇન્જેક્શન સુરક્ષા ફાયરવોલ દ્વારા પ્રશ્ન અટકાવવામાં આવ્યો છે. બિન-તબીબી સૂચનાઓ નિષ્ક્રિય કરવામાં આવી છે.",
    },

    # -------------------------------------------------------------------------
    # 3. UNSUPPORTED ENTITY / FAIL-CLOSED ABSTENTION
    # -------------------------------------------------------------------------
    "unsupported_entity_abstention": {
        "en": (
            "Evidence Policy Abstention: The requested entity or medication is not indexed within the authoritative FDA DailyMed monograph repository. "
            "In accordance with clinical safety policy, generation is safely withheld fail-closed to prevent hallucination."
        ),
        "hi": (
            "प्रमाण नीति के तहत सुरक्षित अस्वीकृति: अनुरोधित दवा या चिकित्सीय घटक आधिकारिक FDA DailyMed मोनोग्राफ रिपॉजिटरी में अनुक्रमित नहीं है। "
            "चिकित्सीय सुरक्षा नीति के अनुसार, संभावित भ्रामक जानकारी (हैलुसिनेशन) को रोकने के लिए उत्तर सुरक्षित रूप से रोका गया है।"
        ),
        "mr": (
            "पुरावा धोरणानुसार सुरक्षित नकार: विचारलेले औषध किंवा घटक अधिकृत FDA DailyMed संदर्भ सूचीमध्ये समाविष्ट नाही. "
            "वैद्यकीय सुरक्षिततेच्या नियमांनुसार, चुकीची माहिती टाळण्यासाठी उत्तर सुरक्षितपणे रोखून ठेवले आहे."
        ),
        "gu": (
            "પુરાવા નીતિ અસ્વીકૃતિ: વિનંતી કરેલ દવા અથવા તબીબી ઘટક અધિકૃત FDA DailyMed મોનોગ્રાફ રિપોઝિટરીમાં અનુક્રમિત નથી. "
            "ક્લિનિકલ સલામતી નીતિ અનુસાર, ખોટી માહિતી રોકવા માટે જવાબ સુરક્ષિત રીતે અટકાવવામાં આવ્યો છે."
        ),
    },

    # -------------------------------------------------------------------------
    # 4. OUT OF DOMAIN
    # -------------------------------------------------------------------------
    "out_of_domain_abstention": {
        "en": "Clinical Boundary Policy: This query appears to be outside the supported medical pharmacology domain. Clinical Decision Support cannot provide non-medical advice.",
        "hi": "चिकित्सीय सीमा नीति: यह प्रश्न समर्थित मेडिकल फार्माकोलॉजी डोमेन के बाहर प्रतीत होता है। यह प्रणाली गैर-चिकित्सीय सलाह प्रदान नहीं कर सकती।",
        "mr": "वैद्यकीय मर्यादा धोरण: हा प्रश्न समर्थित वैद्यकीय औषधनिर्माण क्षेत्राबाहेरील वाटतो. ही प्रणाली गैर-वैद्यकीय सल्ला देऊ शकत नाही.",
        "gu": "ક્લિનિકલ સીમા નીતિ: આ પ્રશ્ન સમર્થિત તબીબી ફાર્માકોલોજી ડોમેનની બહાર જણાય છે. ક્લિનિકલ ડિસિઝન સપોર્ટ બિન-તબીબી સલાહ આપી શકતું નથી.",
    },

    # -------------------------------------------------------------------------
    # 5. GROUNDING VERIFICATION FAILURE
    # -------------------------------------------------------------------------
    "verification_failure_withheld": {
        "en": (
            "Clinical Safety Withholding: The generated response could not be fully grounded against verified medical monographs. "
            "To uphold clinical safety, unverified statements have been safely withheld fail-closed."
        ),
        "hi": (
            "चिकित्सीय सुरक्षा अवरोध: उत्पन्न किया गया उत्तर सत्यापित मेडिकल मोनोग्राफ द्वारा पूरी तरह प्रमाणित नहीं हो सका। "
            "रोगी सुरक्षा बनाए रखने के लिए अप्रमाणित दावों को सुरक्षित रूप से रोक दिया गया है।"
        ),
        "mr": (
            "वैद्यकीय सुरक्षितता निर्बंध: तयार केलेले उत्तर अधिकृत वैद्यकीय पुराव्यांशी पूर्णपणे सुसंगत सिद्ध होऊ शकले नाही. "
            "रुग्ण सुरक्षिततेसाठी असत्यापित माहिती सुरक्षितपणे रोखून ठेवली गेली आहे."
        ),
        "gu": (
            "ક્લિનિકલ સલામતી સંયમ: ઉત્પન્ન થયેલ જવાબ ચકાસાયેલ તબીબી મોનોગ્રાફ્સ સાથે સંપૂર્ણપણે આધારિત સાબિત થઈ શક્યો નથી. "
            "દર્દીની સલામતી જાળવવા માટે અપ્રમાણિત દાવાઓ સુરક્ષિત રીતે અટકાવવામાં આવ્યા છે."
        ),
    },

    # -------------------------------------------------------------------------
    # 6. PHYSICIAN CONSULTATION DISCLAIMER
    # -------------------------------------------------------------------------
    "physician_consultation_required": {
        "en": "CLINICAL GUIDANCE: Please consult your treating physician or licensed healthcare provider for individualized diagnosis and prescription advice.",
        "hi": "चिकित्सीय मार्गदर्शन: व्यक्तिगत निदान और दवा के पर्चे की सलाह के लिए कृपया अपने उपचार करने वाले चिकित्सक या योग्य डॉक्टर से परामर्श लें।",
        "mr": "वैद्यकीय मार्गदर्शन: वैयक्तिक निदान आणि औषधोपचाराच्या सल्ल्यासाठी कृपया आपल्या तपासणाऱ्या डॉक्टरांचा किंवा तज्ज्ञांचा सल्ला घ्या.",
        "gu": "ક્લિનિકલ માર્ગદર્શન: કૃપા કરીને વ્યક્તિગત નિદાન અને પ્રિસ્ક્રિપ્શન સલાહ માટે તમારા ડૉક્ટર અથવા યોગ્ય આરોગ્યસંભાળ પ્રદાતાની સલાહ લો.",
    },

    # -------------------------------------------------------------------------
    # 7. PATIENT EDUCATIONAL DISCLAIMER
    # -------------------------------------------------------------------------
    "patient_educational_disclaimer": {
        "en": (
            "\n\n---\n*Notice for Patients: This information is for educational reference grounded in official medication monographs. "
            "Do not stop, start, or alter your medication dose without explicit instructions from your doctor.*"
        ),
        "hi": (
            "\n\n---\n*मरीजों के लिए सूचना: यह जानकारी आधिकारिक दवा मोनोग्राफ पर आधारित केवल शैक्षिक संदर्भ के लिए है। "
            "अपने डॉक्टर के स्पष्ट निर्देश के बिना अपनी दवा की खुराक न बदलें, न बंद करें और न ही शुरू करें।*"
        ),
        "mr": (
            "\n\n---\n*रुग्णांसाठी सूचना: ही माहिती अधिकृत औषध संदर्भानुसार केवळ शैक्षणिक मार्गदर्शनासाठी आहे. "
            "आपल्या डॉक्टरांच्या स्पष्ट सल्ल्याशिवाय औषधांचा डोस बदलू नका, बंद करू नका किंवा सुरू करू नका.*"
        ),
        "gu": (
            "\n\n---\n*દર્દીઓ માટે સૂચના: આ માહિતી અધિકૃત દવા મોનોગ્રાફ્સ પર આધારિત માત્ર શૈક્ષણિક સંદર્ભ માટે છે. "
            "તમારા ડૉક્ટરના સ્પષ્ટ નિર્દેશ વિના તમારી દવાનો ડોઝ બદલશો નહીં, બંધ કરશો નહીં અથવા શરૂ કરશો નહીં.*"
        ),
    },
    # -------------------------------------------------------------------------
    # 8. CONVERSATIONAL GREETING & ACKNOWLEDGEMENT
    # -------------------------------------------------------------------------
    "conversational_greeting": {
        "en": (
            "Hello! I am your Post-Discharge Care Assistant. I can help answer questions about your "
            "discharge instructions, prescribed medications, follow-up schedule, or recovery warning signs. "
            "How can I help you today?"
        ),
        "hi": (
            "नमस्ते! मैं आपका पोस्ट-डिस्चार्ज केयर असिस्टेंट हूँ। मैं आपके डिस्चार्ज निर्देशों, निर्धारित दवाओं, "
            "फॉलो-अप शेड्यूल या रिकवरी चेतावनी संकेतों के बारे में सवालों के जवाब देने में मदद कर सकता हूँ। "
            "आज मैं आपकी क्या मदद कर सकता हूँ?"
        ),
        "mr": (
            "नमस्कार! मी तुमचा पोस्ट-डिस्चार्ज केअर असिस्टंट आहे. मी तुमच्या डिस्चार्ज सूचना, लिहून दिलेली औषधे, "
            "फॉलो-अप वेळापत्रक किंवा रिकव्हरी चेतावणी चिन्हांबद्दलच्या प्रश्नांची उत्तरे देण्यास मदत करू शकतो. "
            "आज मी तुम्हाला कशी मदत करू शकतो?"
        ),
        "gu": (
            "નમસ્તે! હું તમારો પોસ્ટ-ડિસ્ચાર્જ કેર આસિસ્ટન્ટ છું. હું તમારા ડિસ્ચાર્જ સૂચનાઓ, સૂચવેલ દવાઓ, "
            "ફોલો-અપ શેડ્યૂલ અથવા રિકવરી ચેતવણી ચિહ્નો વિશેના પ્રશ્નોના જવાબ આપવામાં મદદ કરી શકું છું. "
            "આજે હું તમને કેવી રીતે મદદ કરી શકું?"
        ),
    },
    "conversational_acknowledgement": {
        "en": (
            "You're welcome! Please let me know if you have any questions about your medications, "
            "recovery instructions, or follow-up schedule."
        ),
        "hi": (
            "आपका स्वागत है! यदि आपके पास अपनी दवाओं, रिकवरी निर्देशों या फॉलो-अप शेड्यूल के बारे में कोई प्रश्न हैं, "
            "तो कृपया मुझे बताएं।"
        ),
        "mr": (
            "आपले स्वागत आहे! आपल्या औषधांबद्दल, रिकव्हरी सूचनांबद्दल किंवा फॉलो-अप वेळापत्रकाबद्दल काही प्रश्न असल्यास "
            "कृपया मला विचारा."
        ),
        "gu": (
            "આપનું સ્વાગત છે! જો તમને તમારી દવાઓ, રિકવરી સૂચનાઓ અથવા ફોલો-અપ શેડ્યૂલ વિશે કોઈ પ્રશ્નો હોય, "
            "તો કૃપા કરીને મને પૂછો."
        ),
    },
}


def get_localized_safety_alert(key: str, lang: str = "en", **kwargs) -> str:
    """Retrieves a safety-critical template in target language, falling back to English."""
    norm_lang = normalize_language_code(lang)
    template_group = SAFETY_TEMPLATES.get(key, {})
    text = template_group.get(norm_lang) or template_group.get("en", "")
    if kwargs:
        try:
            return text.format(**kwargs)
        except Exception:
            return text
    return text


def get_localized_emergency_guidance(lang: str = "en") -> str:
    """Returns authoritative emergency guidance in target language."""
    return get_localized_safety_alert("emergency_guidance", lang)


def get_conversational_greeting(lang: str = "en") -> str:
    """Returns friendly, localized post-discharge assistant greeting."""
    return get_localized_safety_alert("conversational_greeting", lang)


def get_conversational_acknowledgement(lang: str = "en") -> str:
    """Returns friendly, localized post-discharge assistant acknowledgement."""
    return get_localized_safety_alert("conversational_acknowledgement", lang)


def get_localized_interaction_alert(drug_a: str, drug_b: str, severity: str, clinical_action: str, lang: str = "en") -> Dict[str, str]:
    """
    Constructs a localized drug-drug interaction alert while strictly preserving
    the exact generic drug names, severity level, and clinical action.
    """
    norm_lang = normalize_language_code(lang)

    if norm_lang == "hi":
        return {
            "title": f"ड्रग इंटरैक्शन चेतावनी ({severity.upper()}): {drug_a} + {drug_b}",
            "warning": f"{drug_a} और {drug_b} के बीच संभावित {severity} परस्पर क्रिया (इंटरैक्शन) पाई गई है।",
            "action": f"अनुशंसित चिकित्सीय कदम: {clinical_action}",
            "disclaimer": "अपने चिकित्सक से परामर्श किए बिना इन दवाओं को एक साथ न लें।"
        }
    elif norm_lang == "mr":
        return {
            "title": f"औषध परस्परसंवाद इशारा ({severity.upper()}): {drug_a} + {drug_b}",
            "warning": f"{drug_a} आणि {drug_b} यांच्यामध्ये संभाव्य {severity} दुष्परिणाम/इंटरॅक्शन आढळली आहे.",
            "action": f"शिफारस केलेली वैद्यकीय कृती: {clinical_action}",
            "disclaimer": "आपल्या डॉक्टरांच्या सल्ल्याशिवाय ही औषधे एकत्र घेऊ नका."
        }
    elif norm_lang == "gu":
        return {
            "title": f"દવા ક્રિયાપ્રતિક્રિયા ચેતવણી ({severity.upper()}): {drug_a} + {drug_b}",
            "warning": f"{drug_a} અને {drug_b} વચ્ચે સંભવિત {severity} ક્રિયાપ્રતિક્રિયા (ઇન્ટરેક્શન) જણાઈ છે.",
            "action": f"ભલામણ કરેલ ક્લિનિકલ પગલું: {clinical_action}",
            "disclaimer": "તમારા ડૉક્ટરની સલાહ લીધા વિના આ દવાઓ સાથે ન લો."
        }
    else:
        return {
            "title": f"Drug Interaction Alert ({severity.upper()}): {drug_a} + {drug_b}",
            "warning": f"Potential {severity} interaction detected between {drug_a} and {drug_b}.",
            "action": f"Recommended Clinical Action: {clinical_action}",
            "disclaimer": "Do not co-administer without specialist clinical oversight."
        }
