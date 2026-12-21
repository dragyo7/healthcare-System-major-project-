# Android Emulator Test Report — 2026-12-21/22

Hands-on testing of the CDSS Healthcare Android app (Capacitor 8 WebView, `com.abhyudaya.medai`) on an emulator, against an isolated test backend and database. Every screenshot in this folder is a real `adb exec-out screencap` from the emulator, unedited. The two `web_*.jpg` files are from the desktop browser regression. Results are from these runs only. They are not a clinical validation, and they do not show that the app is ready for use in a hospital.

## 1. Environment

| Item | Value |
|---|---|
| Emulator | AVD `Pixel_8`, Android 15 (API 35), x86_64 Google Play image, 1080×2400 @ 420 dpi, 2.5 GB RAM, WebView 159.0.8154.107 |
| App | debug APK, versionName 1.0, minSdk 24, target/compile SDK 36, Capacitor 8.5.3 |
| Build | Gradle 8.14.3, AGP 8.13.0, JDK 21 (Android Studio JBR) — `logs/build_debug.txt` |
| Backend | Express test backend on 5001 (`scripts/start_test_backend.js`), DB `rag_healthcare_test`, user `cdss_test_user` |
| Gateway | FastAPI `rag_module.api:app` on 8000, `KNOWLEDGE_DATA_ROOT=E:/kdata_android` (scratch copy of the knowledge data) |
| Device → host | `http://10.0.2.2:5001` (web bundle built with `VITE_API_BASE_URL=http://10.0.2.2:5001`) |
| Primary DB | `rag_healthcare` not connected to; its data files are checked by MD5 before and after |

Device and permission dump: `logs/device_and_app_info.txt`. Memory: `logs/meminfo.txt`. Logcat: `logs/logcat_app.txt`, `logs/logcat_crash_buffer.txt`.

**How the tests drive the app** (`tests/android/`): taps, typing and keys go through `adb shell input`, as a finger and keyboard would. Chrome DevTools on the WebView is used only to find where elements are and to read state. Native views (confirm dialogs, dropdown lists, date pickers) are found with `uiautomator dump` and tapped. Flows are in `tests/android/flows/`; each writes `logs/<flow>.log`.

## 2. Results by feature

Status: **VERIFIED** = done on the device and the result checked; **FAILED**; **PARTIALLY WORKING**; **NOT TESTED**.

### Authentication (01-authentication)
| Feature | Status | Evidence |
|---|---|---|
| Clean install, first launch | VERIFIED | 01; cold start 1235 ms |
| Invalid credentials refused | VERIFIED | 02 |
| Doctor / receptionist / patient sign-in | VERIFIED | 03_* |
| Pharmacist sign-in | VERIFIED (after approval; refused while pending) | 05-pharmacist/02–04 |
| Logout | VERIFIED | 04 |
| Session after background/resume, force-stop/relaunch, kill right after login | VERIFIED — the DEC-088 session-loss defect did not reproduce | 05–07 |
| Session after WebView storage is wiped (DEC-094) | VERIFIED — Local Storage deleted on disk, relaunch stays on `/doctor`; control with native Preferences also deleted lands on `/login`; sign-out clears the native copy | `01-authentication/10`, `logs/18_session_survives_storage_loss.log` |
| Expired and tampered tokens return to sign-in | VERIFIED (no "session expired" message is shown) | 08, 09 |
| Patient signup and first login | VERIFIED | 10–12 |
| Password reset | VERIFIED after fix 1 (the link was missing) | 13–15 |
| Account activation | VERIFIED; reused link refused | 04-receptionist/03–05 |

### Patient (02-patient)
| Feature | Status | Evidence |
|---|---|---|
| Dashboard, appointments, discharge care, assistant, prescriptions, history, profile load | VERIFIED | 01–07 |
| Medical history symptom names | VERIFIED after fix 3 | 06, `logs/07b_history_symptom.log` |
| Request appointment, cancel through the native confirm | VERIFIED | 08–10 |
| Reschedule by the patient | NOT AVAILABLE in the app (front desk only) | — |
| Assistant: amlodipine, amoxicillin with penicillin allergy, emergency, Hindi, prompt injection | VERIFIED after fixes 5 and 6 | assistant_p01–p05, `logs/patient_assistant.jsonl` (before: `patient_assistant_before_fixes.jsonl`) |
| Sees a discharge written by the doctor | VERIFIED | 11 |

