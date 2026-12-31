# Adding knowledge to CDSS Healthcare — guide for clinic staff

CDSS Healthcare answers medicine and health questions only by **quoting** its sources. It never writes
medical text of its own, so what it can answer is exactly what is in its sources. This guide covers the
three ways a clinic can add to them. None of them needs code changes.

Every change goes through the same steps: **add → review → publish → check**. Nothing reaches patients
or doctors until it is published.

| What you want to add | How | Rebuild needed |
|---|---|---|
| Another name for a medicine (Indian name, local spelling) | one line in `scripts/corpus_drug_names.txt` | none: restart the CDS service |
| A medicine that has a US FDA label on DailyMed | one line in `scripts/corpus_drug_names.txt` | full build |
| A disease or topic page from a trusted publisher | `scripts/add_knowledge_source.py` | `--sources` build |

## 1. Another name for a medicine

Open `scripts/corpus_drug_names.txt`, find the medicine's line and add the names after ` = `, separated by `;`:

```
Leucovorin = calcium folinate; folinic acid
```

The name on the left must be the name already in the file. Restart the CDS service (port 8000). The
answerer and the medicine-pair checker both read the names when they start.

Do not add a word that is also ordinary English (e.g. "glucose" for a dextrose injection): questions
about blood glucose would then be answered from the injection label.

## 2. A medicine with an FDA label

Add the generic name as a new line in `scripts/corpus_drug_names.txt`, optionally with ` = Indian name`. Then:

```powershell
venv/Scripts/python scripts/build_real_corpus.py
python scripts/build_interaction_evidence.py --pairs
```

The build looks the medicine up on DailyMed. If it finds no human prescription or OTC label with exactly
that ingredient, it lists the medicine under `missing` and adds nothing. Many Indian-only medicines
(e.g. domperidone, carbimazole) have no US label; they stay missing until a source with an official
label is added.

## 3. A disease or topic page

Use pages from publishers whose content you are allowed to copy (for example US government agencies such
as CDC and NIH, whose works are public domain). Record the license honestly.

```powershell
python scripts/add_knowledge_source.py https://www.cdc.gov/leptospirosis/hcp/clinical-overview/index.html --topic "Leptospirosis" --also "Weil's disease" --publisher "U.S. Centers for Disease Control and Prevention" --license "Public domain (U.S. Government work)"
```

Some sites, cdc.gov among them, refuse scripted downloads. Save the page from a browser (Save as →
"Webpage, HTML only"), then give the URL and file joined with `@`:

```powershell
python scripts/add_knowledge_source.py "https://www.cdc.gov/...index.html@C:/Downloads/page.html" --topic ... 
```

A guideline published as a PDF works the same way: save it, then add the page range after `#`. A PDF needs `--title` with its year,
and `pdftotext` on the PATH (Git for Windows includes it). Repeat the argument to take several ranges.

```powershell
python scripts/add_knowledge_source.py "https://example.gov.in/guide.pdf@C:/Downloads/guide.pdf#8-20" --title "Guideline name (2017)" --topic ...
```

Only prose is kept. Tables, flow charts, cut sentences and unreadable text are dropped, so a list or a dose schedule can lose
steps. Compare every dose, cut-off and "do not" line with the PDF, and leave out pages that lost steps. Check that the advice is
still current: DEC-107 lists seven official guidelines that were left out for these reasons.

This writes `data/knowledge_sources/<topic>.json`, with the page text split at its headings into
sections (Symptoms, Treatment, Diagnosis, Prevention, Causes, Risk Factors, Complications, Overview), the
page's own published/updated dates, the retrieval date and a fingerprint (SHA-256) of the text.

**Review the file** before publishing: check each section's text and the section it was put under. Do
not edit the text. If it is wrong, fix the page or the script and add it again. The build refuses a file
whose text no longer matches its fingerprint. Then publish:

```powershell
venv/Scripts/python scripts/build_real_corpus.py --sources
```

This re-reads the MedlinePlus topics and every source file, keeps the drug labels as they are, checks
that each passage is in its source, re-indexes, and lists the sources in
`data/corpus_real/candidate_provenance_manifest.json`. Restart the CDS service.

## 4. Check

Ask the assistant a question the new source should answer, and one it should not. The answer must quote
the new source with its link. Run `python -m pytest cds_module -q` before putting the change into use.

## Removing a source

Delete its file from `data/knowledge_sources/` (or its line from `corpus_drug_names.txt`) and rebuild
as above. Git keeps the history of every source file.
