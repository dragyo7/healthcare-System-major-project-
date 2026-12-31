"""
Pydantic Request & Response Models for the CDS Gateway Coordination Layer.
Enforces request-scoped clinical context minimization, deterministic safety alert schemas,
and authoritative RAG grounding status preservation.
"""
from typing import Literal, Optional, List, Dict, Any, Union
from pydantic import BaseModel, Field, model_validator


class DischargeRecord(BaseModel):
    """
    Explicit typed clinical discharge record with existence, episode provenance, and care directives.
    """
    has_discharge: bool = Field(default=False, description="True if a genuine discharge summary exists for this episode.")
    discharge_id: Optional[int] = Field(default=None, description="Episode discharge ID.")
    discharge_date: Optional[str] = Field(default=None, description="Calendar date of clinical discharge.")
    discharge_diagnosis: Optional[str] = Field(default=None, description="Primary clinician-authored discharge diagnosis.")
    discharge_instructions: Optional[str] = Field(default=None, description="Clinician-authored care directives and medication instructions.")
    discharge_summary: Optional[str] = Field(default=None, description="Clinical hospital course summary.")
    warning_signs: Optional[str] = Field(default=None, description="Personalized post-discharge recovery warning signs.")
    follow_up_instructions: Optional[str] = Field(default=None, description="Follow-up consultation directives.")
    follow_up_date: Optional[str] = Field(default=None, description="Scheduled follow-up calendar date.")
    lab_instructions: Optional[str] = Field(default=None, description="Specific laboratory testing orders or monitoring directives.")


class PatientContext(BaseModel):
    """
    Sanitized request-scoped patient clinical context.
    Strictly excludes PII (name, address, phone, email, Aadhaar, database IDs).
    """
    age: Optional[int] = Field(None, ge=0, le=130, description="Patient age in years.")
    gender: Optional[str] = Field(None, description="Patient biological sex or gender (e.g. Male, Female).")
    symptoms: List[str] = Field(default_factory=list, description="Currently reported symptoms.")
    diagnoses: List[str] = Field(default_factory=list, description="Active medical conditions and diagnoses.")
    allergies: List[str] = Field(default_factory=list, description="Documented drug and substance allergies.")
    active_medications: List[Union[str, Dict[str, Any]]] = Field(
        default_factory=list,
        description="Recorded/current medication regimen from prescription history (deduplicated by medicine). Note: The EHR schema tracks prescription dates and duration without explicit discontinuation flags."
    )
    medical_history: List[str] = Field(default_factory=list, description="Relevant past medical history.")
    lab_summaries: List[str] = Field(default_factory=list, description="Summaries of pertinent laboratory tests.")
    discharge_record: Optional[DischargeRecord] = Field(default=None, description="Authoritative clinical discharge episode record.")
    discharge_context: Optional[Dict[str, Any]] = Field(default=None, description="Discharge instructions, warning signs, and follow-up plan.")
    discharge_instructions: Optional[str] = Field(default=None, description="Clinician-authored discharge care directives.")
    warning_signs: Optional[str] = Field(default=None, description="Personalized post-discharge recovery warning signs.")
    follow_up_instructions: Optional[str] = Field(default=None, description="Follow-up clinical consultation instructions.")
    follow_up_date: Optional[str] = Field(default=None, description="Scheduled follow-up calendar date.")
    discharge_diagnosis: Optional[str] = Field(default=None, description="Primary clinical discharge diagnosis.")

    model_config = {"extra": "allow"}


