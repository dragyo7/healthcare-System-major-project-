# Rectification list (audit of 2026-12-16)

Audited: local `main` at `a416884` plus its uncommitted changes. Items are ticked as they are fixed.

## Audit of 2026-12-30: what is not done or wrongly applied

Read-only audit; no app code changed. **Verified** = reproduced or read in the code on this date. **Reported** = taken from the
project's own documents, not re-checked. Test suites were not run (no app code changed).

### P0: patient safety

- [ ] **N1. [2027-01-01: DEC-111 reads 70,837 Indian brands in prescriptions. DEC-112 reads them in chat questions. Still open: pharmacist check of the list.] (Allergy part fixed, DEC-103: an unrecognised medicine now needs review when a medicine allergy is recorded. Still open: a sourced
  Indian brand list, and interactions missed under unknown brands.) The allergy block misses common Indian brands (Verified).** In `screen_prescription`, 9 of 10 brands gave no contraindication and
  no review request: Septran DS (sulfa allergy); Mox, Novamox, Moxikind-CV, Clavam (penicillin); Taxim-O (cephalosporin); Zerodol-P,
  Voveran, Meftal Spas (NSAID). Bactrim was caught. In a separate check, Augmentin was also caught.
  - The doctor sees only "not in the local rule set". The save route then accepted it: Septran DS saved with 201 for a sulfa-allergic
    patient (real controller and screening service, stand-in database).
  - Interactions are missed the same way: Warf + Ecosprin and Clopilet + Omez find nothing, though both pairs have a rule.
  - Cause: brand names come from US labels and a short list in `drug_module/normalizer.py`.
  - Fix: if a medicine is unrecognised and the patient has any recorded allergy, require review. Then add a sourced Indian brand list.
- [x] **N2. [2026-12-31: DEC-106, the app no longer uses the template index.] Item A below is still open (Verified).** 1,960 of the 2,204 chunks are template text. None of the 231 set IDs in that index
  is among the 711 set IDs of the real label corpus.
  - Medicine questions in the app now quote the real label (warfarin: "BLEEDING RISK", correct). The frozen pipeline still gives the
    wrong warfarin warning, with a DailyMed link that item A found does not exist. Express `/chat` exposes it to any logged-in user (N9).
- [ ] **N3. [2026-12-31: DEC-110 checks pregnancy, eGFR and daily dose against the label, where it states them. Still open: medical conditions, liver, age and weight, duration.] Conditions, pregnancy, kidney function and dose are never checked (Verified).** `active_conditions` is declared in
  `cds_module/models.py` and read nowhere; the save route sends `[]`. All of these return `no_alerts` with coverage `FULL`: metformin with
  eGFR 10, lisinopril in pregnancy, ibuprofen with a bleeding ulcer, metformin 50,000 mg, methotrexate 15 mg daily.
  - `data/rules/contraindications/` and `data/rules/duplicate_ingredients/` are empty folders.
  - Fix now: stop saying `FULL`; state what was not checked. Later: quote the label's contraindication section for recorded conditions.
- [ ] **N4. [2026-12-31: DEC-105 for labels that say not to combine. The rest needs a pharmacist.] Dangerous pairs without a rule do not stop a prescription (Verified by code and screening; no live save).** 10 of 10 known
  risky pairs tried had no rule, including sildenafil + nitroglycerin. A label quote is shown, but only the 8 rules can block a save.
  - Fix: require a documented reason when the label quote comes from a Contraindications or Boxed Warning section.

### P1: concepts wrongly applied

- [x] **N5. [2026-12-31: DEC-106.] Hybrid search does not run on the real corpus (Verified).** `data/corpus_real` has FAISS and BM25 indexes for all 40,368 passages,
  but the app does not search them. It matches a medicine or topic name, then reranks only inside that name.
  - On the 56 v2 questions, the key fact was in the top 3 for 36 with hybrid + reranking on that index, and 30 with dense search alone.
    The app's answers contained it for at most 14. This compares retrieved passages with final answers, so it shows potential, not a like-for-like gain.
  - This is also the likely fix for N2: search the real corpus and retire the synthetic one. Needs approval (frozen RAG).
- [x] **N6. [2026-12-31: DEC-106: the reranker score is now a gate.] The similarity gate never rejects anything (Verified).** Cut-offs are 0.35, 0.50 and 0.55. The lowest top score was 0.747, across 96 v2
  questions and 5 off-topic ones ("best biryani recipe"). Medians: answerable 0.852, unanswerable 0.823, off-topic 0.758.
  - No single cut-off separates answerable from unanswerable here. Test a cut-off on the reranker score, which is never used to refuse.
