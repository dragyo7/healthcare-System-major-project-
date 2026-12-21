# Rectification list (audit of 2026-12-16)

Audited: local `main` at `a416884` plus its uncommitted changes. Items are ticked as they are fixed.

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