class CDSEvaluateRequest(BaseModel):
    """
    Canonical request contract for the CDS Gateway orchestration layer (POST /cds/evaluate).
    """
    clinical_query: str = Field(
        ...,
        min_length=1,
        description="Clinician or patient clinical question / inquiry."
    )
    mode: str = Field(
        "doctor",
        description="Target clinical mode: 'doctor' (primary full CDS) or 'patient' (restricted patient health mode)."
    )
    patient_context: Optional[PatientContext] = Field(
        default=None,
        description="Sanitized request-scoped patient clinical context (data-minimized, no PII)."
    )
    candidate_medications: List[str] = Field(
        default_factory=list,
        description="Candidate or newly prescribed medications to screen for interactions alongside active meds."
    )
    retrieval_mode: str = Field(
        "hybrid",
        description="RAG retrieval pipeline mode: 'dense', 'bm25', 'hybrid', or 'hybrid_rerank'."
    )
    top_k: Optional[int] = Field(
        None,
        ge=1,
        le=50,
        description="Candidate evidence retrieval depth (default: dynamic query budgeting)."
    )
    language: Optional[str] = Field(
        "en",
        description="Target language: 'en' (English), 'hi' (Hindi), 'mr' (Marathi), or 'auto'."
    )
    conversation_history: List[Dict[str, str]] = Field(
        default_factory=list,
        description="Bounded prior turns [{'role': 'user'|'assistant', 'content': str}] for pronoun and context resolution."
    )
    corpus_target: Optional[str] = Field(
        "baseline",
        description="Target evidence corpus: 'baseline' (frozen v2.10) or 'candidate' (verified v2.12 opt-in pilot)."
    )

    @model_validator(mode="before")
    @classmethod
    def normalize_input(cls, data: Any) -> Any:
        if isinstance(data, dict):
            # Backward-compatibility alias: allow 'query' if 'clinical_query' is not explicitly passed
            if not data.get("clinical_query") and data.get("query"):
                data["clinical_query"] = data.get("query")
            if not data.get("mode"):
                data["mode"] = "doctor"

            raw_mode = str(data.get("mode", "doctor")).lower().strip()
            if raw_mode in ["receptionist", "admin", "administrative", "frontdesk"]:
                raise ValueError(
                    f"Non-clinical mode '{raw_mode}' is not permitted to access Clinical Decision Support. "
                    "Receptionist and administrative roles are strictly non-clinical."
                )
            if raw_mode not in ["doctor", "patient"]:
                raise ValueError(
                    f"Invalid CDS mode '{raw_mode}'. Permitted clinical modes are 'doctor' (Clinical Decision Support) "
                    "or 'patient' (Restricted Patient Health Mode)."
                )
            data["mode"] = raw_mode

            if not data.get("retrieval_mode"):
                data["retrieval_mode"] = "hybrid"
            if data.get("candidate_medications") is None:
                data["candidate_medications"] = []
        return data


class CDSCitation(BaseModel):
    """
    Authoritative evidence citation item matching the frozen RAG provenance format.
    Enriched with candidate corpus provenance verification (official label, formulation, SPL version).
    """
    source_index: int
    title: str
    source_name: str
    publisher: str
    url: str
    chunk_id: str
    qtype: Optional[str] = None
    score: Optional[float] = None
    text: Optional[str] = Field(default=None, description="Excerpt from the cited corpus passage.")
    official_label: Optional[str] = Field(default=None, description="Verified official drug label name.")
    formulation: Optional[str] = Field(default=None, description="Verified dosage formulation.")
    spl_version: Optional[str] = Field(default=None, description="Verified DailyMed SPL version / status.")
    section: Optional[str] = Field(default=None, description="Verified clinical monograph section.")
    provenance_verified: Optional[bool] = Field(default=None, description="True if verified against candidate provenance manifest.")
    provenance_status: Optional[str] = Field(default=None, description="Provenance audit status code.")


class DrugInteractionAlert(BaseModel):
    """
    Deterministic drug-drug interaction alert derived from DrugBank/DailyMed rulebase.
    Never generated or overridden by the LLM.
    """
    drug_pair: List[str]
    severity: str
    explanation: str
    clinical_action: str
    source_id: str
    source_url: str
    rule_id: str
    provenance_status: str = Field(default="VERIFIED", description="Whether the quoted source is real. Says nothing about clinical review.")
    review_status: str = Field(default="NOT_CLINICIAN_REVIEWED", description="Whether a clinician has graded this rule.")
    involved_medications: List[str] = Field(default_factory=list, description="The medicines, as entered, that contain the two drugs.")


class CDSEvaluateResponse(BaseModel):
    """
    Unified CDS Gateway Response contract.
    Preserves exact RAG grounding statuses and attaches deterministic drug safety findings.
    """
    clinical_query: str
    answer: str
    verification_status: str = Field(
        ...,
        description="Authoritative status: 'grounded', 'partially_grounded', 'withheld_verification_failure', 'abstained_policy', 'emergency_diverted', 'prompt_injection_blocked', 'label_text_unreviewed' (verbatim label text nobody has reviewed), 'no_rule_for_pair'."
    )
    is_grounded: bool = Field(..., description="Whether the answer passed post-generation grounding verification.")
    is_emergency: bool = Field(False, description="Whether an acute clinical emergency was detected and diverted.")
    abstained: bool = Field(False, description="Whether the system safely abstained from answering.")
    citations: List[CDSCitation] = Field(default_factory=list, description="Verified medical monograph citations.")
    drug_interactions: List[DrugInteractionAlert] = Field(
        default_factory=list,
        description="Deterministic drug-drug interactions detected between active/candidate medications."
    )
    safety_alerts: List[str] = Field(default_factory=list, description="Summary clinical safety warning banners.")
    abstention_reason: Optional[str] = Field(None, description="Detailed clinical reason if system abstained.")
    execution_mode: str = Field("doctor", description="Mode under which query was evaluated ('doctor' or 'patient').")
    retrieved_chunks_count: int = 0
    pipeline_mode: str = "hybrid"
    language: str = Field("en", description="Output response language ('en', 'hi', 'mr').")
    detected_language: Optional[str] = Field(None, description="Automatically detected input query language.")
    canonical_query: Optional[str] = Field(None, description="Canonical English medical query used for RAG retrieval.")
    corpus_target: Optional[str] = Field("baseline", description="Effective evidence corpus used: 'baseline' or 'candidate'.")


