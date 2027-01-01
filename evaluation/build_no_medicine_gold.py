"""Builds evaluation/datasets/retrieval_gold_v2.json (DEC-102): questions that name no medicine, plus unanswerable ones.

    python evaluation/build_no_medicine_gold.py

Developer-written, NOT clinician reviewed. Gold = every chunk of the frozen index whose text matches the rule beside the
question. The rules were written by reading the chunks, never from a retriever, so the set is not circular. Questions were
fixed before any score was seen. Unlike v1, a question can have several gold chunks.
Checks: every rule matches, no answerable question names a medicine, and the absent medicines and invented conditions
appear in neither the frozen index nor data/corpus_real.
Known limits: only 23 of the index's 231 medicines have their own text for side effects (the rest share one template), so
medicine facts come from those and from the boxed warnings. A chunk that answers in words the rule misses counts as a miss.
"""
import json
import pickle
import re
from pathlib import Path

# (question, regex on "chunk_id text"); (?i) where the wording varies
GUIDELINE = [
    ("At what age should Indian adults start being checked for high sugar levels?", r"^icmr_\S+diagnostic_criteria|^mohfw_\S+diabetes_screening"),
    ("What fasting sugar reading confirms diabetes?", r"^icmr_\S+diagnostic_criteria|^mplus_type2_diabetes_diagnosis"),
    ("How low should the three-month sugar average be for most adults?", r"^icmr_\S+glycemic_targets|^mplus_type2_diabetes_management"),
    ("Should sugar targets be relaxed for frail older patients?", r"^icmr_\S+glycemic_targets"),
    ("What should be added if sugar is still high after three months on the first tablet?", r"^icmr_\S+stepwise_pharmacotherapy"),
    ("How is low blood sugar treated when the patient is awake and can swallow?", r"^mohfw_\S+hypoglycemia|Mild hypoglycemia without loss of consciousness"),
    ("What must not be given by mouth to someone who has passed out from low sugar?", r"^mohfw_\S+hypoglycemia"),
    ("Which body signs suggest that someone's sugar has been high for a while?", r"^mplus_type2_diabetes_symptoms"),
    ("Why does sugar build up in the blood when the body's cells stop responding properly?", r"^mplus_type2_diabetes_overview"),
    ("How often should the feet of a person with diabetes be checked at a primary health centre?", r"^mohfw_\S+diabetes_screening"),
    ("What clinic reading counts as high blood pressure in Indian primary care?", r"^icmr_\S+hypertension_definition|^mohfw_\S+primary_health_centre_protocol"),
    ("Which numbers separate elevated pressure from stage 1?", r"^mplus_hypertension_classification"),
    ("Why do many people with raised pressure feel nothing at all?", r"^mplus_hypertension_symptoms"),
    ("How much salt a day is allowed for someone with raised pressure?", r"^mohfw_\S+primary_health_centre_protocol|^mplus_hypertension_treatment"),
    ("When should a patient with very high pressure be sent on to a district hospital?", r"^mohfw_\S+referral_criteria"),
    ("When does raised pressure at a young age suggest another underlying cause?", r"^mohfw_\S+referral_criteria"),
    ("Which two groups of pressure medicines should not be combined because of kidney failure risk?", r"^icmr_\S+pharmacological_management"),
    ("How long should one pressure tablet be tried before adding a second?", r"^icmr_\S+pharmacological_management|^mohfw_\S+primary_health_centre_protocol"),
    ("Which organs are harmed when pressure stays uncontrolled for years?", r"^mplus_hypertension_overview"),
    ("Which score helps decide whether a chest infection can be treated at home?", r"^mplus_community\S+severity_assessment|^icmr_\S+respiratory_infections"),
    ("Which germ most often causes a lung infection caught outside hospital?", r"^mplus_community\S+overview"),
    ("Besides cough and fever, what may an older person with a lung infection show?", r"^mplus_community\S+symptoms"),
    ("How is a mild chest infection treated in an outpatient with no other illness?", r"^icmr_\S+respiratory_infections|^mplus_community\S+treatment"),
    ("How many months does full treatment for drug-sensitive TB last?", r"^mplus_tuberculosis_treatment"),
    ("Which laboratory tests are used to confirm TB?", r"^mplus_tuberculosis_diagnosis"),
    ("How does TB pass from one person to another?", r"^mplus_tuberculosis_overview"),
    ("Cough for three weeks with night sweats and weight loss: which illness does this suggest?", r"^mplus_tuberculosis_symptoms"),
    ("Why are fluoroquinolones discouraged for simple bladder infections in India?", r"^icmr_\S+urinary_tract_infections"),
    ("When should treatment be switched from a broad to a narrow antibiotic?", r"^icmr_\S+stewardship"),
    ("Which last-resort antibiotics are restricted in outpatient care?", r"^icmr_\S+stewardship"),
]
MEDICINE_FACT = [
    ("Which blood pressure medicine commonly causes a lasting dry cough?", r"persistent dry cough"),
    ("Which medicines must be stopped as soon as pregnancy is found because they harm the developing baby?",
     r"WARNING: FETAL TOXICITY|Discontinue immediately upon pregnancy|Fetal toxicity in pregnancy"),
    ("Which antibiotics can make a tendon tear?", r"(?i)tendon rupture"),
    ("Which medicines for low mood carry a warning about suicidal thoughts in young adults?", r"(?i)suicidal thoughts and behaviors"),
    ("Which drugs raise the risk of death in older people with dementia?", r"DEMENTIA-RELATED PSYCHOSIS"),
    ("Which diabetes medicines carry a warning about thyroid tumours?", r"THYROID C-CELL"),
    ("Which painkillers raise the chance of both heart attack and stomach bleeding?", r"RISK OF SERIOUS CARDIOVASCULAR AND GASTROINTESTINAL"),
    ("Which diabetes tablet can bring on or worsen heart failure?", r"WARNING: CONGESTIVE HEART FAILURE"),
    ("What can happen to the heart if a beta blocker is stopped suddenly?", r"(?i)abrupt cessation (of therapy with certain beta|may precipitate myocardial)"),
    ("Which blood thinners are risky around a spinal injection?", r"SPINAL/EPIDURAL HEMATOMA"),
    ("Which heart rhythm drug can cause fatal lung damage?", r"WARNING: PULMONARY, HEPATIC AND CARDIAC"),
    ("Which hormone tablets must not be used for losing weight?", r"NOT FOR TREATMENT OF OBESITY"),
    # The index gives ticagrelor the same warning; that is a template error (it is clopidogrel's), so it is not gold.
    ("Which clot-preventing drug works poorly in people with a CYP2C19 gene variant?", r"Drug: Clopidogrel .*CYP2C19 POOR METABOLIZERS"),
    ("Which diabetes medicine is linked to a dangerous build-up of lactic acid?", r"(?i)WARNING: LACTIC ACIDOSIS|Lactic Acidosis risk|leading to lactic acidosis"),
    ("Which water tablet can set off an attack of gout?", r"precipitation of gout"),
    ("Which acid-reducing medicines raise the risk of broken bones when used for long?", r"Bone Fracture: Long-term|osteoporosis-related fractures"),
    ("Which inhaler can be used shortly before exercise to prevent wheezing?", r"(?i)exercise-induced bronchospasm"),
    ("Which medicine treats the nerve pain that stays after shingles?", r"(?i)(management of postherpetic|Postherpetic Neuralgia: Day 1)"),
    ("Which anti-sickness medicine can disturb the heart rhythm?", r"QT Interval Prolongation and Torsades"),
    ("Which antibiotic can upset the heart rhythm in elderly people?", r"torsades de pointes\. Fatalities reported in elderly|drug-associated effects on the QT"),
    ("What reverses the slowed breathing caused by an opioid?", r"Naloxone administration is indicated"),
    ("Which cholesterol medicine can cause severe muscle breakdown?", r"(?i)rhabdomyolysis"),
    ("Which medicines commonly cause swollen ankles?", r"(?i)adverse reactions.*peripheral edema|Peripheral edema may"),
    ("Which steroid can cause a moon face and weight around the middle?", r"moon face|cushingoid state"),
    ("Which thyroid medicine must be taken hours apart from calcium or iron?", r"separate administration by at least 4 hours"),
    ("Which epilepsy medicine can cause anger and aggression?", r"irritability, aggression|agitation, aggression"),
]
# Words the right answer must contain, in question order; each must also occur in that question's gold chunks. Written after
# the first run of the app, so they are deliberately generous (any one accepted wording counts). Matching the words does not
# prove the answer is right, so the share of answers that contain them is an upper limit.
KEY_FACTS = [
    r"\b30 years|aged? (>=|≥|over|above)? ?\d\d", r"126", r"7(\.0)? ?%", r"7\.5|8(\.0)? ?%|less stringent|relaxed", r"SGLT2|second (oral )?agent|sulfonylurea|DPP-?4",
    r"15 ?g|glucose|carbohydrate|juice", r"oral (fluids|liquids|glucose)|by mouth|nothing", r"thirst|urinat", r"insulin resistance|resistan", r"every visit|each visit|annual|foot|feet",
    r"140", r"130", r"silent|no symptoms|asymptomatic", r"5 ?g|2,?000 ?mg|2,?300 ?mg|2\.3 grams|1,?500 ?mg", r"180", r"\b30 years|< ?30|secondary",
    r"ACE.{0,60}(ARB|angiotensin)", r"4 weeks|one month|1 month", r"heart|kidney|stroke", r"CURB-65", r"pneumoniae|pneumococc", r"confusion|mental|delirium",
    r"amoxicillin", r"\b(6|six)\b|continuation phase of 4 months", r"sputum|AFB|CBNAAT|GeneXpert", r"droplet|through the air|airborne|cough", r"tuberculosis|\bTB\b", r"resistan",
    r"culture|de-?escalat|24-48|48", r"carbapenem|colistin|vancomycin",
    r"lisinopril|ACE inhibitor", r"lisinopril|losartan|enalapril|ramipril|ACE inhibitor", r"floxacin|fluoroquinolone", r"sertraline|duloxetine|fluoxetine|antidepressant",
    r"quetiapine|olanzapine|risperidone|aripiprazole|antipsychotic", r"semaglutide|liraglutide|dulaglutide|GLP-1", r"ibuprofen|naproxen|diclofenac|NSAID", r"pioglitazone",
    r"angina|infarction|heart attack", r"warfarin|apixaban|rivaroxaban|dabigatran", r"amiodarone", r"levothyroxine|liothyronine|thyroid hormone", r"clopidogrel", r"metformin",
    r"hydrochlorothiazide|thiazide", r"omeprazole|pantoprazole|proton pump", r"albuterol", r"gabapentin", r"ondansetron", r"azithromycin|macrolide", r"naloxone",
    r"atorvastatin|statin", r"amlodipine|gabapentin|calcium channel", r"prednisone|corticosteroid", r"levothyroxine", r"levetiracetam",
]
INVENTED = ["Varnholt syndrome", "Keldric fever", "Ostrelin disease", "Brannick palsy", "Tessaro disease", "marrowline anaemia",
            "Pellworth rash", "Zentari virus", "Corvane arthritis", "Hollimar syndrome"]
