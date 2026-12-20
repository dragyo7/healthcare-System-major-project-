"""The quoting answerer must never use another drug's passage, and must refuse unknown names."""
from cds_module.label_answerer import LabelAnswerer


def chunk(cid, section, text, drug="", topic="", also=()):
    return {"chunk_id": cid, "drug_name": drug, "topic_name": topic, "also_called": list(also), "section": section,
            "title": f"{drug or topic} - {section}", "raw_passage": text, "text": f"{drug or topic}: {text}",
            "official_label": drug or topic, "url": "u"}


class FirstK:
    def rerank(self, query, candidates, top_k):
        return candidates[:top_k]


CHUNKS = [
    chunk("w1", "Contraindications", "Warfarin is contraindicated in pregnancy.", "Warfarin"),
    chunk("w2", "Dosage & Administration", "Individualize the warfarin dose.", "Warfarin"),
    chunk("l1", "Dosage & Administration", "Start losartan at 50 mg daily for diabetes or blood pressure.", "Losartan"),
    chunk("c1", "Dosage & Administration", "Lithium carbonate starting dose.", "Lithium Carbonate"),
    chunk("t1", "Symptoms", "High fever and rash.", topic="Dengue"),
    chunk("t2", "Overview", "A cancer of white blood cells.", topic="Acute Lymphocytic Leukemia", also=["ALL"]),
    # ordinary question words, so a refusal is caused by the unknown name and nothing else
    chunk("v1", "Overview", "contraindications symptoms starting capital France", topic="Vocabulary"),
]
A = LabelAnswerer(CHUNKS, FirstK(), {"Coumadin": "Warfarin"})


def ids(q):
    return [c["chunk_id"] for c in A.answer(q)["quotes"]]


def test_quotes_only_the_named_drug():
    assert ids("What are the contraindications of Coumadin?") == ["w1"]
    assert ids("What is the dose of losartan?") == ["l1"]
    assert ids("lithium dose") == ["c1"]
    assert ids("What are the symptoms of dengue?") == ["t1"]


def test_refuses_unknown_and_unnamed():
    for q in ["What is the starting dose of zombiazole?", "Can I take zombiazole with warfarin?",
              "What is the dose of gliclazide?", "What is the capital of France?", "Is all of this safe?"]:
        assert A.answer(q)["abstained"], q


def test_missed_dose_is_never_guessed():
    assert A.answer("What if I miss a dose of warfarin?")["abstained"]


def test_side_effects_quote_the_common_ones_and_their_table():
    chunks = [
        chunk("a-c0", "Adverse Reactions", "Rare post-marketing side effects: gynecomastia.", "Amlodipine"),
        chunk("a-c1", "Adverse Reactions", "The most commonly reported side effects are as follows:", "Amlodipine"),
        chunk("a-c2", "Adverse Reactions", "Edema | 10.8 Dizziness | 3.4", "Amlodipine"),
        chunk("a-c3", "Adverse Reactions", "Other events: jaundice.", "Amlodipine"),  # >3: no whole-section quote
        chunk("m-c0", "Adverse Reactions", "Lactic acidosis has been reported.", "Metformin"),
    ]
    a = LabelAnswerer(chunks, FirstK())
    assert [c["chunk_id"] for c in a.answer("What are the side effects of amlodipine?")["quotes"]] == ["a-c1", "a-c2"]
    # No passage names the common reactions: rank the section as before.
    assert [c["chunk_id"] for c in a.answer("metformin side effects")["quotes"]] == ["m-c0"]
