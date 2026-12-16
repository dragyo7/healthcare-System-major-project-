import ast

orchestrator_path = "cds_module/orchestrator.py"
with open(orchestrator_path, "r", encoding="utf-8") as f:
    code = f.read()

# Define the clean, robust implementation of _resolve_discharge_care_query
new_method = '''    def _resolve_discharge_care_query(
        self,
        query_text: str,
        patient_context: PatientContext,
        effective_lang: str,
        detected_lang: str,
        canon_info: Dict[str, Any],
        detected_interactions: List[DrugInteractionAlert],
        safety_alerts: List[str]
    ) -> Optional[CDSEvaluateResponse]:
        """
        Directly grounds patient post-discharge care questions in their authorized clinical records:
        1. Medication timing and administration schedule (no guessing or inventing timing)
        2. Recovery warning signs & emergency escalation (no fabricated specific symptoms)
        3. Follow-up appointments and lab test schedules (no fabricated clinics or lab orders)
        4. General discharge summary & care plan explanation (missing fields stated as Not documented)
        5. Drug interaction questions with active medications (educational guidance, ungrounded)
        6. Wound care and dietary directives (honest disclosure when unrecorded, no generic templates)
        """
        # Resolve discharge record provenance strictly
        has_discharge = False
        discharge_instructions = ""
        warning_signs = ""
        follow_up_instructions = ""
        follow_up_date = ""
        discharge_diagnosis = ""

        dr = getattr(patient_context, "discharge_record", None)
        if dr is not None:
            has_discharge = getattr(dr, "has_discharge", True)
            discharge_instructions = dr.discharge_instructions or ""
            warning_signs = dr.warning_signs or ""
            follow_up_instructions = dr.follow_up_instructions or ""
            follow_up_date = dr.follow_up_date or ""
            discharge_diagnosis = dr.discharge_diagnosis or ""
        else:
            dc = getattr(patient_context, "discharge_context", None)
            if isinstance(dc, dict):
                has_discharge = dc.get("has_discharge", True) if ("has_discharge" in dc) else bool(
                    dc.get("discharge_instructions") or dc.get("warning_signs") or dc.get("follow_up_instructions") or dc.get("diagnosis") or dc.get("discharge_diagnosis")
                )
                discharge_instructions = dc.get("discharge_instructions") or ""
                warning_signs = dc.get("warning_signs") or ""
                follow_up_instructions = dc.get("follow_up_instructions") or ""
                follow_up_date = dc.get("follow_up_date") or ""
                discharge_diagnosis = dc.get("diagnosis") or dc.get("discharge_diagnosis") or ""
            else:
                raw_ins = getattr(patient_context, "discharge_instructions", None)
                raw_ws = getattr(patient_context, "warning_signs", None)
                raw_fu = getattr(patient_context, "follow_up_instructions", None)
                raw_diag = getattr(patient_context, "discharge_diagnosis", None)
                has_discharge = bool(raw_ins or raw_ws or raw_fu or raw_diag)
                discharge_instructions = raw_ins or ""
                warning_signs = raw_ws or ""
                follow_up_instructions = raw_fu or ""
                follow_up_date = getattr(patient_context, "follow_up_date", "") or ""
                discharge_diagnosis = raw_diag or ""

        # Extract active medications
        active_meds = []
        for m in (patient_context.active_medications or []):
            if isinstance(m, str) and m.strip():
                active_meds.append(m.strip())
            elif isinstance(m, dict):
                name = m.get("name") or m.get("medicine_name") or m.get("drug")
                dose = m.get("dosage") or ""
                freq = m.get("frequency") or ""
                desc = f"{name} {dose} {freq}".strip()
                if desc:
                    active_meds.append(desc)

        meds_summary = ", ".join(active_meds) if active_meds else (discharge_instructions or "")
        q_lower = query_text.lower()

        discharge_citation = CDSCitation(
            source_index=1,
            title="Authorized Hospital Discharge Care Plan",
            source_name="Hospital EHR Clinical Discharge Summary",
            publisher="Treating Hospital Care Team",
            url="",
            chunk_id="DISCHARGE-CARE-PLAN",
            score=1.0
        )

        # -------------------------------------------------------------
        # TOPIC CLASSIFICATION
        # -------------------------------------------------------------
        is_med_timing = (
            any(w in q_lower for w in ["time", "when", "timing", "schedule", "routine", "morning", "evening", "night", "water", "food", "days", "day", "how long", "duration", "continue"])
            and any(w in q_lower for w in ["take", "taking", "medicine", "medication", "pill", "amlodipine", "blood pressure", "pills", "dose", "prescribed", "discharge"])
        ) or any(w in query_text for w in [
            "कब लें", "कब लेना", "कब लेनी", "लेने का समय", "पानी के साथ", "भोजन के साथ",
            "कधी घ्यावे", "कशी घ्यावी", "कधी घ्यावी", "पाण्यासोबत", "जेवणानंतर", "जेवणापूर्वी",
            "ક્યારે લેવી", "કેવી રીતે લેવી", "પાણી સાથે", "જમ્યા પછી", "જમ્યા પહેલા"
        ]) or (
            any(w in query_text for w in ["कब", "कधी", "ક્યારે", "पानी", "पाण्या", "પાણી"])
            and any(w in query_text for w in ["दवा", "गोली", "औषध", "गोळी", "દવા", "લેવી", "घ्यावी", "लेनी", "लें", "घ्यायचे"])
        ) or (
            len(canon_info.get("extracted_drugs", [])) > 0
            and any(w in query_text for w in ["कब", "कधी", "ક્યારે", "समय", "वेळ", "टाइम"])
        )

        is_warning_query = (
            any(w in q_lower for w in ["warning sign", "warning signs", "danger sign", "danger signs"])
            or ("emergency" in q_lower and any(w in q_lower for w in ["seek", "go", "hospital", "care", "when", "signs"]))
            or any(w in query_text for w in ["चेतावनी", "खतरे के लक्षण", "आपातकालीन देखभाल", "चेतावणी", "धोक्याची लक्षणे", "કટોકટી ચિહ્નો", "ચેતવણી ચિહ્નો"])
        )

        is_follow_up_query = (
            any(w in q_lower for w in ["follow-up", "follow up", "followup", "appointment", "appointments", "next visit", "doctor visit"])
            or ("test" in q_lower and any(w in q_lower for w in ["lab", "need", "do i", "blood", "electrolytes"]))
            or any(w in query_text for w in ["फॉलो-अप", "अपॉइंटमेंट", "जांच", "टेस्ट", "तपासणी", "भेट", "એપોઇન્ટમેન્ટ", "ટેસ્ટ"])
        )

        is_discharge_overview = (
            ("discharge" in q_lower and any(w in q_lower for w in ["instruction", "instructions", "summary", "understand", "tell", "explain", "about"]))
            or any(w in q_lower for w in ["summarize the instructions", "summarise the instructions", "summary of instructions", "summarize instructions", "instructions you just cited"])
            or any(w in query_text for w in ["डिस्चार्ज निर्देश", "डिस्चार्ज के बारे", "डिस्चार्ज सूचना", "डिस्चार्ज बद्दल", "ડિસ્ચાર્જ સૂચનાઓ", "ડિસ્ચાર્જ વિશે"])
        )

        is_nsaid_bp_query = (
            any(w in q_lower for w in ["ibuprofen", "painkiller", "painkillers", "nsaid", "advil", "motrin"])
            and any(w in q_lower for w in ["blood pressure", "amlodipine", "hypertension", "pills", "pill"])
        ) or any(w in query_text for w in [
            "इबुप्रोफेन", "पेनकिलर", "दर्द की दवा", "आयबुप्रोफेन", "वेदना शामक", "આઇબુપ્રોફેન", "પેઇનકિલર"
        ])

        is_wound_care_query = (
            any(w in q_lower for w in ["wound", "incision", "dressing", "stitches", "suture", "surgical site", "bandage"])
            or any(w in query_text for w in ["जख्म", "टाके", "ड्रेसिंग", "घाव", "પાટો"])
        )

        is_diet_query = (
            any(w in q_lower for w in ["diet", "food", "nutrition", "salt", "sodium", "eating", "meal"])
            or any(w in query_text for w in ["आहार", "भोजन", "खाना", "मीठ", "नमक", "ખોરાક", "મીઠું"])
        )

        # -------------------------------------------------------------
        # INVARIANT: IF NO DISCHARGE EXISTS, RETURN TRUTHFUL ABSTENTION
        # (Zero citation, is_grounded=False, abstained=True)
        # -------------------------------------------------------------
        if not has_discharge and (is_discharge_overview or is_med_timing or is_warning_query or is_follow_up_query or is_wound_care_query or is_diet_query):
            if effective_lang == "hi":
                ans = "आपके इलेक्ट्रॉनिक स्वास्थ्य रिकॉर्ड में कोई अस्पताल डिस्चार्ज सारांश या देखभाल निर्देश दर्ज नहीं हैं। कृपया विशिष्ट पोस्ट-डिस्चार्ज मार्गदर्शन के लिए अपनी अस्पताल देखभाल टीम से संपर्क करें।"
            elif effective_lang == "mr":
                ans = "तुमच्या इलेक्ट्रॉनिक आरोग्य नोंदीमध्ये कोणताही रुग्णालय डिस्चार्ज सारांश किंवा काळजी सूचना नोंदवलेल्या नाहीत. कृपया डिस्चार्ज नंतरच्या मार्गदर्शनासाठी आपल्या रुग्णालय वैद्यकीय पथकाशी संपर्क साधा."
            elif effective_lang == "gu":
                ans = "તમારા ઇલેક્ટ્રોનિક હેલ્થ રેકોર્ડમાં કોઈ હોસ્પિટલ ડિસ્ચાર્જ સારાંશ અથવા સંભાળ સૂચનાઓ નોંધાયેલ નથી. ચોક્કસ માર્ગદર્શન માટે કૃપા કરીને તમારી હોસ્પિટલ કેર ટીમનો સંપર્ક કરો."
            else:
                ans = "No hospital discharge summary or post-discharge care directives are documented in your electronic health record. Please consult your treating care team for post-discharge instructions."
            return CDSEvaluateResponse(
                clinical_query=query_text,
                answer=ans,
                verification_status="abstained_policy",
                is_grounded=False,
                is_emergency=False,
                abstained=True,
                citations=[],
                drug_interactions=detected_interactions,
                safety_alerts=safety_alerts,
                abstention_reason="No hospital discharge record exists for this patient.",
                execution_mode="patient",
                pipeline_mode="discharge_care_grounding",
                language=effective_lang,
                detected_language=detected_lang,
                canonical_query=canon_info["canonical_query"] if canon_info["was_canonicalized"] else None
            )

        # -------------------------------------------------------------
        # TOPIC 1: Medication Timing & Administration Schedule
        # -------------------------------------------------------------
        if is_med_timing and (discharge_instructions or active_meds):
            timing_words = [
                "morning", "evening", "night", "daily", "twice", "thrice", "bedtime",
                "after food", "before food", "with food", "meals", "water", "दिन", "सुबह", "शाम", "सकाळी", "संध्याकाळी", "સવારે", "સાંજે"
            ]
            def check_has_timing(text: str) -> bool:
                if not text:
                    return False
                t_low = text.lower()
                if any(w in t_low for w in timing_words):
                    return True
                return bool(re.search(r"\\b(?:od|bd|tid|qid|am|pm|hours?)\\b", t_low))

            has_timing = check_has_timing(discharge_instructions) or any(
                check_has_timing(m if isinstance(m, str) else str(m)) for m in active_meds
            )

            if has_timing:
                ins = discharge_instructions or meds_summary
                if effective_lang == "hi":
                    ans = (
                        "आपकी अधिकृत अस्पताल डिस्चार्ज केयर योजना के अनुसार:\\n\\n"
                        f"• **निर्धारित दवा**: {meds_summary or 'रिकॉर्ड में दर्ज'}\\n"
                        f"• **दर्ज सेवन निर्देश**: {ins}\\n\\n"
                        "*चिकित्सीय नोट: हमेशा अपने उपचार करने वाले डॉक्टर के निर्देशानुसार दवा लें। किसी भी बदलाव से पहले डॉक्टर से परामर्श करें।*"
                    )
                elif effective_lang == "mr":
                    ans = (
                        "तुमच्या अधिकृत रुग्णालय डिस्चार्ज केअर प्लॅननुसार:\\n\\n"
                        f"• **लिहून दिलेले औषध**: {meds_summary or 'नोंदवलेले'}\\n"
                        f"• **नोंदवलेल्या सूचना**: {ins}\\n\\n"
                        "*वैद्यकीय सूचना: तुमच्या डॉक्टरांचा सल्ला घेतल्याशिवाय डोस किंवा वेळेत बदल करू नका.*"
                    )
                elif effective_lang == "gu":
                    ans = (
                        "તમારી અધિકૃત હોસ્પિટલ ડિસ્ચાર્જ કેર યોજના મુજબ:\\n\\n"
                        f"• **સૂચવેલ દવા**: {meds_summary or 'નોંધાયેલ'}\\n"
                        f"• **નોંધાયેલ સૂચનાઓ**: {ins}\\n\\n"
                        "*તબીબી નોંધ: તમારા ડૉક્ટરની સલાહ વિના ડોઝ અથવા સમયમાં ફેરફાર કરશો નહીં.*"
                    )
                else:
                    ans = (
                        "Based on your authorized hospital discharge care plan:\\n\\n"
                        f"• **Prescribed Medication**: {meds_summary or 'Documented in record'}\\n"
                        f"• **Documented Administration Instructions**: {ins}\\n\\n"
                        "*Clinical Note: Always take your medication exactly as directed by your treating physician.*"
                    )
                return CDSEvaluateResponse(
                    clinical_query=query_text,
                    answer=ans,
                    verification_status="grounded",
                    is_grounded=True,
                    is_emergency=False,
                    abstained=False,
                    citations=[discharge_citation],
                    drug_interactions=detected_interactions,
                    safety_alerts=safety_alerts,
                    abstention_reason=None,
                    execution_mode="patient",
                    pipeline_mode="discharge_care_grounding",
                    language=effective_lang,
                    detected_language=detected_lang,
                    canonical_query=canon_info["canonical_query"] if canon_info["was_canonicalized"] else None
                )
            else:
                if effective_lang == "hi":
                    ans = (
                        "आपके अधिकृत डिस्चार्ज सारांश के अनुसार:\\n\\n"
                        f"• **निर्धारित दवा**: {meds_summary or 'रिकॉर्ड में दर्ज'}\\n"
                        "• **दवा लेने का समय**: डिस्चार्ज सारांश में दवा लेने का कोई विशिष्ट समय या समय सारिणी दर्ज नहीं है।\\n\\n"
                        "*चिकित्सीय नोट: दवा लेने के सही समय के लिए कृपया अपने चिकित्सक या फार्मासिस्ट से परामर्श लें।*"
                    )
                elif effective_lang == "mr":
                    ans = (
                        "तुमच्या अधिकृत डिस्चार्ज सारांशानुसार:\\n\\n"
                        f"• **नोंदवलेले औषध**: {meds_summary or 'नोंदवलेले'}\\n"
                        "• **औषध घेण्याची वेळ**: डिस्चार्ज सारांशामध्ये औषध घेण्याची कोणतीही विशिष्ट वेळ नोंदवलेली नाही.\\n\\n"
                        "*वैद्यकीय सूचना: योग्य वेळेसाठी कृपया आपल्या डॉक्टरांचा किंवा औषधनिर्मात्याचा सल्ला घ्या.*"
                    )
                elif effective_lang == "gu":
                    ans = (
                        "તમારા અધિકૃત ડિસ્ચાર્જ સારાંશ મુજબ:\\n\\n"
                        f"• **નોંધાયેલ દવા**: {meds_summary or 'નોંધાયેલ'}\\n"
                        "• **દવા લેવાનો સમય**: ડિસ્ચાર્જ સારાંશમાં દવા લેવાનો કોઈ ચોક્કસ સમય નોંધાયેલ નથી.\\n\\n"
                        "*તબીબી નોંધ: યોગ્ય સમય માટે કૃપા કરીને તમારા ડૉક્ટર અથવા ફાર્માસિસ્ટનો સંપર્ક કરો.*"
                    )
                else:
                    ans = (
                        "According to your authorized discharge summary:\\n\\n"
                        f"• **Prescribed Medication**: {meds_summary or 'Documented in record'}\\n"
                        "• **Medication Timing**: Specific medication administration timing is not documented in the discharge instructions.\\n\\n"
                        "*Clinical Note: Please consult your physician or dispensing pharmacist for individualized timing recommendations.*"
                    )
                return CDSEvaluateResponse(
                    clinical_query=query_text,
                    answer=ans,
                    verification_status="abstained_policy",
                    is_grounded=False,
                    is_emergency=False,
                    abstained=True,
                    citations=[],
                    drug_interactions=detected_interactions,
                    safety_alerts=safety_alerts,
                    abstention_reason="Specific medication administration timing is not documented in the discharge instructions.",
                    execution_mode="patient",
                    pipeline_mode="discharge_care_grounding",
                    language=effective_lang,
                    detected_language=detected_lang,
                    canonical_query=canon_info["canonical_query"] if canon_info["was_canonicalized"] else None
                )

        # -------------------------------------------------------------
        # TOPIC 2: Recovery Warning Signs & Emergency Escalation
        # -------------------------------------------------------------
        if is_warning_query:
            if warning_signs:
                if effective_lang == "hi":
                    ans = (
                        "आपकी डिस्चार्ज रिकवरी योजना के अनुसार, यदि आपको निम्नलिखित में से कोई भी चेतावनी संकेत महसूस हों, तो तुरंत आपातकालीन चिकित्सा सहायता लें:\\n\\n"
                        f"• **दर्ज चेतावनी संकेत**: {warning_signs}\\n\\n"
                        "🚨 **तत्काल कदम**: यदि आप इनमें से किसी भी लक्षण का अनुभव करते हैं, तो तुरंत आपातकालीन सेवाओं (**108 / 112**) पर कॉल करें या नजदीकी अस्पताल के आपातकालीन विभाग में जाएं।"
                    )
                elif effective_lang == "mr":
                    ans = (
                        "तुमच्या डिस्चार्ज रिकव्हरी प्लॅननुसार, खालीलपैकी कोणतेही चेतावणी चिन्ह आढळल्यास ताबडतोब वैद्यकीय मदत घ्या:\\n\\n"
                        f"• **नोंदवलेली चेतावणी चिन्हे**: {warning_signs}\\n\\n"
                        "🚨 **तातडीची कृती**: यापैकी कोणतेही लक्षण आढळल्यास लगेच रुग्णवाहिका/आणीबाणी सेवांना (**108 / 112**) फोन करा किंवा जवळच्या रुग्णालयात जा."
                    )
                elif effective_lang == "gu":
                    ans = (
                        "તમારી ડિસ્ચાર્જ રિકવરી યોજના મુજબ, જો તમને નીચેનામાંથી કોઈ ચેતવણી ચિહ્નો જણાય, તો તાત્કાલિક કટોકટી તબીબી સહાય મેળવો:\\n\\n"
                        f"• **નોંધાયેલ ચેતવણી ચિહ્નો**: {warning_signs}\\n\\n"
                        "🚨 **તાત્કાલિક પગલું**: જો તમને આ લક્ષણો જણાય, તો તરત જ કટોકટી સેવાઓ (**108 / 112**) પર કૉલ કરો અથવા નજીકની હોસ્પિટલમાં જાઓ."
                    )
                else:
                    ans = (
                        "According to your authorized discharge recovery plan, you should seek immediate emergency medical care if you experience any of the following warning signs:\\n\\n"
                        f"• **Documented Warning Signs**: {warning_signs}\\n\\n"
                        "🚨 **Immediate Action**: If you experience any of these symptoms, call emergency services (**108 / 112**) or go to the nearest hospital emergency room immediately."
                    )
                return CDSEvaluateResponse(
                    clinical_query=query_text,
                    answer=ans,
                    verification_status="grounded",
                    is_grounded=True,
                    is_emergency=False,
                    abstained=False,
                    citations=[discharge_citation],
                    drug_interactions=detected_interactions,
                    safety_alerts=safety_alerts,
                    abstention_reason=None,
                    execution_mode="patient",
                    pipeline_mode="discharge_care_grounding",
                    language=effective_lang,
                    detected_language=detected_lang,
                    canonical_query=canon_info["canonical_query"] if canon_info["was_canonicalized"] else None
                )
            else:
                if effective_lang == "hi":
                    ans = (
                        "आपके अधिकृत अस्पताल डिस्चार्ज सारांश के अनुसार:\\n\\n"
                        "• **चेतावनी संकेत**: आपकी डिस्चार्ज योजना में व्यक्तिगत चेतावनी संकेत दर्ज नहीं हैं।\\n\\n"
                        "🚨 **आपातकालीन सावधानी**: यदि आप गंभीर सीने में दर्द, सांस लेने में अचानक तकलीफ, या चेतना खोने जैसे गंभीर लक्षणों का अनुभव करते हैं, तो तुरंत आपातकालीन सेवाओं (**108 / 112**) पर कॉल करें या नजदीकी आपातकालीन विभाग में जाएं।"
                    )
                elif effective_lang == "mr":
                    ans = (
                        "तुमच्या अधिकृत रुग्णालय डिस्चार्ज सारांशानुसार:\\n\\n"
                        "• **चेतावणी चिन्हे**: तुमच्या डिस्चार्ज योजनेमध्ये विशिष्ट चेतावणी चिन्हे नोंदवलेली नाहीत।\\n\\n"
                        "🚨 **आणीबाणी दक्षता**: छातीत तीव्र वेदना, अचानक श्वास लागणे किंवा चक्कर येणे यांसारखी गंभीर लक्षणे आढळल्यास त्वरित **108 / 112** वर संपर्क साधा किंवा जवळच्या रुग्णालयात जा."
                    )
                elif effective_lang == "gu":
                    ans = (
                        "તમારા અધિકૃત હોસ્પિટલ ડિસ્ચાર્જ સારાંશ મુજબ:\\n\\n"
                        "• **ચેતવણી ચિહ્નો**: તમારી ડિસ્ચાર્જ યોજનામાં કોઈ ચોક્કસ ચેતવણી ચિહ્નો નોંધાયેલ નથી।\\n\\n"
                        "🚨 **કટોકટી સાવચેતી**: જો તમને છાતીમાં તીવ્ર દુખાવો અથવા શ્વાસ લેવામાં અચાનક તકલીફ જણાય, તો તરત જ **108 / 112** પર કૉલ કરો અથવા નજીકની હોસ્પિટલના ઇમરજન્સી વિભાગમાં જાઓ."
                    )
                else:
                    ans = (
                        "According to your authorized hospital records:\\n\\n"
                        "• **Warning Signs**: No personalized recovery warning signs were documented in your discharge summary.\\n\\n"
                        "🚨 **Emergency Precaution**: If you experience sudden, acute symptoms such as severe chest pain, sudden difficulty breathing, or severe dizziness/confusion, seek immediate emergency care by calling **108 / 112** or visiting the nearest emergency department."
                    )
                return CDSEvaluateResponse(
                    clinical_query=query_text,
                    answer=ans,
                    verification_status="abstained_policy",
                    is_grounded=False,
                    is_emergency=False,
                    abstained=True,
                    citations=[],
                    drug_interactions=detected_interactions,
                    safety_alerts=safety_alerts,
                    abstention_reason="Personalized recovery warning signs are not documented in the discharge record.",
                    execution_mode="patient",
                    pipeline_mode="discharge_care_grounding",
                    language=effective_lang,
                    detected_language=detected_lang,
                    canonical_query=canon_info["canonical_query"] if canon_info["was_canonicalized"] else None
                )

        # -------------------------------------------------------------
        # TOPIC 3: Follow-up Appointments & Laboratory Testing
        # -------------------------------------------------------------
        if is_follow_up_query:
            has_follow_up = bool(follow_up_instructions or follow_up_date)
            f_date_str = f" (Scheduled Date: {follow_up_date})" if follow_up_date else ""

            combined_text = (discharge_instructions + " " + follow_up_instructions).lower()

            # Check explicit lab negations
            no_lab_negation = any(neg in combined_text for neg in [
                "no blood test", "no blood tests", "no lab test", "no lab tests",
                "no labs required", "no routine lab", "no routine labs", "no routine tests"
            ])

            has_lab_orders = (not no_lab_negation) and any(w in combined_text for w in [
                "lab", "test", "panel", "blood", "electrolytes", "creatinine", "glucose", "ecg", "pressure log", "monitoring"
            ])

            # Resolve text for lab orders
            if no_lab_negation:
                lab_text = "No blood tests or routine laboratory monitoring required as per discharge instructions."
            elif has_lab_orders:
                # Use whichever instruction explicitly contains the lab directive
                if any(w in follow_up_instructions.lower() for w in ["lab", "test", "panel", "blood", "electrolytes", "creatinine", "glucose"]):
                    lab_text = follow_up_instructions
                else:
                    lab_text = discharge_instructions
            else:
                lab_text = "No specific laboratory tests or home monitoring orders are documented in your discharge summary."

            fu_text = (follow_up_instructions or "Follow-up appointment scheduled") + f_date_str if has_follow_up else "No follow-up appointment or calendar date is documented in your discharge record."

            is_grounded_fu = has_follow_up or has_lab_orders or no_lab_negation

            if effective_lang == "hi":
                ans = (
                    "आपकी अधिकृत अस्पताल डिस्चार्ज योजना के अनुसार:\\n\\n"
                    f"• **फॉलो-अप परामर्श**: {fu_text}\\n"
                    f"• **लैब जांच एवं निगरानी**: {lab_text}\\n\\n"
                    "*कृपया किसी भी प्रश्न के लिए अस्पताल ओपीडी डेस्क से संपर्क करें।*"
                )
            elif effective_lang == "mr":
                ans = (
                    "तुमच्या अधिकृत रुग्णालय डिस्चार्ज योजनेनुसार:\\n\\n"
                    f"• **फॉलो-अप भेट**: {fu_text}\\n"
                    f"• **लॅब चाचण्या आणि देखरेख**: {lab_text}\\n\\n"
                    "*कृपया आपल्या भेटीबाबत रुग्णालयाच्या ओपीडीशी संपर्क साधा.*"
                )
            elif effective_lang == "gu":
                ans = (
                    "તમારા અધિકૃત હોસ્પિટલ ડિસ્ચાર્જ પ્લાન મુજબ:\\n\\n"
                    f"• **ફોલો-અપ મુલાકાત**: {fu_text}\\n"
                    f"• **લેબ ટેસ્ટ અને મોનિટરિંગ**: {lab_text}\\n\\n"
                    "*કૃપા કરીને હોસ્પિટલ ઓપીડી સાથે તમારી મુલાકાતની પુષ્ટિ કરો.*"
                )
            else:
                ans = (
                    "Based on your authorized discharge care record:\\n\\n"
                    f"• **Follow-up Appointment**: {fu_text}\\n"
                    f"• **Required Lab Tests & Monitoring**: {lab_text}\\n\\n"
                    "*Please confirm or reschedule your visit with the hospital outpatient desk.*"
                )

            return CDSEvaluateResponse(
                clinical_query=query_text,
                answer=ans,
                verification_status="grounded" if is_grounded_fu else "abstained_policy",
                is_grounded=is_grounded_fu,
                is_emergency=False,
                abstained=not is_grounded_fu,
                citations=[discharge_citation] if is_grounded_fu else [],
                drug_interactions=detected_interactions,
                safety_alerts=safety_alerts,
                abstention_reason=None if is_grounded_fu else "Follow-up instructions are not documented in the discharge record.",
                execution_mode="patient",
                pipeline_mode="discharge_care_grounding",
                language=effective_lang,
                detected_language=detected_lang,
                canonical_query=canon_info["canonical_query"] if canon_info["was_canonicalized"] else None
            )

        # -------------------------------------------------------------
        # TOPIC 4: General Discharge Instructions Overview
        # -------------------------------------------------------------
        if is_discharge_overview:
            f_date_str = f" (Scheduled: {follow_up_date})" if follow_up_date else ""
            diag_display = discharge_diagnosis or "Not documented in discharge summary"
            ins_display = discharge_instructions or meds_summary or "Not documented in discharge summary"
            warn_display = warning_signs or "Not documented in discharge summary"
            follow_display = (follow_up_instructions + f_date_str) if follow_up_instructions else (f"Scheduled: {follow_up_date}" if follow_up_date else "Not documented in discharge summary")

            has_any_doc = bool(discharge_instructions or discharge_diagnosis or warning_signs or follow_up_instructions or follow_up_date)

            if effective_lang == "hi":
                ans = (
                    "यहाँ आपके अधिकृत अस्पताल डिस्चार्ज केयर निर्देशों का सारांश दिया गया है:\\n\\n"
                    f"• **डिस्चार्ज निदान**: {diag_display}\\n"
                    f"• **दवा और सेवन निर्देश**: {ins_display}\\n"
                    f"• **रिकवरी चेतावनी संकेत**: {warn_display}\\n"
                    f"• **फॉलो-अप योजना**: {follow_display}\\n\\n"
                    "*व्यक्तिगत प्रश्नों के लिए हमेशा अपने उपचार करने वाले डॉक्टर से परामर्श लें।*"
                )
            elif effective_lang == "mr":
                ans = (
                    "येथे तुमच्या अधिकृत डिस्चार्ज सूचनांचा सारांश दिला आहे:\\n\\n"
                    f"• **डिस्चार्ज निदान**: {diag_display}\\n"
                    f"• **औषधोपचार आणि सूचना**: {ins_display}\\n"
                    f"• **रिकव्हरी चेतावणी चिन्हे**: {warn_display}\\n"
                    f"• **फॉलो-अप योजना**: {follow_display}\\n\\n"
                    "*वैयक्तिक काळजीच्या प्रश्नांसाठी नेहमी आपल्या तपासणाऱ्या डॉक्टरांचा सल्ला घ्या.*"
                )
            elif effective_lang == "gu":
                ans = (
                    "અહીં તમારી અધિકૃત ડિસ્ચાર્જ સૂચનાઓનો સારાંશ આપેલ છે:\\n\\n"
                    f"• **ડિસ્ચાર્જ નિદાન**: {diag_display}\\n"
                    f"• **દવા અને સૂચનાઓ**: {ins_display}\\n"
                    f"• **ચેતવણી ચિહ્નો**: {warn_display}\\n"
                    f"• **ફોલો-અપ યોજના**: {follow_display}\\n\\n"
                    "*વ્યક્તિગત સંભાળના પ્રશ્નો માટે હંમેશા તમારા ડૉક્ટરની સલાહ લો.*"
                )
            else:
                ans = (
                    "Here is a summary of your authorized post-discharge care directives:\\n\\n"
                    f"• **Discharge Diagnosis**: {diag_display}\\n"
                    f"• **Medication Regimen**: {ins_display}\\n"
                    f"• **Warning Signs**: {warn_display}\\n"
                    f"• **Follow-up Plan**: {follow_display}\\n\\n"
                    "*For questions regarding absent items or personal care, consult your treating doctor.*"
                )

            return CDSEvaluateResponse(
                clinical_query=query_text,
                answer=ans,
                verification_status="grounded" if has_any_doc else "abstained_policy",
                is_grounded=has_any_doc,
                is_emergency=False,
                abstained=not has_any_doc,
                citations=[discharge_citation] if has_any_doc else [],
                drug_interactions=detected_interactions,
                safety_alerts=safety_alerts,
                abstention_reason=None if has_any_doc else "No discharge directives documented in record.",
                execution_mode="patient",
                pipeline_mode="discharge_care_grounding",
                language=effective_lang,
                detected_language=detected_lang,
                canonical_query=canon_info["canonical_query"] if canon_info["was_canonicalized"] else None
            )

        # -------------------------------------------------------------
        # TOPIC 5: Drug Interactions with Active Medications (Educational Guidance)
        # -------------------------------------------------------------
        if is_nsaid_bp_query:
            if effective_lang == "hi":
                ans = (
                    "दर्द निवारक और रक्तचाप की दवाओं के संबंध में सामान्य चिकित्सीय मार्गदर्शन:\\n\\n"
                    "• **दवाओं का प्रभाव (General Guidance)**: NSAID दर्द निवारक दवाएं (जैसे इबुप्रोफेन) कुछ रक्तचाप की दवाओं के प्रभाव को कम कर सकती हैं और गुर्दे पर अतिरिक्त दबाव डाल सकती हैं।\\n"
                    "• **चिकित्सीय सलाह**: अपने डॉक्टर या फार्मासिस्ट से परामर्श किए बिना ओवर-द-काउंटर दर्द निवारक दवाएं न लें। दर्द राहत के सुरक्षित विकल्प के लिए अपने चिकित्सक से संपर्क करें।\\n\\n"
                    "*चेतावनी: हमेशा अपने डॉक्टर से परामर्श के बाद ही कोई नई दवा लें।*"
                )
            elif effective_lang == "mr":
                ans = (
                    "वेदना शामक आणि रक्तदाबाच्या औषधांबद्दल सामान्य वैद्यकीय मार्गदर्शन:\\n\\n"
                    "• **औषधांचा प्रभाव (General Guidance)**: NSAID पेनकिलर (जसे की आयबुप्रोफेन) रक्तदाबाच्या गोळ्यांचा प्रभाव कमी करू शकतात आणि मूत्रपिंडावर ताण वाढवू शकतात।\\n"
                    "• **वैद्यकीय सल्ला**: डॉक्टरांच्या सल्ल्याशिवाय पेनकिलर घेऊ नका. सुरक्षित पर्यायासाठी आपल्या डॉक्टरांशी चर्चा करा.\\n\\n"
                    "*दक्षता सूचना: डॉक्टरांच्या सल्ल्याशिवाय नवीन औषध घेऊ नका.*"
                )
            elif effective_lang == "gu":
                ans = (
                    "પેઇનકિલર અને બ્લડ પ્રેશરની દવાઓ અંગે સામાન્ય માર્ગદર્શન:\\n\\n"
                    "• **દવાઓની અસર (General Guidance)**: NSAID પેઇનકિલર્સ (જેમ કે આઇબુપ્રોફેન) બ્લડ પ્રેશરની દવાઓની અસરકારકતા ઘટાડી શકે છે।\\n"
                    "• **તબીબી સલાહ**: ડૉક્ટરની સલાહ વિના પેઇનકિલર્સ શરૂ કરશો નહીં. યોગ્ય અને સુરક્ષિત સારવાર માટે તમારા ડૉક્ટરની સલાહ લો.\\n\\n"
                    "*ચેતવણી: તમારા ડૉક્ટરની સલાહ વિના કોઈ નવી દવા ન લો.*"
                )
            else:
                ans = (
                    "General Pharmacological Guidance regarding Painkillers and Blood Pressure Medication:\\n\\n"
                    "• **Pharmacological Consideration**: NSAID analgesics (such as Ibuprofen or Naproxen) may diminish the antihypertensive efficacy of certain blood pressure medications and can impact renal blood flow.\\n"
                    "• **Educational Guidance**: Do not initiate over-the-counter NSAID painkillers without checking with your treating clinician or pharmacist. Contact your physician to discuss an analgesic regimen appropriate for your clinical profile.\\n\\n"
                    "*Precaution: Always consult your treating doctor or pharmacist before taking over-the-counter pain medications.*"
                )

            return CDSEvaluateResponse(
                clinical_query=query_text,
                answer=ans,
                verification_status="educational_guidance",
                is_grounded=False,
                is_emergency=False,
                abstained=False,
                citations=[],
                drug_interactions=detected_interactions,
                safety_alerts=safety_alerts,
                abstention_reason=None,
                execution_mode="patient",
                pipeline_mode="educational_guidance",
                language=effective_lang,
                detected_language=detected_lang,
                canonical_query=canon_info["canonical_query"] if canon_info["was_canonicalized"] else None
            )

        # -------------------------------------------------------------
        # TOPIC 6: Specific Care Directives (Wound Care & Dietary Directives)
        # -------------------------------------------------------------
        if is_wound_care_query:
            has_wound_instructions = any(w in (discharge_instructions or "").lower() for w in [
                "wound", "incision", "dressing", "bandage", "stitches", "suture", "surgical site"
            ])
            if has_wound_instructions:
                ans = f"Based on your authorized discharge summary, your documented wound care instructions are:\\n\\n• {discharge_instructions}"
                return CDSEvaluateResponse(
                    clinical_query=query_text,
                    answer=ans,
                    verification_status="grounded",
                    is_grounded=True,
                    is_emergency=False,
                    abstained=False,
                    citations=[discharge_citation],
                    drug_interactions=detected_interactions,
                    safety_alerts=safety_alerts,
                    abstention_reason=None,
                    execution_mode="patient",
                    pipeline_mode="discharge_care_grounding",
                    language=effective_lang,
                    detected_language=detected_lang,
                    canonical_query=canon_info["canonical_query"] if canon_info["was_canonicalized"] else None
                )
            else:
                if effective_lang == "hi":
                    ans = (
                        "आपके अधिकृत डिस्चार्ज सारांश में घाव या ड्रेसिंग (Wound Care) से संबंधित कोई विशिष्ट निर्देश दर्ज नहीं हैं। "
                        "चूंकि यह विवरण आपके चिकित्सक द्वारा दर्ज नहीं किया गया है, कृपया विशिष्ट मार्गदर्शन के लिए अपनी अस्पताल देखभाल टीम से संपर्क करें।"
                    )
                elif effective_lang == "mr":
                    ans = (
                        "तुमच्या अधिकृत डिस्चार्ज सारांशामध्ये जखमेची काळजी (Wound Care) किंवा ड्रेसिंगबाबत कोणत्याही विशिष्ट सूचना नोंदवलेल्या नाहीत. "
                        "हा तपशील डॉक्टरांनी नोंदवलेला नसल्यामुळे, कृपया पुढील मार्गदर्शनासाठी आपल्या रुग्णालयाच्या वैद्यकीय पथकाशी संपर्क साधा."
                    )
                elif effective_lang == "gu":
                    ans = (
                        "તમારા અધિકૃત ડિસ્ચાર્જ સારાંશમાં ઘા ની સંભાળ (Wound Care) અંગે કોઈ ચોક્કસ સૂચનાઓ નોંધાયેલ નથી. "
                        "આ વિગત તમારા ચિકિત્સક દ્વારા નોંધવામાં આવી ન હોવાથી, ચોક્કસ માર્ગદર્શન માટે કૃપા કરીને તમારી હોસ્પિટલ કેર ટીમનો સંપર્ક કરો."
                    )
                else:
                    ans = (
                        "The authorized hospital discharge summary for your care plan does not contain specific instructions regarding wound care or dressing changes. "
                        "Because this detail was not recorded in your post-discharge directives, please contact your hospital care team or outpatient clinic for specific guidance."
                    )
                return CDSEvaluateResponse(
                    clinical_query=query_text,
                    answer=ans,
                    verification_status="abstained_policy",
                    is_grounded=False,
                    is_emergency=False,
                    abstained=True,
                    citations=[],
                    drug_interactions=detected_interactions,
                    safety_alerts=safety_alerts,
                    abstention_reason="Specific care detail not recorded in discharge directives.",
                    execution_mode="patient",
                    pipeline_mode="discharge_care_grounding",
                    language=effective_lang,
                    detected_language=detected_lang,
                    canonical_query=canon_info["canonical_query"] if canon_info["was_canonicalized"] else None
                )

        # Dietary instructions check
        if is_diet_query:
            has_diet_instructions = any(w in (discharge_instructions or "").lower() for w in ["diet", "sodium", "salt", "food", "nutrition", "fluid"])
            if has_diet_instructions:
                if effective_lang == "hi":
                    ans = f"आपकी डिस्चार्ज योजना के अनुसार आहार संबंधी निर्देश:\\n\\n• {discharge_instructions}\\n\\n*कृपया अपने डॉक्टर द्वारा सुझाए गए आहार का नियमित पालन करें।*"
                elif effective_lang == "mr":
                    ans = f"तुमच्या डिस्चार्ज योजनेनुसार आहाराबाबत सूचना:\\n\\n• {discharge_instructions}\\n\\n*कृपया डॉक्टरांनी सुचवलेल्या आहाराचे काटेकोर पालन करा.*"
                elif effective_lang == "gu":
                    ans = f"તમારી ડિસ્ચાર્જ યોજના મુજબ આહાર સંબંધિત સૂચનાઓ:\\n\\n• {discharge_instructions}\\n\\n*કૃપા કરીને ડૉક્ટર દ્વારા સૂચવેલ આહારનું પાલન કરો.*"
                else:
                    ans = f"Based on your authorized discharge plan, your dietary instructions are:\\n\\n• {discharge_instructions}\\n\\n*Please adhere to these dietary guidelines and contact your clinic if you have specific dietary questions.*"
                return CDSEvaluateResponse(
                    clinical_query=query_text,
                    answer=ans,
                    verification_status="grounded",
                    is_grounded=True,
                    is_emergency=False,
                    abstained=False,
                    citations=[discharge_citation],
                    drug_interactions=detected_interactions,
                    safety_alerts=safety_alerts,
                    abstention_reason=None,
                    execution_mode="patient",
                    pipeline_mode="discharge_care_grounding",
                    language=effective_lang,
                    detected_language=detected_lang,
                    canonical_query=canon_info["canonical_query"] if canon_info["was_canonicalized"] else None
                )
            else:
                ans = "Your authorized discharge plan does not document specialized dietary restrictions. Please consult your physician for individualized dietary recommendations."
                return CDSEvaluateResponse(
                    clinical_query=query_text,
                    answer=ans,
                    verification_status="abstained_policy",
                    is_grounded=False,
                    is_emergency=False,
                    abstained=True,
                    citations=[],
                    drug_interactions=detected_interactions,
                    safety_alerts=safety_alerts,
                    abstention_reason="Dietary restrictions not documented in discharge directives.",
                    execution_mode="patient",
                    pipeline_mode="discharge_care_grounding",
                    language=effective_lang,
                    detected_language=detected_lang,
                    canonical_query=canon_info["canonical_query"] if canon_info["was_canonicalized"] else None
                )

        return None
'''

old_start = "    def _resolve_discharge_care_query("
old_end = "    def _resolve_doctor_patient_dossier_query("

start_pos = code.find(old_start)
end_pos = code.find(old_end)

if start_pos == -1 or end_pos == -1:
    raise ValueError(f"Boundaries not found: start={start_pos}, end={end_pos}")

new_code = code[:start_pos] + new_method + "\n" + code[end_pos:]

# Replace double backslashes in all answers to single \n
# Ensure we don't break regex double backslashes
print("Checking AST of new code...")
ast.parse(new_code)
print("AST check passed! Writing to", orchestrator_path)

with open(orchestrator_path, "w", encoding="utf-8") as f:
    f.write(new_code)
print("Successfully replaced _resolve_discharge_care_query!")
