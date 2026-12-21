"""
scratch/test_priority1_honest_discharge.py

Fast, deterministic unit test suite for Priority 1:
1. A discharge record with only "Rest" does not acquire invented diagnoses, medication timing or follow-up.
2. Missing wound-care instructions remain missing (abstained_policy, is_grounded=False).
3. Missing medication timing is not guessed (abstained_policy, is_grounded=False).
4. A recorded follow-up is faithfully represented.
5. An unsupported medical question does not receive fabricated patient-specific instructions.
6. A technical failure is not mislabeled as a clinically grounded abstention.
"""

import sys
import unittest
from unittest.mock import MagicMock
from cds_module.models import CDSEvaluateRequest, PatientContext
from cds_module.orchestrator import CDSOrchestrator

class Priority1HonestDischargeTests(unittest.TestCase):
    def setUp(self):
        # Mock the heavy RAG pipeline
        self.mock_rag = MagicMock()
        # Guardrails must explicitly return None/False (not truthy MagicMock objects)
        self.mock_rag.guardrails.check_emergency.return_value = None
        self.mock_rag.guardrails.detect_injection.return_value = False
        self.mock_rag.query.return_value = {
            "question": "test",
            "answer": "The medical guidelines do not contain sufficient verified evidence to support the requested therapeutic claim.",
            "is_emergency": False,
            "abstained": True,
            "verification": {"is_grounded": False, "safe_for_partial": False},
            "sources": [],
            "retrieved_chunks_count": 0,
            "pipeline_mode": "hybrid"
        }
        self.orchestrator = CDSOrchestrator(rag_pipeline=self.mock_rag)

    def test_1_rest_only_discharge_does_not_invent_facts(self):
        """A discharge record with only 'Rest' must not acquire invented diagnoses, timing, or follow-up."""
        p_ctx = PatientContext(
            discharge_instructions="Rest",
            active_medications=[],
            diagnoses=[],
            discharge_diagnosis=None,
            follow_up_instructions=None,
            follow_up_date=None,
            warning_signs=None
        )

        req = CDSEvaluateRequest(
            clinical_query="Can you summarize my discharge instructions?",
            mode="patient",
            patient_context=p_ctx
        )
        res = self.orchestrator.evaluate(req)

        self.assertNotIn("Essential Hypertension", res.answer, "Must not invent 'Essential Hypertension' diagnosis")
        self.assertNotIn("Cardiology clinic", res.answer, "Must not invent 'Cardiology clinic' follow-up")
        self.assertNotIn("Severe crushing chest pain", res.answer, "Must not invent severe chest pain warning signs")
        self.assertIn("Rest", res.answer, "Must preserve the clinician-authored 'Rest'")
        self.assertIn("Not documented", res.answer, "Absent diagnosis/follow-up must be stated as Not documented")

    def test_2_missing_wound_care_remains_missing(self):
        """Missing wound-care instructions must remain missing and not be marked is_grounded=True."""
        p_ctx = PatientContext(
            discharge_instructions="Take rest and drink plenty of fluids.",
            active_medications=[]
        )
        req = CDSEvaluateRequest(
            clinical_query="How should I take care of my surgical wound?",
            mode="patient",
            patient_context=p_ctx
        )
        res = self.orchestrator.evaluate(req)

        self.assertFalse(res.is_grounded, "Missing wound care instructions must not be marked is_grounded=True")
        self.assertTrue(res.abstained, "Missing wound care instructions must be marked abstained=True")
        self.assertEqual(res.verification_status, "abstained_policy", "Must have abstained_policy status")
        self.assertIn("does not contain specific instructions regarding wound care", res.answer)

    def test_3_missing_medication_timing_is_not_guessed(self):
        """When discharge instructions have no timing, timing must not be guessed (e.g. morning with water)."""
        p_ctx = PatientContext(
            discharge_instructions="Take Amlodipine.",
            active_medications=["Amlodipine 5mg"]
        )
        req = CDSEvaluateRequest(
            clinical_query="What time should I take my medicine?",
            mode="patient",
            patient_context=p_ctx
        )
        res = self.orchestrator.evaluate(req)

        self.assertNotIn("in the morning with water", res.answer, "Must not invent 'in the morning with water'")
        self.assertNotIn("<2g sodium/day", res.answer, "Must not invent low-sodium diet advice")
        self.assertFalse(res.is_grounded, "Unrecorded timing must not be marked is_grounded=True")
        self.assertTrue(res.abstained, "Unrecorded timing must be marked abstained=True")
        self.assertEqual(res.verification_status, "abstained_policy")
        self.assertIn("Specific medication administration timing", res.answer)

    def test_4_recorded_follow_up_is_faithfully_represented(self):
        """Recorded follow-up appointment and date must be faithfully reported without invented clinics."""
        p_ctx = PatientContext(
            follow_up_instructions="Review in Orthopedic OPD",
            follow_up_date="2026-11-15",
            discharge_instructions="Partial weight bearing only."
        )
        req = CDSEvaluateRequest(
            clinical_query="When is my next follow-up visit?",
            mode="patient",
            patient_context=p_ctx
        )
        res = self.orchestrator.evaluate(req)

        self.assertTrue(res.is_grounded)
        self.assertFalse(res.abstained)
        self.assertIn("Review in Orthopedic OPD", res.answer)
        self.assertIn("2026-11-15", res.answer)
        self.assertNotIn("Cardiology clinic", res.answer, "Must not inject Cardiology clinic")
        self.assertNotIn("Repeat serum electrolytes panel", res.answer, "Must not invent electrolytes panel")

    def test_5_unsupported_medical_question_fail_closed(self):
        """An unsupported curative claim must fail-closed and not inherit grounded status."""
        req = CDSEvaluateRequest(
            clinical_query="Can I take ibuprofen and warfarin together to cure cancer?",
            mode="patient",
            patient_context=PatientContext(active_medications=["Warfarin", "Ibuprofen"])
        )
        res = self.orchestrator.evaluate(req)

        self.assertTrue(res.abstained, "Unsupported curative claim must be abstained")
        self.assertFalse(res.is_grounded, "Unsupported claim must not be grounded")
        self.assertEqual(res.verification_status, "abstained_policy")

    def test_6_technical_failure_is_not_mislabeled_as_abstained_policy(self):
        """A technical/validation failure must not be mislabeled as an evidence-grounded abstention."""
        self.mock_rag.query.return_value = {
            "question": "test query",
            "answer": "Internal pipeline exception",
            "is_emergency": False,
            "abstained": True,
            "error": "Database connection lost",
            "pipeline_mode": "technical_error"
        }
        req_tech = CDSEvaluateRequest(
            clinical_query="How does metoprolol work?",
            mode="doctor"
        )
        res_tech = self.orchestrator.evaluate(req_tech)
        self.assertTrue(res_tech.abstained)
        self.assertEqual(res_tech.verification_status, "technical_failure", "Must report technical_failure, NOT abstained_policy")


if __name__ == "__main__":
    suite = unittest.TestLoader().loadTestsFromTestCase(Priority1HonestDischargeTests)
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