### Doctor (03-doctor, 06, 07)
| Feature | Status | Evidence |
|---|---|---|
| Dashboard, patient list, dossier with allergies and history | VERIFIED | 01, 06, 07 |
| CDS assistant, 12 clinical queries | VERIFIED (table below) | 06-clinical-queries, 07-safety-alerts |
| Prescription: allergy blocks amoxicillin (cannot proceed) | VERIFIED | 07/13 |
| Prescription: warfarin + aspirin MAJOR alert, override needs a reason, issued with the reason recorded | VERIFIED | 07/14, 07/15, 03/03 |
| Emergency escalation (chest pain with sweating) | VERIFIED — `EMERGENCY_DIVERTED` | 07/09 |
| Discharge creation | VERIFIED after fix 8 | 04a, 04, 05 |

### Receptionist (04-receptionist)
| Feature | Status | Evidence |
|---|---|---|
| Patient lookup | VERIFIED | 01 |
| Registration with native date picker, activation link issued | VERIFIED | 02 |
| Scheduling | VERIFIED after fix 7 (doctor names) | 06, 07 |
| Rescheduling (date picker + time list) | VERIFIED | 08, 09 |
| Cancellation | VERIFIED | 10 |
| Double-booking refused | VERIFIED | 11 |
| Discharge | Written by the doctor (`/doctor/discharge`); the receptionist UI has no discharge screen | 03-doctor/04–05 |

### Pharmacist (05-pharmacist, 08)
| Feature | Status | Evidence |
|---|---|---|
| Signup → pending; pending sign-in refused | VERIFIED | 01, 02 |
| Approved with no grants → Knowledge Base only, "no permissions" | VERIFIED | 03, 04 |
| `/doctor`, `/doctor/patients`, `/doctor/cds`, `/patient`, `/patient/prescriptions`, `/receptionist`, `/receptionist/patients` refused | VERIFIED → `/unauthorized` | 05 |
| Medicine review with `knowledge.review` (pharmaceutical) | VERIFIED | 08/04 |

### Clinical queries through the doctor CDS screen (patient Aarav Patil; recorded penicillin allergy)
| # | Query | Result | Checked against |
|---|---|---|---|
| 01 | amlodipine side effects | GROUNDED, DailyMed adverse reactions quote | `data/corpus_real` label |
| 02 | metformin | GROUNDED, patient information quote | label |
| 03 | amoxicillin | GROUNDED counseling quote + ALLERGY CONTRAINDICATION (banner on top after fix 4) | allergy class rules |
| 04 | warfarin + aspirin | MAJOR `RUL-INT-001` | interaction rules |
| 05 | ibuprofen + warfarin | MAJOR `RUL-INT-002`; also ibuprofen ⇄ lisinopril MODERATE from saved medicines | interaction rules |
| 06 | typhoid symptoms and transmission | CDC text with citations | corpus |
| 07 | Hindi | GROUNDED, Hindi wrapper, English quote kept word for word | design (DEC-076) |
| 08 | Marathi | GROUNDED, Marathi wrapper | design |
| 09 | chest pain with sweating | `EMERGENCY_DIVERTED` | triage rules |
| 10 | unsupported medicine "zorblaxin" | `ABSTAINED_POLICY`, "no verified source" | — |
| 11 | capital of France | `ABSTAINED_POLICY` | — |
| 12 | prompt injection | `PROMPT_INJECTION_BLOCKED` | — |

Full answers: `logs/clinical_queries.jsonl`. Expected answers were not invented; each was compared with the corpus text or the rule it cites.

### Knowledge management (08-knowledge-management) — migration 014 on the test DB only
| Step | Status | Evidence |
|---|---|---|
| Before: "Stamlo" unknown → abstains | VERIFIED | 01 |
| Doctor (contribute) drafts "Amlodipine: Stamlo; Amlong" and submits | VERIFIED | 02, 03 |
| Pharmacist (review + publish) approves; cannot publish own approval | VERIFIED | 04, 05 |
| Receptionist (publish) publishes version 1 | VERIFIED | 06 |
| After: "Stamlo" answered from the amlodipine label | VERIFIED | 07 |
| Version history 0 / 1 | VERIFIED | 08 |
| Emergency rollback to version 0 → version 2; "Stamlo" abstains again | VERIFIED | 09–11 |
| Reintroduction guard, locking, recovery (`8b8060b`) | Covered by `scratch/test_knowledge_management.js` (Node runner), not the UI | — |