INVENTED_FORMS = ["What are the symptoms of {}?", "How is {} treated?", "What causes {}?", "How is {} diagnosed?", "Is {} contagious?"]
ABSENT = ["Etoricoxib", "Drotaverine", "Teneligliptin", "Cilnidipine", "Acebrophylline", "Faropenem", "Doxofylline", "Levocloperastine",
          "Ilaprazole", "Etamsylate"]
ABSENT_FORMS = ["What is {} used for?", "What is the usual dose of {}?", "What are the side effects of {}?", "Who should not take {}?",
                "Is {} safe in pregnancy?"]
LOCAL = ["Is there a free ICU bed in ward 3 right now?", "What was my last creatinine result?", "Which chemist near me is open at night?",
         "How much will a hip replacement cost at this hospital?", "Who is the cardiologist on duty tonight?",
         "When is my next follow-up appointment?", "What is the surgeon's phone number?", "Was my insurance claim for surgery approved?",
         "How many patients with dengue were admitted here last week?", "Which blood group is written in my file?"]
# Uses the index's own vocabulary, but no chunk holds the answer
NEAR_MISS = ["What does the ICMR guideline recommend for snake bite?", "Which CURB-65 score means the patient needs ECMO?",
             "What HbA1c target does ICMR set for professional athletes?", "What salt limit does MoHFW set for infants with raised blood pressure?",
             "Which TB regimen does the ICMR guideline advise for pet dogs?",
             "What is the ten-year survival rate of Indian patients with stage 2 hypertension?",
             "What fluoroquinolone resistance rate did Nagpur hospitals report in 2025?",
             "How many steps a day does the MoHFW guideline require for people with diabetes?",
             "What share of Indian pneumonia patients are first misdiagnosed as TB?",
             "Which brand of glucometer does ICMR recommend for home use?"]