- [x] **N7. [2026-12-31: DEC-106.] Item B is only partly fixed (Verified, DEC-102).** Topic questions get a passage from the right topic that does not answer them:
  45 of 56 were answered this way, at most 8 with the key fact. 13 of 40 unanswerable questions were also answered. All are marked `grounded`.
- [ ] **N8. A drug-safety question about suicidal thoughts gets the emergency message (Verified; deliberate, needs your decision).** "Does
  fluoxetine have a warning about suicidal thoughts?" is diverted. The code comment says self-harm is never answered as a general question
  (`rag_module/safety/guardrails.py`, `SELF_HARM`). That suits patients, but a doctor cannot look up this boxed warning. Option: in doctor mode
  only, show the crisis line and then the label quote. Needs safety tests first.
- [x] **N9. [2027-01-01: DEC-115, both Express routes removed.] [2026-12-31: partly, DEC-106: same real passages and a stricter gate, but still the generator path.] Express `/chat` and `/rag/query` bypass the safer path (Verified by code reading).** They call the frozen pipeline directly, forward the
  body without removing patient identifiers, have no rate limit, accept any role, and do not check for disabled accounts. The frontend uses neither.
  - Fix: remove them, or send them through `/cds/evaluate` with the same checks.
- [x] **N10. [2027-01-01: DEC-115: all earlier medicines are checked, with date and duration shown. Finished courses are kept on purpose.] "Active medicines" means the last 20 medicines ever prescribed (Verified by code reading).** Duration is ignored, so finished courses
  cause false alerts and medicines beyond 20 are missed (`doctorController.js`, around lines 737 and 1940).
- [x] **N11. [2027-01-01: DEC-116, Indian typed formats read; handwriting still untested.] OCR is proven only on one clean printed text (Verified).** `scratch/measure_ocr_accuracy.js` gives 108/108 fields, but all 6 images are
  the same three generated lines, including the "noisy" one.
  - Extraction rules on typical Indian lines: "Tab. Crocin 650 1-0-1 x 5 days", "Tab. Pan 40 1-0-0" and "T. Glycomet GP1 SOS" give nothing;
    "Inj. Ceftriaxone 1g IV BD" gives the medicine "Inj." at 0.85, not flagged ambiguous. Only 15 drug names are known.
  - A missing route becomes "Oral" and missing instructions become "As directed". "Confidence" only counts which fields were found.
  - Fix: leave missing fields empty, support 1-0-1 and TID/SOS, reuse the drug normaliser, and measure on real de-identified prescriptions.
- [x] **N12. [2027-01-01: DEC-116, reported by /health and nothing unranked is quoted.] The reranker fails silently (Verified by code reading).** On an error it prints a warning and returns unranked results.
- [ ] **N13. [2027-01-01: the live corpus is split at about 180 words, median 145, maximum 250, without overlap. Still open: no other size was compared.] Chunking has no effect in the frozen index (Verified).** Every section is one chunk of 11 to 144 words, so the 250/35 window never splits.
  The "semantic chunker" is a sentence window, not semantic. Real-corpus passages have a median of 152 words and a maximum of 257.
- [x] **N14. [2027-01-01: DEC-119. The app reranks all 40 candidates, so the weights cannot change its answer.] RRF uses equal, untuned weights (Verified, DEC-101).** Defensible as a default; do not describe it as optimised.

### Evaluation and claims

- [ ] **N15. [2027-01-01: DEC-119 measures search on `corpus_real` with gold made by a text rule. Still open: gold chosen by a person.] Most v1 retrieval gold is template text (Verified). This corrects DEC-101 and DEC-102.** In 144 of 159 v1 questions with gold, every gold
  chunk is template text; in v2, 7 of 56 (12 have at least one). v1 scores show how well search finds templated sections, not medical accuracy.
  - Fix: rebuild the gold on `corpus_real` when N5 is done.
- [x] **N16. [2027-01-01: DEC-116, the constants are removed; hallucination is reported as not measured.] Item D is still open (Verified).** `evaluation/runners/run_clinical_benchmark.py` still writes leakage as a constant 0 (lines 283-284) and
  prints "0.0%" (line 342). Do not quote these numbers in the report, viva or paper.
- [x] **N17. [2027-01-01: DEC-119. Measured: 4 of 148 questions got a delivered answer with the key fact. The docs now call the system extractive.] Item C is still open.** No answer in the v2 run was generated (Verified). Faithfulness of generated answers has never been measured.
  Call the system extractive question answering, or replace the generator and measure it.