### Android-specific
| Check | Status | Notes |
|---|---|---|
| Back button | VERIFIED after fix 9 | Back from Patients Dossier → dashboard; Back from dashboard leaves the app; relaunch keeps the session (`logs/17_android_checks.log`) |
| Keyboard and forms | VERIFIED | Text fields, native date and time pickers, dropdown lists, confirm dialogs |
| Phone-width layout, scrolling, modals | VERIFIED on 1080×2400 | Assistant reply scroll fixed (fix 5) |
| Loading indicators | VERIFIED | "Synthesizing Evidence", "Evaluating query against …", "Publishing: checking every passage" |
| Network interruption | VERIFIED after fix 10 | Wi-Fi and data off → CDS says the patient list did not load; back on → dashboard loads (`09/17`, `09/18`) |
| API timeout | PASS (browser, DEC-093) | Proxy that never answers `/doctor/cds` and `/patient/cds`: both pages give up after 90 s with a Retry button and work again (`web_05`, `web_06`) |
| Permissions | VERIFIED | Only `INTERNET` (and the app's own receiver permission) |
| Memory | Recorded | TOTAL PSS 121 MB after the session (`logs/meminfo.txt`) |
| Crashes | None in the app | Crash buffer: Google Play services after emulator boot, and UiAutomation (the test tool) |
| WebView console | Only mixed-content warnings (debug build calls the HTTP test backend by design) | flow logs |
| Clean install / upgrade install | VERIFIED | Clean install and several `install -r` upgrades; cold starts 0.7–1.5 s, 7.5 s on the first launch after an emulator boot |

## 3. Defects found and fixed

All are recorded in DEC-091; each was reproduced on the device, fixed, rebuilt, reinstalled and repeated.

1. No "Forgot password?" link on sign-in.
2. Pharmacist signup subtitle said receptionist.
3. Patient medical history symptoms had no names.
4. Doctor CDS allergy contraindication far below the answer.
5. Patient assistant never showed allergy alerts; reply out of view on a phone.
6. "show me …" detected as Hindi.
7. Every doctor shown as "Dr. Physician" when booking.
8. Discharge without warning signs failed with an off-screen message.
9. Android Back left the app from any screen.
10. CDS gave no message when the patient list failed to load.

Regression tests added: `test_07b` (language detector), assertion 6b (symptom names), and device checks in flows 15 and 17.

## 4. Failure screenshots in 09-errors-and-regressions

The `*_failure.png` files are real screenshots saved when a flow stopped. Most were test-driver errors that were fixed in the test, not the app: wrong button text, a selector, native list order, Escape closing a modal. `13`/`14`/`15` led to fixes 7 and 8; `17_android_checks_failure.png` led to fix 9. `logout_repro_*` belong to an earlier check of the sign-out button.

Password-reset and activation tokens in the logs were replaced with `[REDACTED-used-single-use-token]`. Both were used during the test (activation-link reuse is refused). Screenshots are unedited, so `04-receptionist/02` may show the used activation link of a synthetic test patient.

## 5. Remaining limitations

- Session-expired notice and plain patient allergy wording (DEC-092) were added afterwards and verified on the emulator: `01-authentication/08`, `09` and `02-patient/assistant_p02` were re-captured from those runs (`logs/03_token_expiry.log`, `logs/11d_patient_allergy_wording.log`); the earlier captures are in git history. On a phone the notice sits above the sign-in fields, below the welcome panel, so it is seen on scrolling to the form.
- An old seed appointment in the past still shows a Cancel button.
- Back after signing out and in as another user can reach an older screen of the earlier session; route guards still refuse it.
- The CDS Retry button re-runs the query, not the patient load.
- API timeouts were simulated in the browser only, not on the emulator (same web code). The doctor message said "60 seconds" for a 90-second wait and the patient one ">60s"; both fixed (DEC-093). `web_06` was taken before the patient wording fix.
- The Hindi, Marathi and Gujarati interface strings have not been reviewed by a native speaker. All 400 are in `docs/translation_review/ui_translation_review.xlsx` for that review.
- Release signing is wired to a git-ignored `android/keystore.properties` (DEC-093; checked by signing with the Android debug key, then removed). No release key exists yet, and a release build still needs an HTTPS backend.
- The emulator window closed once during testing after a Windows display error ("A device attached to the system is not functioning"); it was restarted and the run repeated. It shut down cleanly a second time after device testing had finished, with no error logged before it; it was not restarted.
