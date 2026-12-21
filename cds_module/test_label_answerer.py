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


def test_side_effects_prefer_incidence_data_then_label_order():
    chunks = [
        chunk("c-c0", "Adverse Reactions", "Post-marketing reports: hepatitis, seizures.", "Cetirizine"),
        chunk("c-c1", "Adverse Reactions", "Table 1 lists adverse experiences in trials.", "Cetirizine"),
        chunk("c-c2", "Adverse Reactions", "Somnolence 13.7% 6.3% Fatigue 5.9% 2.6%", "Cetirizine"),
        chunk("c-c3", "Adverse Reactions", "Other rare events.", "Cetirizine"),
        # no frequencies anywhere: an unranked list, quoted in the label's own order, post-marketing last
        chunk("p-c0", "Adverse Reactions", "Postmarketing: anaphylaxis.", "Prednisone"),
        chunk("p-c1", "Adverse Reactions", "Allergic reactions; cardiovascular: edema.", "Prednisone"),
        chunk("p-c2", "Adverse Reactions", "Fluid and electrolyte: fluid retention.", "Prednisone"),
        chunk("p-c3", "Adverse Reactions", "Skin: acne.", "Prednisone"),
        chunk("v1", "Overview", "side effects hepatitis", topic="Vocabulary"),
    ]
    a = LabelAnswerer(chunks, FirstK())
    # general question: the passages that give frequencies, never the post-marketing reports
    assert [c["chunk_id"] for c in a.answer("cetirizine side effects")["quotes"]] == ["c-c2"]
    # a named effect is a specific question: the ranking decides, post-marketing included
    assert "c-c0" in [c["chunk_id"] for c in a.answer("Is hepatitis a side effect of cetirizine?")["quotes"]]
    assert [c["chunk_id"] for c in a.answer("prednisone side effects")["quotes"]] == ["p-c1", "p-c2", "p-c3"]


def test_when_to_take_quotes_the_administration_instructions():
    chunks = [chunk(f"l-c{i}", "Dosage & Administration", f"Titrate by 12.5 mcg step {i}.", "Levothyroxine") for i in range(4)]
    chunks.append(chunk("l-c4", "Dosage & Administration",
                        "Administer as a single daily dose, on an empty stomach, one hour before breakfast.", "Levothyroxine"))
    chunks.append(chunk("v1", "Overview", "should taken", topic="Vocabulary"))
    a = LabelAnswerer(chunks, FirstK())
    assert [c["chunk_id"] for c in a.answer("When should levothyroxine be taken?")["quotes"]] == ["l-c4"]
    assert "l-c4" not in [c["chunk_id"] for c in a.answer("What is the dose of levothyroxine?")["quotes"]]


def test_local_names_from_the_names_file(tmp_path):
    """A clinic adds the names its doctors use ("Name = alias; alias") without rebuilding the corpus."""
    from cds_module.label_answerer import name_aliases
    f = tmp_path / "names.txt"
    f.write_text("# comment\nLeucovorin = calcium folinate; folinic acid\nWarfarin\n", encoding="utf-8")
    assert name_aliases(f) == {"calcium folinate": "Leucovorin", "folinic acid": "Leucovorin"}
    a = LabelAnswerer(CHUNKS + [chunk("f1", "Dosage & Administration", "Leucovorin rescue dose.", "Leucovorin")],
                      FirstK(), name_aliases(f))
    assert [c["chunk_id"] for c in a.answer("What is the dose of calcium folinate?")["quotes"]] == ["f1"]


def test_british_sulph_spelling():
    a = LabelAnswerer([chunk("s1", "Dosage & Administration", "Ferrous sulfate dose.", "Ferrous Sulfate")], FirstK())
    assert [c["chunk_id"] for c in a.answer("What is the dose of ferrous sulphate?")["quotes"]] == ["s1"]


def test_ordinary_word_alias_counts_only_when_nothing_else_is_named():
    """MedlinePlus lists "Joint" as another name for cannabis; in "knee joint" it is the ordinary word."""
    chunks = [chunk("k1", "Overview", "Cannabis is a plant.", topic="Cannabis", also=["Joint", "Marijuana"]),
              chunk("o1", "Overview", "Osteoarthritis affects the knee joint.", topic="Osteoarthritis")]
    a = LabelAnswerer(chunks, FirstK(), common_words=frozenset({"joint", "knee"}))
    assert a.find_entities("treatment of osteoarthritis of the knee joint")[0] == [("topic", "Osteoarthritis")]
    assert a.find_entities("what is a joint")[0] == [("topic", "Cannabis")]
    assert ("topic", "Cannabis") in a.find_entities("is marijuana bad for osteoarthritis")[0]


def test_own_name_beats_another_topics_other_name():
    """MedlinePlus lists "Typhoid fever" under Salmonella Infections; the Typhoid Fever source page must win."""
    chunks = [chunk("s1", "Overview", "Salmonella is a group of bacteria.", topic="Salmonella Infections",
                    also=["Typhoid fever"]),
              chunk("t1", "Causes", "Typhoid spreads through contaminated food and water.", topic="Typhoid Fever")]
    a = LabelAnswerer(chunks, FirstK())
    assert a.find_entities("How is typhoid fever spread?")[0] == [("topic", "Typhoid Fever")]
    assert a.find_entities("what about salmonella infections")[0] == [("topic", "Salmonella Infections")]


def test_routes_question_wording_to_the_asked_section():
    # Found by evaluation/run_retrieval_eval.py (DEC-100): these fell through to Indications or Patient Counseling.
    assert A.sections_for("What is the most serious warning on the Rivaroxaban label?", "drug")[0][0] == "Boxed Warning"
    assert A.sections_for("Why would a doctor prescribe Finasteride?", "drug")[0] == ["Indications & Usage"]
