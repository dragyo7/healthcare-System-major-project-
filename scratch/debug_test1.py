from unittest.mock import MagicMock
from cds_module.models import CDSEvaluateRequest, PatientContext
from cds_module.orchestrator import CDSOrchestrator

mock_rag = MagicMock()
mock_rag.guardrails.check_emergency.return_value = None
mock_rag.guardrails.detect_injection.return_value = False
mock_rag.guardrails.sanitize_input.side_effect = lambda q: q

orchestrator = CDSOrchestrator(rag_pipeline=mock_rag)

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
res = orchestrator.evaluate(req)
print("Pipeline mode:", res.pipeline_mode)
print("Verification status:", res.verification_status)
print("Is grounded:", res.is_grounded)
print("Abstained:", res.abstained)
print("Answer:\n", res.answer)
