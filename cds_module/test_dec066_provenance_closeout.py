"""
Focused accepted/rejected/unavailable provenance gate tests for DEC-066 closeout:
1. Patient interaction branch (_resolve_discharge_care_query / evaluate)
2. Exact reconstitution-row branch (Sub-case D3 in evaluate)
"""

from typing import Any, Dict, Optional
from cds_module.citation_verifier import CitationProvenanceVerifier, CitationVerificationOutcome
from cds_module.models import CDSEvaluateRequest, PatientContext
from cds_module.orchestrator import CDSOrchestrator


class _RejectingVerifier:
    """Stub verifier that rejects every citation."""

    def verify_and_enrich_citation(
        self, raw_citation: Dict[str, Any], passage_text: Optional[str] = None
    ) -> CitationVerificationOutcome:
        return CitationVerificationOutcome(
            is_accepted=False,
            chunk_id=str(raw_citation.get("chunk_id", "")),
            quarantine_reason="Simulated provenance rejection.",
            audit_checks={"registered_in_corpus": False},
        )


class _ExplodingVerifier:
    """Stub verifier that simulates an unavailable/broken provenance check."""

    def verify_and_enrich_citation(
        self, raw_citation: Dict[str, Any], passage_text: Optional[str] = None
    ) -> CitationVerificationOutcome:
        raise RuntimeError("Provenance registry unavailable")


class _StubGuardrails:
    def check_emergency(self, text: str) -> bool:
        return False

    def mentions_emergency(self, text: str) -> bool:
        return False

    def detect_injection(self, text: str) -> bool:
        return False


class _StubRagPipeline:
    def __init__(self):
        self.guardrails = _StubGuardrails()


class _MockReconstitutionPipeline:
    """Minimal isolated pipeline returning one Amoxicillin oral suspension reconstitution chunk."""

    def __init__(self, chunk: Dict[str, Any]):
        self.chunks = [chunk]
        self.hybrid_retriever = None


def _make_amoxicillin_chunk(chunk_id: str, text_override: Optional[str] = None) -> Dict[str, Any]:
    authentic_text = (
        "Directions for Mixing Oral Suspension: Tap bottle until all powder flows freely. "
        "Table 3. Amount of Water for Mixing for Oral Suspension\n"
        "For Oral Suspension 125 mg/5 mL\n"
        "80 mL 66 mL\n"
        "100 mL 83 mL\n"
        "150 mL 125 mL\n"
        "For Oral Suspension 250 mg/5 mL\n"
        "80 mL 59 mL\n"
        "100 mL 73 mL\n"
        "150 mL 110 mL\n"
        "After reconstitution, shake well."
    )
    return {
        "chunk_id": chunk_id,
        "drug_name": "Amoxicillin",
        "title": "Amoxicillin (Oral Suspension) - Dosage & Administration",
        "official_label": "Amoxicillin (Oral Suspension)",
        "formulation": "Oral Suspension",
        "section": "Dosage & Administration",
        "source_name": "National Library of Medicine DailyMed",
        "publisher": "U.S. National Library of Medicine / FDA",
        "canonical_url": "https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=6c7bccff-00bf-46b0-a9ee-eb27d38d7377",
        "url": "https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=6c7bccff-00bf-46b0-a9ee-eb27d38d7377",
        "text": text_override if text_override is not None else authentic_text,
    }


def _patient_lisinopril_context() -> PatientContext:
    return PatientContext(
        active_medications=["Lisinopril 10mg Oral Tablet Daily"],
        discharge_instructions="Take Lisinopril 10mg every morning with water.",
    )


def _assert_fail_closed(res) -> None:
    assert res.verification_status == "abstained_verification"
    assert res.is_grounded is False
    assert res.abstained is True
    assert res.citations == []


def test_patient_interaction_accepted_provenance():
    orch = CDSOrchestrator(rag_pipeline=object())
    res = orch._resolve_discharge_care_query(
        query_text="Can I take ibuprofen with my morning medication?",
        patient_context=_patient_lisinopril_context(),
        effective_lang="en",
        detected_lang="en",
        canon_info={"original_query": "Can I take ibuprofen with my morning medication?", "canonical_query": "Can I take ibuprofen with my morning medication?", "was_canonicalized": False, "extracted_drugs": []},
        detected_interactions=[],
        safety_alerts=[],
        active_verifier=CitationProvenanceVerifier(),
    )
    assert res is not None
    assert res.verification_status == "grounded"
    assert res.is_grounded is True
    assert res.abstained is False
    assert len(res.citations) == 1
    assert res.citations[0].chunk_id == "RUL-INT-003"
    assert res.citations[0].provenance_verified is True


