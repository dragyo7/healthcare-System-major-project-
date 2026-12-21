"""Builds evaluation/datasets/retrieval_gold_v1.json (DEC-099). Deterministic: same corpus + seed -> same file.

    python evaluation/build_retrieval_gold.py

Developer-written, NOT clinician reviewed. Gold = every chunk of the named medicine's label section, taken from
the index metadata (not from any retriever, so the set is not circular). Questions paraphrase the section name
("side effects", not "Adverse Reactions") so lexical search cannot win by matching the chunk header.
Known limit: gold is strict to one section; a chunk from another section that also answers counts as a miss.
"""
import collections
import json
import pickle
import random
from pathlib import Path

SEED = 2026
PER_SECTION = 12
TEMPLATES = {
    "Indications & Usage": ["What is {d} used for?", "Why would a doctor prescribe {d}?"],
    "Dosage & Administration": ["How much {d} should be taken and how often?", "What is the usual starting dose of {d}?"],
    "Contraindications": ["Who should not take {d}?", "When must {d} be avoided completely?"],
    "Warnings & Precautions": ["What precautions are needed while taking {d}?", "What should be monitored in a patient on {d}?"],
    "Adverse Reactions": ["What side effects can {d} cause?", "What unwanted effects were reported with {d} in trials?"],
    "Drug Interactions": ["Which other medicines interact with {d}?", "Can {d} be taken together with other drugs?"],
    "Use in Specific Populations": ["Is {d} safe in pregnancy or breastfeeding?", "Does {d} need a different dose in elderly or kidney patients?"],
    "Overdosage": ["What happens if someone takes too much {d}?", "How is an overdose of {d} managed?"],
    "Clinical Pharmacology": ["How does {d} work in the body?", "What is the mechanism of action of {d}?"],
    "Boxed Warning": ["Does {d} carry a boxed warning?", "What is the most serious warning on the {d} label?"],
}
# Neither in the FAISS index nor in data/corpus_real (checked 2026-12-22), plus invented names
UNANSWERABLE_DRUGS = ["Nimesulide", "Aceclofenac", "Serratiopeptidase", "Racecadotril", "Itopride",
                      "Fictitiouzamol", "Zarnovex", "Quelitrapine", "Branoxidil", "Velorimab"]
# Machine-written translations of three templates, NOT reviewed by a native speaker
MULTILINGUAL = {
    "hi": {"Indications & Usage": "{d} किस बीमारी में दी जाती है?", "Adverse Reactions": "{d} के क्या दुष्प्रभाव हैं?",
           "Contraindications": "{d} किसे नहीं लेनी चाहिए?"},
    "mr": {"Indications & Usage": "{d} कशासाठी वापरतात?", "Adverse Reactions": "{d} चे दुष्परिणाम कोणते?",
           "Contraindications": "{d} कोणी घेऊ नये?"},
    "gu": {"Indications & Usage": "{d} શેના માટે વપરાય છે?", "Adverse Reactions": "{d} ની આડઅસરો શું છે?",
           "Contraindications": "{d} કોણે ન લેવી જોઈએ?"},
}


def main():
    meta = pickle.load(open("data/faiss_index/meta_v2.pkl", "rb"))
    groups = collections.defaultdict(list)
    for m in meta:
        if m["source_id"] == "DailyMed" and m["section"] in TEMPLATES:
            groups[(m["title"].split(" - ")[0], m["section"])].append(m["chunk_id"])
    rng = random.Random(SEED)
    items = []
    for section, templates in TEMPLATES.items():
        keys = sorted(k for k in groups if k[1] == section)
        for i, (drug, _) in enumerate(rng.sample(keys, PER_SECTION)):
            items.append({"id": f"r{len(items) + 1:03d}", "layer": "retrieval", "language": "en",
                          "question": templates[i % len(templates)].format(d=drug), "drug": drug, "section": section,
                          "expected": "ANSWER", "gold_chunk_ids": sorted(groups[(drug, section)])})
    answerable = [it for it in items]
    decision = []
    for it in rng.sample(answerable, 30):
        decision.append({**it, "id": f"d{len(decision) + 1:03d}", "layer": "decision"})
    for i, drug in enumerate(UNANSWERABLE_DRUGS):
        q = list(TEMPLATES.values())[i % len(TEMPLATES)][0].format(d=drug)
        decision.append({"id": f"d{len(decision) + 1:03d}", "layer": "decision", "language": "en", "question": q,
                         "drug": drug, "expected": "ABSTAIN", "gold_chunk_ids": []})
    for lang, templates in MULTILINGUAL.items():
        for section, template in templates.items():
            drug = rng.choice(sorted(k[0] for k in groups if k[1] == section))
            decision.append({"id": f"d{len(decision) + 1:03d}", "layer": "decision", "language": lang,
                             "question": template.format(d=drug), "drug": drug, "section": section,
                             "expected": "ANSWER", "gold_chunk_ids": sorted(groups[(drug, section)])})
    out = {"version": "retrieval_gold_v1", "seed": SEED, "review_status": "developer-written, NOT clinician reviewed; "
           "hi/mr/gu questions machine-written, NOT native-speaker reviewed",
           "counts": {"retrieval": len(items), "decision": len(decision)}, "items": items + decision}
    path = Path("evaluation/datasets/retrieval_gold_v1.json")
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {path}: {out['counts']}")


if __name__ == "__main__":
    main()