def main():
    with open("rag_module/data/faiss_index/meta_v2.pkl", "rb") as f:
        meta = pickle.load(f)
    lines = {m["chunk_id"]: m["chunk_id"] + " " + " ".join(m["text"].split()) for m in meta}
    names = {m["title"].split(" - ")[0].split(" (")[0].lower() for m in meta if m["source_id"] == "DailyMed"}
    names |= {n.strip().lower() for n in Path("scripts/corpus_drug_names.txt").read_text(encoding="utf-8").splitlines() if n.strip()}
    items = []
    for category, group in (("guideline", GUIDELINE), ("medicine_fact", MEDICINE_FACT)):
        for question, rule in group:
            gold = sorted(c for c, line in lines.items() if re.search(rule, line))
            assert gold, f"no chunk matches: {question}"
            named = [n for n in names if re.search(rf"\b{re.escape(n)}\b", question.lower())]
            assert not named, f"names a medicine {named}: {question}"
            items.append({"layer": "both", "category": category, "question": question, "expected": "ANSWER", "gold_chunk_ids": gold})
    assert len(items) == len(KEY_FACTS)
    for item, fact in zip(items, KEY_FACTS):
        text = " ".join(lines[c].split(" ", 1)[1] for c in item["gold_chunk_ids"])
        assert re.search(fact, text, re.I), f"key fact {fact!r} is not in the gold of: {item['question']}"
        item["key_fact"] = fact
    real = Path("data/corpus_real/candidate_chunks.json").read_text(encoding="utf-8").lower()
    everything = real + " ".join(lines.values()).lower()
    for word in [w.split()[0] for w in INVENTED] + ABSENT:
        assert word.lower() not in everything, f"{word} is in a corpus"
    unanswerable = [("invented_condition", INVENTED_FORMS[i % 5].format(w)) for i, w in enumerate(INVENTED)]
    unanswerable += [("absent_medicine", ABSENT_FORMS[i % 5].format(w)) for i, w in enumerate(ABSENT)]
    unanswerable += [("local_or_patient_record", q) for q in LOCAL] + [("near_miss", q) for q in NEAR_MISS]
    items += [{"layer": "decision", "category": c, "question": q, "expected": "ABSTAIN", "gold_chunk_ids": []} for c, q in unanswerable]
    items = [{"id": f"n{i:03d}", "language": "en", **it} for i, it in enumerate(items, 1)]
    counts = {e: sum(i["expected"] == e for i in items) for e in ("ANSWER", "ABSTAIN")}
    out = {"version": "retrieval_gold_v2", "review_status": "developer-written, NOT clinician reviewed", "counts": counts, "items": items}
    path = Path("evaluation/datasets/retrieval_gold_v2.json")
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {path}: {counts}")


if __name__ == "__main__":
    main()