# Auxiliary prescription screening models matching docs/archive/phase_audits/API_SURFACE.md Section 3.2
class PatientFacts(BaseModel):
    """What is recorded about the patient. None: never recorded, which is reported and not taken as normal."""
    pregnancy: Optional[Literal["not_pregnant", "pregnant", "breastfeeding"]] = None
    egfr: Optional[float] = Field(default=None, gt=0, le=250, description="Kidney function, mL/min/1.73 m2.")
    gender: Optional[str] = None


class PrescriptionScreenRequest(BaseModel):
    allergies: Optional[List[str]] = Field(default=None, description="Allergies as recorded, in free text. None: never recorded.")
    active_conditions: List[str] = Field(default_factory=list, description="Active diagnosed conditions.")
    candidate_medications: List[Union[str, Dict[str, Any]]] = Field(..., min_length=1, description="Proposed newly prescribed medications.")
    active_medications: Optional[List[Union[str, Dict[str, Any]]]] = Field(
        default_factory=list,
        description="Patient's current active medication regimen."
    )
    patient: PatientFacts = Field(default_factory=PatientFacts)


class UncheckedPair(BaseModel):
    """Two medicines with no rule. Not a finding and not a clearance: nobody has graded this pair."""
    drug_pair: List[str]
    involved_medications: List[str] = Field(default_factory=list)
    label_quote: Optional[str] = Field(default=None, description="What an FDA label says about the pair, word for word. Not clinician reviewed.")
    label_drug: Optional[str] = None
    label_section: Optional[str] = None
    label_url: Optional[str] = None
    needs_reason: bool = Field(default=False, description="The quoted label says not to combine the pair: saving needs a written reason.")


class SameClass(BaseModel):
    """Different medicines of one FDA class. Sometimes intended (two insulins), so it is pointed out and never blocks."""
    fda_class: str
    involved_medications: List[str]


class PatientNote(BaseModel):
    """What the medicine's own FDA label says about something recorded for this patient, word for word. Not clinician reviewed."""
    medication: str
    check: Literal["pregnancy", "breastfeeding", "kidney", "dose"]
    finding: str
    needs_reason: bool = Field(description="The label warns against it, or the dose is above any in the label: saving needs a written reason.")
    label_quote: str
    label_section: str
    label_url: str


class PrescriptionScreenResponse(BaseModel):
    screen_status: str  # "critical", "needs_review", "warning", "no_matching_local_rule", "no_alerts" (nothing to compare). Never "safe".
    rule_coverage: str = Field(
        "PARTIAL",
        description="'PARTIAL' or 'NO_MATCHING_LOCAL_RULE' (no drug known). Never full: see not_checked."
    )
    not_checked: List[str] = Field(default_factory=list, description="What this screening never looks at, for the prescriber to check.")
    interactions: List[DrugInteractionAlert] = Field(default_factory=list)
    contraindications: List[str] = Field(default_factory=list)
    allergy_reviews: List[str] = Field(default_factory=list, description="Allergy text a person must confirm before saving.")
    allergy_status: str = Field(default="not_recorded", description="'recorded', 'none_known' (recorded as no allergies) or 'not_recorded' (never asked).")
    unchecked_pairs: List[UncheckedPair] = Field(default_factory=list, description="New-medicine pairs that no rule covers.")
    duplicate_ingredients: List[Dict[str, Any]] = Field(default_factory=list)
    same_class: List[SameClass] = Field(default_factory=list, description="New medicines of the same FDA class as another medicine.")
    patient_notes: List[PatientNote] = Field(default_factory=list)
    candidate_alternatives: List[Dict[str, Any]] = Field(default_factory=list)
    evaluated_drugs: List[Dict[str, Any]] = Field(default_factory=list)
    unindexed_drugs: List[str] = Field(default_factory=list)
    recommendations: List[str] = Field(default_factory=list)
    clinical_disclaimer: str = Field(
        default="Screening uses a small set of rules that quote DailyMed labels. Their severity grades have not been reviewed by a clinician. It does not replace clinician evaluation, and finding nothing does not mean the prescription is safe."
    )