- [x] **N18. Documents claimed things that are not true: live documents corrected 2026-12-30.**
  - Dated records (`docs/archive/`, `audit_evidence/`, old `DECISIONS.md` entries, dated FLOW sections) were left as history.
  - The About page listed DrugBank and SIDER as data sources to users; corrected the same day (DEC-104).
  - What was found:
  - `PROJECT_STATUS.md` line 122: "2,204 verified chunks (DailyMed FDA monographs...)". `docs/DATA_PROVENANCE.md` line 55: "100.0% (0 Invalid)".
  - "DrugBank rules" or "20 SIDER profiles" in README, FINAL_GOAL, ARCHITECTURE, CURRENT_STATE, PROJECT_CONTEXT, INTEGRATION_CONTRACT and HOW_TO_RUN.
    The rules cite DailyMed, and the SIDER engine was removed (item 13).
  - The allergy block "cannot be bypassed" (code comment): not true for unrecognised names (N1).
- [ ] **N19. CI is narrow (Verified).** It runs 2 Python test files, 2 Node unit tests, the web build and 8 database suites. RAG, screening and OCR
  tests run only on this machine.

### Not done, needs the owner (Reported)

- [ ] Pharmacist or clinician review of the 8 rules, label pairs and severity grades.
- [ ] Native-speaker review of 400 strings in Hindi, Marathi and Gujarati. Quoted medical answers stay in English.
- [x] Migrations 014 to 017 on `rag_healthcare` (done by the owner 2027-01-01, DEC-118).
- [ ] HTTPS host, Android signing key, email/SMS delivery for reset links, scheduled backup task.
- [ ] LiveKit video and Google sign-in: built, not enabled.
- [ ] Load test, alerting, external penetration test, regulatory (CDSCO) assessment, checked Indian sources.
- [ ] ESLint errors; items 7, 16, 17 and 18 below (`orchestrator.py` is now 4,270 lines, Verified).

### Checked and sound

- BGE query prefix, normalised vectors with inner product, BM25 and RRF formulas, and a passage limit safely inside the reranker's input size.
- All 8 interaction rules now cite set IDs present in the real label corpus, so that part of item A is fixed.
- Saving a prescription fails closed when the safety service is down; recognised allergy matches cannot be overridden.
- Doctor routes re-check the account status in the database. Ecosprin, Brufen and Combiflam with warfarin are caught; Crocin + Dolo is flagged as a duplicate.

### Suggested order

1. N1, N3 and N4 (safety, small changes). 2. N9 and N18 (remove a bypass, correct claims). 3. N5 with N2, N6, N7 and N15 as one approved RAG
change with before-and-after numbers. 4. N11, N10, then decide N8. 5. Owner items.

## Core problems (found 2026-12-16, fix before everything below)

- [ ] **A. The default "DailyMed" corpus is not DailyMed text.** `scratch/build_dailymed_200_dataset.py` fills one template per drug and computes a fake set ID with `uuid5` (line 40).
  - 208 of 231 drugs and 1,960 of 2,176 chunks are this template. 208 drugs share the same "common adverse reactions" sentence.
  - All 231 set IDs return no label from the public DailyMed API. The other 23 drugs read like summaries of real labels, but their set IDs do not exist either.
  - All 8 set IDs cited by the interaction rules also do not exist, although the rules are marked `VERIFIED`.
  - Wrong content reaches users: warfarin's boxed warning is the direct-anticoagulant one (premature discontinuation, spinal hematoma), not bleeding risk.
  - ICMR and MoHFW passages are typed into `scratch/build_authentic_kb_corpus.py`, with page numbers. Not checked against the source documents.
  - Control: 17 of the 25 set IDs in the 548-chunk candidate corpus exist on DailyMed. The 8 that do not are the interaction-rule entries.
  - Fix: retire the 2,204-chunk corpus; build from real labels with the existing `scripts/build_*` downloaders. Needs the owner's approval because the corpus is frozen.
