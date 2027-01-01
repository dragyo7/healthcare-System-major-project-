"""Guideline PDFs: keep prose word for word, never a table, a figure or damaged text."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from add_knowledge_source import pdf_sections  # noqa: E402

COVER = "Cover page\n"
PAGE = """                                                      Recommendations 9
2. Treatment

    2.1\tD o not use plain X-rays
         in babies of \u2265 35 weeks.

    yy First bullet that wraps

         onto a second line.

Dose          Weight        Volume
10 mg         2 kg          0.3 ml

    Give \ufffd 5 mg of the medicine every day to the child.

Table 4: Doses for the medicine by weight band

10 Management of Snake Bite
"""


def text_of(page):
    return "\n".join(s["text"] for s in pdf_sections(COVER + "\f" + page, 2, 2))


def test_prose_is_kept_and_wrapped_lines_are_joined():
    text = text_of(PAGE)
    assert "2.1 Do not use plain X-rays in babies of \u2265 35 weeks." in text
    assert "\u2022 First bullet that wraps onto a second line." in text


def test_tables_captions_page_numbers_and_damaged_text_are_dropped():
    text = text_of(PAGE)
    for bad in ("0.3 ml", "Table 4", "5 mg", "\ufffd", "Snake Bite", "Recommendations 9", "Cover"):
        assert bad not in text, bad


def test_heading_decides_the_section():
    assert pdf_sections(COVER + "\f" + PAGE, 2, 2)[0]["section"] == "Treatment"


def test_a_page_that_is_mostly_columns_is_dropped():
    chart = "Yes            No\nRefer now      Observe the child for one day at home.\nGive 5 mg      Wait\n"
    assert text_of(chart + "\nThis sentence sits inside a flow chart and has no context.\n") == ""


def test_a_dose_that_starts_a_line_stays_in_its_sentence():
    text = text_of("Dosing\n\n  The total dose needed is between\n  10 vials and 25 vials for an adult patient.\n")
    assert "between 10 vials and 25 vials for an adult patient." in text


def test_a_dose_sentence_that_stops_midway_is_dropped():
    assert text_of("Dosing\n\n  Give 1000 mg every 6 to\n\n  Table 2: Doses for adults\n") == ""


def test_bullets_go_when_their_lead_in_was_dropped():
    page = "First aid\n\n  Do \ufffd not do any of these things:\n\n    yy Cut the wound with a sharp blade.\n\n  Keep the patient calm and still.\n"
    assert text_of(page) == "Keep the patient calm and still."


def test_a_bracket_inside_a_heading_is_not_a_list_number():
    page = "Anti Snake Venom (ASV) Therapy\n\n  Give the full dose without any delay at all.\n"
    assert pdf_sections(COVER + "\f" + page, 2, 2)[0]["heading"] == "Anti Snake Venom (ASV) Therapy"


def test_a_sentence_cut_by_a_blank_line_is_joined_again():
    page = "Choice of antibiotic\n\n  yy Amoxicillin-clavulanate is recommended as first therapy for\n\n     ABRS in adults.\n"
    assert "first therapy for ABRS in adults." in text_of(page)


def test_a_letter_split_from_its_word_is_repaired_but_a_real_a_is_kept():
    text = text_of("Culture\n\n  4.3.4 b.\tS\a end a deep tissue specimen to assess it. A specimen helps.\n\n  4.2.2a. A ssess the foot. A clinician should assess it.\n\n  4.2.3 A clinician may send vitamin C are kept.\n")
    assert "Send a deep tissue specimen to assess it. A specimen helps." in text
    assert "Assess the foot. A clinician should assess it." in text
    assert "A clinician may send vitamin C are kept." in text
