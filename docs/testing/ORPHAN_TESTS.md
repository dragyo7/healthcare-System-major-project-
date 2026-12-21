# Test files outside the runner and CI (2026-12-22, DEC-100)

Static check only: none of these was run. `stale` means the file names something that no longer exists
(the removed `prescription_module`, the old 5174/5175 apps, a missing script) or calls the dev port 5000 without
`TEST_EXPRESS_PORT`. `ok-static` means no such sign, not that it passes. Files used by `tests/run_all_tests.js`
or `scripts/ci_integration.sh` are not listed. Per the owner's rule, nothing here was deleted.

## Stale (9)

| Last commit | File | Why |
|---|---|---|
| 2026-10-15 | `scratch/test_doctor_patient_context_and_isolation.js` | hardcoded-5000(dev-port) |
| 2026-10-15 | `scratch/test_final_readiness_audit.js` | hardcoded-5000(dev-port) |
| 2026-10-15 | `scratch/test_patient_greeting_regression.js` | hardcoded-5000(dev-port) |
| 2026-10-15 | `scratch/test_phase3_patient_queries.js` | hardcoded-5000(dev-port) |
| 2026-10-15 | `scratch/test_phase4_multilingual_matrix.js` | hardcoded-5000(dev-port) |
| 2026-10-15 | `scratch/verify_complete_cross_role_journey.js` | hardcoded-5000(dev-port) |
| 2026-10-15 | `scratch/verify_patient_live_scenarios.js` | hardcoded-5000(dev-port) |
| 2026-10-25 | `scratch/test_appointment_concurrency_and_conflicts.js` | hardcoded-5000(dev-port) |
| 2026-12-16 | `scratch/test_live_e2e_verification.js` | hardcoded-5000(dev-port) |

## No stale sign (91), oldest first