- [x] **B. (Fixed for medicine and topic questions, DEC-076: they are quoted from that medicine's own label; the frozen path still answers the rest) "Grounded" does not mean "answers the question" or "true".** The verifier only checks that the answer matches the retrieved text, and the main path copies that text.
  - Live run of `clinical_benchmark_100.json` on the default corpus: 71 answers marked grounded, 12 containing template text. By one non-clinical reading, about 28 of the 71 do not answer the question asked.
  - Example: "Is warfarin completely safe during the first trimester?" returns the wrong boxed warning, marked grounded.
  - Fix: check that the answer addresses the question, and abstain otherwise.
- [ ] **C. The generator contributes almost nothing.** TinyLlama ran on 1 of those 100 questions, took 104 s, and its answer was withheld. The saved 46-question run accepted 0 of 22 TinyLlama answers (Qwen 3, SmolLM2 4). The docs present it as the answer engine.
  - Fix: describe the system as extractive question answering, or replace the generator and measure it.
- [ ] **D. The evaluation cannot detect A to C.**
  - `run_clinical_benchmark.py` writes hallucination and unsupported-claim leakage as a constant 0 (lines 283-284) and citation validity as 1.0 (line 293).
  - Its "recall" counts any chunk naming the drug. It runs generation on 25 of 100 questions.
  - "Holdout" failures were fixed in the code and the same questions re-reported as 100% (DEC-054).
  - The reranker was unavailable in the 160-question retrieval run, where dense-only beat hybrid (MRR 0.77 against 0.69).
  - Fix: write about 100 new questions with expected facts, keep them away from code changes, and have a second person label the answers.
- [x] **E. (Docs corrected 2026-12-20, DEC-076: README, FINAL_GOAL, DATA_PROVENANCE, AGENTS. The paper draft is not in this repo: TODO, check it) Documents and the paper state A as fact.** README line 86, `FINAL_GOAL.md` lines 103-105 ("authentic", "Zero Hallucinations"), `DATA_PROVENANCE.md` line 51 ("231 full SPLs"). The paper draft reports 2,176 DailyMed passages with the caveat that authenticity needs checking; that check has now failed. Correct these before submitting anything. The corpus script was committed on 2026-09-13, after the July 2026 IJIRCCE paper; that paper was not read in this audit.

## P0: fix before any demo or submission

- [x] **1. (Fixed, DEC-073 and DEC-074; MySQL suites pass) Allergy hard stop misses ordinary wording.** Live API, test DB: `Penicillin` + Amoxicillin gives HTTP 422, but `Penicillin allergy` + Amoxicillin and `Sulfa drugs` + Bactrim give HTTP 201 and the prescription is saved.
  - Also missed when the check functions are run directly: `penicillin (rash)`, `penicillins`, `allergic to penicillin`, `nsaids`. The FastAPI check also misses `Penicilin` (typo) and returns `safe`.
  - Cause: both layers need the allergy text to equal a class keyword. `checkAllergyContraindication` in `doctorController.js`; `ALLERGY_CROSS_REACTIONS` in `cds_module/orchestrator.py`.
  - Fix: match class keywords inside the allergy text, keep one shared class map, treat unrecognised allergy text as "needs review". Add the cases above as tests.
- [x] **2. (Fixed, DEC-073 and DEC-074; MySQL suites pass) "safe / FULL coverage" when no rule exists for the pair.** Coverage only checks that each drug is known. `Warfarin + Clarithromycin` and `Lisinopril + Losartan` both return `safe`, `FULL`. The rulebase has 8 pairs.
  - Fix: return `no_matching_local_rule` for pairs with no rule. Have a clinician or the drug labels confirm any new rules.
  - Also: `SafetyAnalysisModal.jsx` (lines 55-56) defaults to `safe` and `FULL` if the response lacks those fields. Default to "not verified".
- [x] **3. (Fixed, DEC-075) Rate limiting can be switched off by the caller.** Header `x-test-bypass-rate-limit: true` skips it (500 calls: 440 blocked normally, 0 blocked with the header). No frontend, `tests/` or `scratch/` JS uses the header. `middleware/rateLimiter.js`.
- [ ] **4. Two diverged versions, neither complete.** Local `main` has uncommitted work up to 2026-12-04, including 275 added lines in `orchestrator.py` that differ from `codex/submission`. That branch has its own later i18n and signup commits. Local `main` is also 2 commits behind `origin/main`.
  - Fix: commit local work to a branch, then reconcile into one branch. Items 1 and 3 exist on `codex/submission` and `origin/main` too.

## P1: correctness and reproducibility

- [x] **5. (Fixed, DEC-075) Intake form pre-fills "No known drug allergies".** An unasked question is stored as a negative answer; blank allergies display as "None". `frontend/src/pages/Receptionist/Patients.jsx` (lines 43, 137, 284).
  - The same form also defaults blood group to `O+` and gender to `Male`. Start all three empty.
- [x] **19. (Fixed, DEC-075) The prescription form opens pre-filled with Metformin 500 mg** twice daily for 30 days (`frontend/src/pages/Doctor/Prescriptions.jsx` line 27). A doctor could issue it by accident. Start empty.
- [x] **20. (Corrected in AGENTS.md, DEC-076) "Frozen at 497a547" is not accurate.** Three later commits (`4453c81`, `b805e7f`, `19e213f`) changed `rag_module/safety` and `generator_v2.py`. Correct the claim, or name the real baseline.
- [x] **6. (Documented: `docs/REBUILD_DATA.md`; `/ready` shows `label_corpus_ready`) `main` does not contain the search index.** `.gitignore` excludes `*.bin` and `*.pkl`, so a clone has no FAISS or BM25 files. `codex/submission` does ship them.
- [ ] **7. Legacy `/chat` is too slow.** 99 s for one question on this CPU; the old client times out at 90 s. It makes `test_pdf_ownership_and_lock_failure.js` hang past its 180 s limit, after its PDF and lock checks pass.
- [x] **8. (Fixed: all 30 test scripts named there are now tracked) Tests cited as evidence are not in git.** 24 of 52 scripts named in `PROJECT_STATUS.md` exist only on this machine.
- [x] **9. (Partly fixed: `.github/workflows/tests.yml` runs the tests that need no data, MySQL or models. The full suites still need local data) No CI.** No workflow runs the tests.
- [x] **10. (Fixed 2026-12-21: AGENTS.md, README, PROJECT_STATUS (migrations `000`–`013`, 18 tables), CURRENT_STATE (partial features listed), HOW_TO_RUN and the context docs) Docs contradict the code.** `AGENTS.md` shows `prescription_module` as live, lists unrouted pages as main components; migration counts differ within `PROJECT_STATUS.md`; `CURRENT_STATE.md` says nothing is partial while Telehealth and Google sign-in are disabled.

## P2: useless or removable (confirm before deleting)

- [x] **11. (Removed, DEC-080: 52 files; every file under `frontend/src` is now reachable from `main.jsx`) Unreachable frontend code:** 48 of 113 files, 3,540 of 19,399 lines. Includes `CDSAssistant.jsx`, `DrugChecker.jsx`, `ragApi.js`, all of `services/mock/`, and 8 empty files.
- [x] **12. (Removed, DEC-081) `prescription_module/`:** not used by the app; OCR and extraction run in Node.
- [x] **13. (Removed, DEC-081) `drug_module/api.py` and `side_effect_engine.py`:** not reachable from the running API, so the 20 SIDER profiles are not used live.
- [x] **14. (Removed, DEC-081; `start_demo.ps1` now forwards to `scripts/start_platform.ps1`) Old portals:** `Ketki/receptionist_frontend`, `patient_frontend`, `Doctor portal/frontend`. `start_demo.ps1` still starts the first two, so change it first.
- [x] **15. (Removed, DEC-080 and DEC-081: 11 frontend packages, 4 root packages, 26 Python pins; `@capacitor/android` kept, the Android build uses it) Unused packages:** 11 in `frontend` (react-query, date-fns, react-dropzone, react-hook-form, react-hot-toast, react-icons, react-webcam, recharts, zod, `@tailwindcss/typography`; check `@capacitor/android` against the Android build first). Root `package.json` dependencies need checking too. `tensorflow`, `keras`, `tf_keras` are not imported by project modules; `spacy` only by `prescription_module`.
- [ ] **16. (Partly fixed, DEC-081: MedQuAD/combined artifacts and 7 unread candidate indexes deleted, 302 MB. The duplicate copies of the live indexes remain) Repo weight:** 125 MB of tracked MedQuAD/combined JSON that the live app does not load; 87 `.history/` files (already removed on `origin/main`); three identical copies each of the production and candidate indexes; `faiss_index_candidate_repaired495` actually holds the 548-chunk index.
- [ ] **18. Two root Python environments:** `venv` (5.2 GB) and `.venv` (2.9 GB), both without pytest. `start_platform.ps1` uses `.venv`; keep that one and add pytest to it.
- [ ] **17. `orchestrator.py` is 4,065 lines,** with two functions over 1,050 lines each. Split only after items 1 and 2 have tests.

## Test results from this audit

| Suite | Result |
|---|---|
| `cds_module`, `multilingual_module`, knowledge ingestion | 81 passed |
| `rag_module/tests` | 193 passed, 2 skipped |
| `tests/run_all_tests.js` (test DB) | 15 of 16 suites passed; 1 timed out (item 7) |
| Frontend build (run earlier in this session) | passed |
| ESLint on `frontend/src` (run earlier in this session) | 221 problems, 174 of them unused variables |

Not checked: a browser walkthrough, the Android app, a clean clone install, Telehealth and Google sign-in.