def test_patient_interaction_rejected_provenance_fails_closed():
    orch = CDSOrchestrator(rag_pipeline=object())
    res = orch._resolve_discharge_care_query(
        query_text="Can I take ibuprofen with my morning medication?",
        patient_context=_patient_lisinopril_context(),
        effective_lang="en",
        detected_lang="en",
        canon_info={"original_query": "Can I take ibuprofen with my morning medication?", "canonical_query": "Can I take ibuprofen with my morning medication?", "was_canonicalized": False, "extracted_drugs": []},
        detected_interactions=[],
        safety_alerts=[],
        active_verifier=_RejectingVerifier(),
    )
    assert res is not None
    _assert_fail_closed(res)


def test_patient_interaction_unavailable_provenance_fails_closed():
    orch = CDSOrchestrator(rag_pipeline=object())
    for bad_verifier in (None, _ExplodingVerifier()):
        res = orch._resolve_discharge_care_query(
            query_text="Can I take ibuprofen with my morning medication?",
            patient_context=_patient_lisinopril_context(),
            effective_lang="en",
            detected_lang="en",
            canon_info={"original_query": "Can I take ibuprofen with my morning medication?", "canonical_query": "Can I take ibuprofen with my morning medication?", "was_canonicalized": False, "extracted_drugs": []},
            detected_interactions=[],
            safety_alerts=[],
            active_verifier=bad_verifier,
        )
        assert res is not None
        _assert_fail_closed(res)


def test_reconstitution_exact_row_accepted_provenance():
    orch = CDSOrchestrator()
    req = CDSEvaluateRequest(
        clinical_query="For a 150 mL bottle of Amoxicillin oral suspension at 250 mg per 5 mL, what volume of water is required to reconstitute it?",
        mode="doctor",
        corpus_target="candidate",
    )
    res = orch.evaluate(req)
    assert res.verification_status == "grounded"
    assert res.is_grounded is True
    assert res.abstained is False
    assert len(res.citations) == 1
    assert res.citations[0].chunk_id == "spl_6c7bccff_amoxicillin_dosage_and_administration-c4"
    assert res.citations[0].provenance_verified is True
    assert "110 ml" in res.answer.lower()


def test_reconstitution_exact_row_rejected_hash_mismatch_fails_closed():
    orch = CDSOrchestrator(rag_pipeline=_StubRagPipeline())
    tampered_chunk = _make_amoxicillin_chunk(
        "spl_6c7bccff_amoxicillin_dosage_and_administration-c4",
        text_override=(
            "Directions for Mixing Oral Suspension: Tap bottle.\n"
            "Table 3. Amount of Water for Mixing for Oral Suspension\n"
            "For Oral Suspension 250 mg/5 mL\n"
            "150 mL 999 mL\n"
            "After reconstitution, shake well."
        ),
    )
    orch._candidate_pipeline = _MockReconstitutionPipeline(tampered_chunk)
    orch._candidate_pipeline_initialized = True
    req = CDSEvaluateRequest(
        clinical_query="How much water to reconstitute Amoxicillin 250 mg/5 mL oral suspension 150 mL bottle?",
        mode="patient",
        corpus_target="candidate",
    )
    res = orch.evaluate(req)
    _assert_fail_closed(res)


def test_reconstitution_exact_row_rejected_unregistered_chunk_fails_closed():
    orch = CDSOrchestrator(rag_pipeline=_StubRagPipeline())
    unregistered_chunk = _make_amoxicillin_chunk("unregistered_amox_chunk_999")
    orch._candidate_pipeline = _MockReconstitutionPipeline(unregistered_chunk)
    orch._candidate_pipeline_initialized = True
    req = CDSEvaluateRequest(
        clinical_query="How much water to reconstitute Amoxicillin 250 mg/5 mL oral suspension 150 mL bottle?",
        mode="doctor",
        corpus_target="candidate",
    )
    res = orch.evaluate(req)
    _assert_fail_closed(res)


def test_reconstitution_exact_row_unavailable_verifier_fails_closed():
    orch = CDSOrchestrator(rag_pipeline=_StubRagPipeline())
    authentic_chunk = _make_amoxicillin_chunk("spl_6c7bccff_amoxicillin_dosage_and_administration-c4")
    orch._candidate_pipeline = _MockReconstitutionPipeline(authentic_chunk)
    orch._candidate_pipeline_initialized = True

    req = CDSEvaluateRequest(
        clinical_query="How much water to reconstitute Amoxicillin 250 mg/5 mL oral suspension 150 mL bottle?",
        mode="doctor",
        corpus_target="candidate",
    )

    # 1. Verifier returns unavailable (None)
    class _NoVerifierOrchestrator(CDSOrchestrator):
        @property
        def candidate_citation_verifier(self):
            return None

    no_ver_orch = _NoVerifierOrchestrator(rag_pipeline=_StubRagPipeline())
    no_ver_orch._candidate_pipeline = _MockReconstitutionPipeline(authentic_chunk)
    no_ver_orch._candidate_pipeline_initialized = True
    res_none = no_ver_orch.evaluate(req)
    _assert_fail_closed(res_none)

    # 2. Verifier raises exception
    orch._candidate_verifier = _ExplodingVerifier()
    res_err = orch.evaluate(req)
    _assert_fail_closed(res_err)
