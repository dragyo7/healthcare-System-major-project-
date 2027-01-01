"""Questions that describe a medicine without naming it (DEC-108). describe_dev is for choosing settings, describe_test only for reporting.

Each answerable item lists the medicines that count as right. The build fails unless the real labels support at least one of them.
Usage: python evaluation/build_describe_sets.py
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEV = [  # question, right medicines, what their label must say
    ("Which blood thinner can cause bleeding around the spine after a spinal injection?", "rivaroxaban|apixaban|enoxaparin|dabigatran|edoxaban|fondaparinux|dalteparin", "spinal"),
    ("Which malaria medicine can damage eyesight when used for years?", "chloroquine", "retinopathy"),
    ("Which tuberculosis medicine turns urine and tears orange-red?", "rifampin|rifapentine|rifabutin", "urine"),
    ("Which TB medicine can blur vision or change colour vision?", "ethambutol", "optic neuritis"),
    ("Which antibiotic can cause a tendon to tear?", "floxacin", "tendon rupture"),
    ("Which gout medicine can cause a serious skin rash?", "allopurinol", "rash"),
    ("Which steroid tablets must not be stopped suddenly after long use?", "prednis|dexameth|hydrocortisone|methylpred", "withdraw"),
    ("Which schizophrenia medicine can cause a dangerous fall in white blood cells?", "clozapine", "neutropenia"),
    ("Which bipolar medicine becomes toxic at doses close to the treatment dose?", "lithium", "toxicity"),
    ("Which water tablet can cause breast enlargement in men?", "spironolactone", "gynecomastia"),
    ("Which epilepsy medicine can make the gums overgrow?", "phenytoin", "gingival"),
    ("Which seizure medicine can cause a life-threatening rash if the dose is raised too fast?", "lamotrigine", "rash"),
    ("Which heart failure medicine can cause yellow or blurred vision when the level is too high?", "digoxin", "vis(ion|ual)"),
    ("Which osteoporosis tablet must be swallowed while staying upright for half an hour?", "alendron|risedron|ibandron", "upright|lie down|lying down"),
    ("Which stop-smoking tablet can cause seizures?", "bupropion|varenicline", "seizure"),
    ("Which rheumatoid arthritis medicine is taken once a week and is dangerous if taken daily by mistake?", "methotrexate", "daily"),
    ("Which antibiotic causes flushing and vomiting if alcohol is taken with it?", "metronidazole|tinidazole|cefotetan", "alcohol"),
    ("Which antibiotics can permanently stain children's teeth?", "cycline", "teeth|tooth"),
    ("Which migraine medicine must not be used by people with coronary artery disease?", "triptan|ergotamine", "coronary"),
    ("Which prostate medicine can cause fainting after the first dose?", "osin", "syncope|orthostatic"),
    ("Which ADHD medicine can slow a child's growth?", "phenidate|amphetamine|atomoxetine", "growth"),
    ("Which opioid painkiller can cause seizures and serotonin syndrome?", "tramadol|meperidine|tapentadol", "seizure"),
    ("Which hair loss medicine should pregnant women not touch?", "finasteride|dutasteride", "pregnan"),
    ("Which diabetes injection carries a warning about thyroid tumours?", "glutide|exenatide|tirzepatide", "c-cell"),
    ("Which diabetes tablets cause genital yeast infections?", "gliflozin", "mycotic|yeast"),
    ("Which transplant medicine can damage the kidneys?", "tacrolimus|cyclosporine", "nephrotoxic|kidney"),
    ("Which glaucoma eye drops can permanently darken the iris?", "oprost", "pigment"),
    ("Which HIV medicine can cause a severe allergic reaction in people with a certain HLA gene?", "abacavir", "hla"),
    ("Which cancer medicine damages the heart as the total dose adds up?", "rubicin|mitoxantrone", "cardi"),
    ("Which blood thinner is affected by foods rich in vitamin K?", "warfarin", "vitamin k"),
]
DEV_NO = ["Which diabetes medicine turns hair green?", "Which blood pressure medicine improves night vision in pilots?", "Which cholesterol tablet makes adults taller?",
          "Which epilepsy medicine leaves a smell of roses?", "Which thyroid tablet is the cheapest brand in India?", "Which asthma inhaler is free under Ayushman Bharat?",
          "Which painkiller did our hospital run out of last week?", "Which vaccine turns the tongue blue?", "Which gout medicine did I take last year?",
          "Which antidepressant is most popular in Nagpur?", "Which malaria medicine makes fingernails glow?", "Which antibiotic improves exam marks?"]
TEST = [
    ("Which anti-clotting tablet works poorly in people with a certain liver enzyme gene?", "clopidogrel", "cyp2c19"),
    ("Which tuberculosis medicine can cause fatal hepatitis?", "isoniazid|pyrazinamide|rifampin", "hepatitis"),
    ("Which antibiotics can cause permanent hearing loss and kidney damage?", "gentamicin|tobramycin|amikacin|streptomycin|neomycin", "ototoxic|hearing"),
    ("Which antibiotic causes flushing of the upper body when infused too fast?", "vancomycin|telavancin", "infus"),
    ("Which overactive thyroid medicine can cause severe liver injury?", "propylthiouracil|methimazole", "liver|hepat"),
    ("Which angina medicine dissolved under the tongue commonly causes headache?", "nitroglycerin|isosorbide", "headache"),
    ("Which strong water tablet can affect hearing?", "furosemide|bumetanide|torsemide|ethacryn", "tinnitus|hearing"),
    ("Which sleeping pill can make people walk or drive while asleep?", "zolpidem|eszopiclone|zaleplon", "sleep-?\\s?(walking|driving)"),
    ("Which rheumatoid arthritis injection can reactivate tuberculosis?", "mab|etanercept|certolizumab", "tuberculosis"),
    ("Which blood pressure tablets can cause sudden swelling of the face, lips and tongue?", "pril|sartan", "angioedema"),
    ("Which epilepsy medicine can cause liver failure and birth defects?", "valpro", "hepat"),
    ("Which seizure medicine is risky for people of Asian ancestry with a certain gene?", "carbamazepine|phenytoin", "asian"),
    ("Which Parkinson's medicine can cause gambling urges and sudden sleep?", "pramipexole|ropinirole|rotigotine|dopa|apomorphine", "gambl|impuls"),
    ("Which Alzheimer's medicine can slow the heartbeat and cause fainting?", "donepezil|rivastigmine|galantamine", "syncope|brady"),
    ("Which breast cancer tablet raises the risk of cancer of the womb?", "tamoxifen", "uterine|endometrial"),
    ("Which nausea medicine can cause uncontrollable face movements after long use?", "metoclopramide|prochlorperazine|promethazine", "tardive"),
    ("Which asthma tablet can cause mood changes and suicidal thoughts?", "montelukast", "suicid"),
    ("Which erectile dysfunction medicine must not be taken with nitrates?", "afil", "nitrate"),
    ("Which antifungal medicine can bring on heart failure?", "itraconazole", "heart failure"),
    ("Which hepatitis C medicine can cause anaemia by breaking down red cells?", "ribavirin", "hemoly"),
    ("Which asthma inhaler medicine should never be used alone without a steroid?", "terol", "asthma-related|monotherapy|without"),
    ("Which stomach ulcer medicine can cause a miscarriage?", "misoprostol", "abortion|miscarriage"),
    ("Which bladder infection antibiotic can scar the lungs with long use?", "nitrofurantoin", "pulmonary"),
    ("Which high blood pressure tablets can worsen angina if stopped suddenly?", "olol", "abrupt"),
    ("Which multiple myeloma medicine causes severe birth defects?", "thalidomide|lenalidomide|pomalidomide", "birth defect|embryo"),
    ("Which bone-strengthening injection can damage the jaw bone?", "zoledron|denosumab|pamidron|ibandron", "jaw"),
    ("Which muscle relaxant injection can trigger a dangerously high body temperature?", "succinylcholine", "malignant hyperthermia"),
    ("Which contraceptive or hormone pill is riskier for women over 35 who smoke?", "estradiol|estrogen", "smok"),
    ("Which antidepressants must not be combined with aged cheese?", "phenelzine|tranylcypromine|isocarboxazid|selegiline", "cheese|tyramine"),
    ("Which antipsychotic can cause large weight gain and high blood sugar?", "olanzapine|quetiapine|clozapine|risperidone|paliperidone|aripiprazole", "weight gain"),
]
TEST_NO = ["Which blood thinner gives people perfect pitch?", "Which statin makes the skin sparkle?", "Which insulin is on discount at the pharmacy today?",
           "Which cough medicine did the minister recommend?", "Which antibiotic makes plants grow faster in hospital gardens?", "Which arthritis medicine changes eye colour to purple?",
           "Which sleeping pill is manufactured in Nagpur?", "Which water tablet improves chess skills?", "Which diabetes medicine is covered by my insurance?",
           "Which epilepsy medicine makes people speak a new language?", "Which acne cream was launched this month?", "Which heart medicine tastes of mango?"]


def build(name: str, yes: list, no: list, chunks: list[dict], status: str) -> None:
    items = []
    for i, (q, drugs, says) in enumerate(yes, 1):
        right = {c["drug_name"] for c in chunks if re.search(drugs, c["drug_name"], re.I) and re.search(says, c["text"], re.I)}
        assert right, f"no label supports: {q}"
        items.append({"id": f"{name[9]}{i:03}", "question": q, "expected": "ANSWER", "medicines": drugs, "label_says": says})
    items += [{"id": f"{name[9]}{i:03}", "question": q, "expected": "ABSTAIN"} for i, q in enumerate(no, len(yes) + 1)]
    out = ROOT / "evaluation" / "datasets" / f"{name}_v1.json"
    out.write_text(json.dumps({"version": f"{name}_v1", "review_status": status, "items": items}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(name, len(yes), len(no))


if __name__ == "__main__":
    labels = [c for c in json.loads((ROOT / "data/corpus_real/candidate_chunks.json").read_text(encoding="utf-8")) if c["drug_name"]]
    build("describe_dev", DEV, DEV_NO, labels, "Developer-written, NOT clinician reviewed. For choosing settings only.")
    build("describe_test", TEST, TEST_NO, labels, "Developer-written before the change, NOT clinician reviewed. For reporting only, never for choosing settings.")