- 2026-10-13 `scratch/cleanup_transient_test_records.js`
- 2026-10-13 `scratch/test_aarav_pass.js`
- 2026-10-13 `scratch/test_backup_and_recovery.js`
- 2026-10-13 `scratch/test_patient_signup_and_loop.js`
- 2026-10-13 `scratch/test_phase0_regression.js`
- 2026-10-13 `scratch/test_phase1_disposable_bola.js`
- 2026-10-13 `tests/benchmark_cds_latency.js`
- 2026-10-15 `scratch/test_patient_rag_workflow_comprehensive.js`
- 2026-10-15 `scratch/test_patient_registration_validation.js`
- 2026-10-15 `scratch/test_phase1_security_and_regression.js`
- 2026-10-15 `scratch/test_prescription_screening_latency.js`
- 2026-10-22 `scratch/test_consent_regression_suite.js`
- 2026-10-22 `scratch/verify_primary_db_intact.js`
- 2026-10-22 `tests/integration/test_doctor_profile_integration.js`
- 2026-10-22 `tests/integration/test_patient_selector_search.js`
- 2026-10-22 `tests/integration/test_prescription_idempotency_robust.js`
- 2026-10-22 `tests/integration/test_receptionist_add_doctor.js`
- 2026-10-22 `tests/test_database_safety_foundation.js`
- 2026-10-22 `tests/test_migration_safety_orchestrator.js`
- 2026-10-25 `scratch/test_appointment_lifecycle_e2e.js`
- 2026-10-25 `scratch/test_harness_negative_matrix.js`
- 2026-10-25 `scratch/verify_e2e_10_scenarios.js`
- 2026-12-16 `scratch/inspect_test_users.js`
- 2026-12-16 `scratch/patch_emergency_test.js`
- 2026-12-16 `scratch/start_test_backend.js`
- 2026-12-16 `scratch/test_account_appointment_and_cds_flow.js`
- 2026-12-16 `scratch/test_adversarial_allergy_bypass.js`
- 2026-12-16 `scratch/test_authenticated_portal_candidate_optin.js`
- 2026-12-16 `scratch/test_baseline_rollback.js`
- 2026-12-16 `scratch/test_batch2_authenticated_portal.js`
- 2026-12-16 `scratch/test_chatbot_reliability_suite.js`
- 2026-12-16 `scratch/test_consent_end_to_end_audit.js`
- 2026-12-16 `scratch/test_deployment_readiness_holdout.js`
- 2026-12-16 `scratch/test_disposable_migration_replay.js`
- 2026-12-16 `scratch/test_doctor_direct_registration_e2e.js`
- 2026-12-16 `scratch/test_doctor_metrics_e2e.js`
- 2026-12-16 `scratch/test_fresh_holdout_audit.js`
- 2026-12-16 `scratch/test_identity_receptionist_directory_e2e.js`
- 2026-12-16 `scratch/test_multi_turn_and_multilingual_matrix.js`
- 2026-12-16 `scratch/test_multilingual_independent_audit.js`
- 2026-12-16 `scratch/test_new_questions_after_repairs.js`
- 2026-12-16 `scratch/test_new_questions_baseline_before.js`
- 2026-12-16 `scratch/test_password_reset_flow.js`
- 2026-12-16 `scratch/test_patient_credential_security_audit.js`
- 2026-12-16 `scratch/test_priority1_post_discharge.js`
- 2026-12-16 `scratch/test_priority2_unified_prescription_gate.js`
- 2026-12-16 `scratch/test_priority3_staff_authorization.js`
- 2026-12-16 `scratch/test_priority4_patient_semantics.js`
- 2026-12-16 `scratch/test_priority5_dashboard_metrics.js`
- 2026-12-16 `scratch/test_priority7_multilingual_and_appointments.js`
- 2026-12-16 `scratch/test_procedure_and_formulation_authenticated.js`
- 2026-12-16 `scratch/test_ps_compliance_doctor_cds_and_rx.js`
- 2026-12-16 `scratch/test_receptionist_direct_signup_e2e.js`
- 2026-12-16 `scratch/test_reliability_full_portal.js`
- 2026-12-16 `scratch/test_safety_preflight.js`
- 2026-12-16 `scratch/test_staff_security_gap.js`
- 2026-12-16 `scratch/test_supabase_google_oauth_and_staging.js`
- 2026-12-16 `scratch/test_unseen_holdout_suite.js`
- 2026-12-16 `scratch/verify_db_safety_detail.js`
- 2026-12-16 `scratch/verify_ocr_browser_e2e.js`
- 2026-12-16 `tests/integration/test_consultation_endpoints.js`
- 2026-12-20 `tests/test_prescription_save_safety.js`
- 2026-12-22 `tests/android/flows/01_auth.js`
- 2026-12-22 `tests/android/flows/02_session.js`
- 2026-12-22 `tests/android/flows/02b_after_relaunch.js`
- 2026-12-22 `tests/android/flows/02c_login_then_kill.js`
- 2026-12-22 `tests/android/flows/03_token_expiry.js`
- 2026-12-22 `tests/android/flows/04_signup_reset.js`
- 2026-12-22 `tests/android/flows/04b_password_reset.js`
- 2026-12-22 `tests/android/flows/05_pharmacist_signup.js`
- 2026-12-22 `tests/android/flows/06_pharmacist_access.js`
- 2026-12-22 `tests/android/flows/07_patient_tour.js`
- 2026-12-22 `tests/android/flows/07b_history_symptom.js`
- 2026-12-22 `tests/android/flows/08_patient_booking.js`
- 2026-12-22 `tests/android/flows/09_cds_probe.js`
- 2026-12-22 `tests/android/flows/10_clinical_queries.js`
- 2026-12-22 `tests/android/flows/10b_allergy_banner.js`
- 2026-12-22 `tests/android/flows/11_patient_assistant.js`
- 2026-12-22 `tests/android/flows/12_doctor_prescription.js`
- 2026-12-22 `tests/android/flows/13_receptionist_register.js`
- 2026-12-22 `tests/android/flows/14_receptionist_schedule.js`
- 2026-12-22 `tests/android/flows/15_discharge.js`
- 2026-12-22 `tests/android/flows/16_knowledge.js`
- 2026-12-22 `tests/android/flows/17_android_checks.js`
- 2026-12-22 `tests/android/flows/18_session_survives_storage_loss.js`
- 2026-12-22 `tests/android/flows/cds_lib.js`
- 2026-12-22 `tests/android/flows/common.js`
- 2026-12-22 `tests/android/flows/tour.js`
- 2026-12-22 `tests/android/operator_setup.js`
- 2026-12-22 `tests/android/ui_driver.js`
- 2026-12-22 `tests/integration/test_prescription_ocr_live.js`
