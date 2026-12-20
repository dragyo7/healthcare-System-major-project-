"""
Production FastAPI Application for Healthcare RAG Module (V2.9.1).
Exposes /rag/query, /rag/health, /ready, along with backward-compatible /retrieve and /chat endpoints.
Delegates all retrieval and evidence policy operations to the RAGService boundary.
"""
import sys
import numpy as np
from pathlib import Path
from typing import Optional, List, Dict, Any
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field, model_validator

# Ensure root is in sys.path
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from rag_module.config.rag_config import DEFAULT_CONFIG
from rag_module.rag_pipeline import MedicalRAGPipeline
from rag_module.safety.evidence_policy import GroundingReasonCode
from rag_module.service import (
    RAGService,
    get_rag_service,
    RAGQueryRequest,
    RAGQueryResponse,
    RAGServiceHealth,
    RAGServiceError,
    InvalidQueryError,
    UnsupportedModeError,
    InvalidFilterError,
    ServiceNotReadyError
)

from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="Healthcare Medical RAG Intelligence API",
    description="Evidence-grounded Medical Evidence Retrieval & Safety Orchestration API with multi-source hybrid retrieval, provenance validation, and deterministic evidence policy.",
    version="2.9.1"
)

# CORS Configuration for Frontend Integration (Vite, Next.js, React dev servers)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:5173",
        "http://localhost:5174",
        "http://localhost:5175",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5174",
        "http://127.0.0.1:5175",
        "http://localhost:8080",
        "http://127.0.0.1:8080"
    ],
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)



# =====================================================================
# Exception Handlers (Clean JSON, No Leaked Stack Traces)
# =====================================================================

@app.exception_handler(InvalidQueryError)
async def invalid_query_handler(request: Request, exc: InvalidQueryError):
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"error": "InvalidQuery", "message": exc.message}
    )


@app.exception_handler(UnsupportedModeError)
async def unsupported_mode_handler(request: Request, exc: UnsupportedModeError):
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"error": "UnsupportedMode", "message": exc.message}
    )


@app.exception_handler(InvalidFilterError)
async def invalid_filter_handler(request: Request, exc: InvalidFilterError):
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"error": "InvalidFilter", "message": exc.message}
    )


@app.exception_handler(ServiceNotReadyError)
async def service_not_ready_handler(request: Request, exc: ServiceNotReadyError):
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"error": "ServiceUnavailable", "message": exc.message}
    )


@app.exception_handler(RAGServiceError)
async def rag_service_error_handler(request: Request, exc: RAGServiceError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": "RAGServiceError", "message": exc.message}
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    # Sanitize validation error details to avoid leaking internal structures
    errors = []
    for err in exc.errors():
        field = ".".join(str(loc) for loc in err.get("loc", []) if loc != "body")
        msg = err.get("msg", "Invalid value")
        errors.append(f"{field}: {msg}" if field else msg)
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"error": "ValidationError", "message": "; ".join(errors)}
    )


# =====================================================================
# Legacy Compatibility Request/Response Models
# =====================================================================

class ChatRequest(BaseModel):
    """
    Canonical request contract for clinical chat interactions.
    The minimum valid request requires only 'query'. All other fields are optional advanced controls.
    """
    query: str = Field(
        ...,
        min_length=1,
        description="Patient or clinician medical question (REQUIRED). Minimum valid request: {'query': 'What is metformin?'}"
    )
    message: Optional[str] = Field(
        None,
        description="Optional alias for query. Defaults centrally to query if not provided."
    )
    mode: str = Field(
        "hybrid",
        description="Retrieval mode: 'dense', 'bm25', 'hybrid', or 'hybrid_rerank'. Default: 'hybrid'."
    )
    generate_answer: bool = Field(
        True,
        description="Whether to invoke LLM for answer generation. Default: True."
    )
    top_k: Optional[int] = Field(
        None,
        ge=1,
        le=100,
        description="Candidate retrieval depth. Default: None (activates dynamic backend query budgeting)."
    )
    audience: str = Field(
        "doctor",
        description="Target audience: 'doctor' or 'patient'. Default: 'doctor'."
    )
    patient_context: Dict[str, Any] = Field(
        default_factory=dict,
        description="Optional patient EHR context (e.g. age, conditions, current meds). Default: {}."
    )
    clinician_context: Dict[str, Any] = Field(
        default_factory=dict,
        description="Optional clinician context (e.g. specialty, guidelines). Default: {}."
    )

    @model_validator(mode="before")
    @classmethod
    def normalize_request(cls, data: Any) -> Any:
        if isinstance(data, dict):
            # Backward compatibility: accept 'message' if 'query' is omitted
            q = data.get("query")
            m = data.get("message")
            if (q is None or (isinstance(q, str) and not q.strip())) and m is not None:
                data["query"] = str(m).strip()
                q = data["query"]
            elif q is not None and isinstance(q, str):
                data["query"] = q.strip()
                q = data["query"]

            if q is not None and m is None:
                data["message"] = str(q)

            if data.get("patient_context") is None:
                data["patient_context"] = {}
            if data.get("clinician_context") is None:
                data["clinician_context"] = {}
            if data.get("mode") is None:
                data["mode"] = "hybrid"
            if data.get("generate_answer") is None:
                data["generate_answer"] = True
            if data.get("audience") is None:
                data["audience"] = "doctor"
        return data


# Canonical backward-compatibility alias
LegacyQueryRequest = ChatRequest


class CitationItem(BaseModel):
    source_index: int
    title: str
    source_name: str
    publisher: str
    url: str
    chunk_id: str
    qtype: str
    score: float


class LegacyQueryResponse(BaseModel):
    question: str
    answer: str
    is_emergency: bool
    abstained: bool
    sources: List[CitationItem]
    retrieved_chunks_count: int
    pipeline_mode: str
    is_grounded: Optional[bool] = Field(False, description="Whether the answer passed post-generation grounding verification.")
    verified: Optional[bool] = Field(False, description="Canonical alias for is_grounded.")
    grounding_status: Optional[str] = Field("unknown", description="High-level grounding classification status.")


ChatResponse = LegacyQueryResponse


# Global pipeline singleton for backward-compatible /chat
_legacy_pipeline: Optional[MedicalRAGPipeline] = None


def get_legacy_pipeline() -> MedicalRAGPipeline:
    global _legacy_pipeline
    if _legacy_pipeline is None:
        _legacy_pipeline = MedicalRAGPipeline()
    return _legacy_pipeline


# =====================================================================
# Health & Readiness Endpoints
# =====================================================================

@app.get("/rag/health", response_model=RAGServiceHealth, tags=["System"])
@app.get("/health", response_model=RAGServiceHealth, tags=["System"])
def health_check():
    """
    Returns system status, index health, and configuration metadata.
    Does not expose sensitive filesystem paths or credentials.
    """
    service = get_rag_service()
    return service.get_health()


@app.get("/rag/ready", tags=["System"])
@app.get("/ready", tags=["System"])
def readiness_check():
    """Lightweight readiness check for load balancers and orchestrators."""
    service = get_rag_service()
    if not service.is_ready():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="RAG Service indexes not ready."
        )
    health = service.get_health()
    if not health.corpus_integrity_verified:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Active corpus '{health.corpus_mode}' integrity check failed closed: index/metadata/manifest mismatch."
        )
    return {
        "status": "ready",
        "ready": True,
        "corpus_mode": health.corpus_mode,
        "indexed_chunks_count": health.indexed_chunks_count,
        "faiss_index_file": health.faiss_index_file,
        "bm25_index_file": health.bm25_index_file,
        "metadata_file": health.metadata_file,
        "manifest_file": health.manifest_file,
        "corpus_integrity_verified": health.corpus_integrity_verified,
        # Medicine and topic questions are answered from this corpus (DEC-076); without it they fall back
        # to the frozen index. Build it with scripts/build_real_corpus.py (docs/REBUILD_DATA.md).
        "label_corpus_ready": (Path(__file__).resolve().parent.parent / "data" / "corpus_real" / "candidate_chunks.json").exists()
    }


# =====================================================================
# Canonical V2.7 RAG Query Endpoint
# =====================================================================

@app.post("/rag/query", response_model=RAGQueryResponse, tags=["Retrieval"])
def rag_query_endpoint(request: RAGQueryRequest):
    """
    Canonical V2.7 Medical Evidence Retrieval Endpoint.
    Orchestrates dense semantic search, BM25 lexical matching, Reciprocal Rank Fusion,
    optional source/domain/section filtering, and formatted evidence assembly.
    """
    service = get_rag_service()
    return service.retrieve(request)


# =====================================================================
# Backward Compatibility Endpoints
# =====================================================================

@app.post("/retrieve", response_model=RAGQueryResponse, tags=["Compatibility"])
def retrieve_endpoint(request: RAGQueryRequest):
    """Retrieves ranked candidate evidence chunks via the RAG Service."""
    service = get_rag_service()
    return service.retrieve(request)


@app.options("/chat", tags=["Compatibility"])
def options_chat_endpoint():
    """Explicit OPTIONS preflight handler for /chat endpoint."""
    return JSONResponse(status_code=200, content={"status": "ok"})


@app.post("/chat", response_model=LegacyQueryResponse, tags=["Generation", "Clinical"])
def chat_endpoint(request: ChatRequest):
    """
    Processes clinical questions through the full evidence-grounded generation pipeline.

    Minimum valid request:
      {"query": "What is metformin?"}

    Optional advanced parameters:
      message, mode, generate_answer, top_k, audience, patient_context, clinician_context.

    Consumes MedicalRAGPipeline.query() as the single canonical execution path:
      /chat -> MedicalRAGPipeline.query() -> generation -> verifier -> final gate -> /chat response
    Public /chat requests cannot bypass grounding verification.
    """
    try:
        pipeline = get_legacy_pipeline()

        # Preferred architecture: /chat -> MedicalRAGPipeline.query() -> generation -> verifier -> final gate -> /chat response
        # verify_answer=True is strictly enforced to prevent public bypass
        res = pipeline.query(
            user_query=request.query,
            mode=request.mode,
            top_k=request.top_k,
            generate_answer=request.generate_answer,
            verify_answer=True,
            audience=request.audience,
            patient_context=request.patient_context,
            clinician_context=request.clinician_context
        )

        verification = res.get("verification")
        is_grounded = bool(verification.get("is_grounded", False)) if verification else (not res.get("abstained", False) and not res.get("is_emergency", False))

        if res.get("is_emergency", False):
            grounding_status = "emergency_diverted"
        elif res.get("grounding_status") == "prompt_injection_blocked":
            grounding_status = "prompt_injection_blocked"
        elif not res.get("abstained", False) and is_grounded:
            grounding_status = "grounded"
        elif not res.get("abstained", False) and verification and verification.get("safe_for_partial", False):
            grounding_status = "partially_grounded"
            is_grounded = True
        elif verification and not verification.get("is_grounded", False):
            grounding_status = "withheld_verification_failure"
        else:
            grounding_status = "abstained_policy"

        return {
            "question": res.get("question", request.query),
            "answer": res.get("answer", ""),
            "is_emergency": res.get("is_emergency", False),
            "abstained": res.get("abstained", False),
            "sources": res.get("sources", []),
            "retrieved_chunks_count": res.get("retrieved_chunks_count", 0),
            "pipeline_mode": res.get("pipeline_mode", request.mode),
            "is_grounded": is_grounded,
            "verified": is_grounded,
            "grounding_status": grounding_status
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"RAG execution failed: {str(e)}")


# =====================================================================
# Development Diagnostic Trace Endpoint (Deliverable 15)
# =====================================================================

class DiagnosticTraceRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000, description="Clinical query to trace.")
    top_k: Optional[int] = Field(5, ge=1, le=20, description="Number of candidate chunks to evaluate.")


@app.post("/debug/rag/trace", tags=["Diagnostics"])
@app.post("/rag/trace", tags=["Diagnostics"])
def rag_trace_endpoint(request: DiagnosticTraceRequest):
    """
    Development-only forensic diagnostic endpoint.
    Exposes structured intermediate signals across every pipeline stage:
    Query -> Safety -> Embedder -> Dense -> BM25 -> RRF -> Reranker -> Policy -> Context -> LLM -> Citations -> Verification.
    """
    service = get_rag_service()
    if not service.is_ready():
        raise HTTPException(status_code=503, detail="RAG Service indexes not ready.")

    query = request.query.strip()
    top_k = request.top_k or 5

    # 1. Safety assessment
    safety_assessment = service.query_safety.assess_query(query)
    sanitized_query = safety_assessment.sanitized_query or query

    # 2. Embedding metrics
    query_vec = service.dense_retriever.embedder.encode_query(sanitized_query)
    norm_val = float(np.linalg.norm(query_vec[0]))
    embedding_info = {
        "model": service.config.EMBEDDING_MODEL_NAME,
        "dimension": service.config.EMBEDDING_DIMENSION,
        "normalized": service.config.NORMALIZE_EMBEDDINGS,
        "l2_norm": round(norm_val, 4)
    }

    # 3. Dense search
    dense_hits = service.dense_retriever.search(sanitized_query, top_k=top_k)
    dense_results = [
        {
            "rank": r,
            "chunk_id": service.dense_retriever.metadata[idx].get("chunk_id"),
            "document_id": service.dense_retriever.metadata[idx].get("document_id") or service.dense_retriever.metadata[idx].get("doc_id"),
            "title": service.dense_retriever.metadata[idx].get("title"),
            "section": service.dense_retriever.metadata[idx].get("section"),
            "source_id": service.dense_retriever.metadata[idx].get("source_id"),
            "dense_score": round(float(score), 4)
        }
        for r, (idx, score) in enumerate(dense_hits, start=1)
    ]

    # 4. BM25 search
    bm25_hits = service.bm25_retriever.search(sanitized_query, top_k=top_k)
    bm25_results = [
        {
            "rank": r,
            "chunk_id": service.bm25_retriever.metadata[idx].get("chunk_id"),
            "document_id": service.bm25_retriever.metadata[idx].get("document_id") or service.bm25_retriever.metadata[idx].get("doc_id"),
            "title": service.bm25_retriever.metadata[idx].get("title"),
            "section": service.bm25_retriever.metadata[idx].get("section"),
            "source_id": service.bm25_retriever.metadata[idx].get("source_id"),
            "bm25_score": round(float(score), 4)
        }
        for r, (idx, score) in enumerate(bm25_hits, start=1)
    ]

    # 5. Hybrid RRF
    hybrid_chunks = service.hybrid_retriever.search(
        sanitized_query,
        dense_k=max(service.config.DENSE_CANDIDATE_K, top_k),
        bm25_k=max(service.config.BM25_CANDIDATE_K, top_k),
        final_k=top_k
    )
    rrf_results = [
        {
            "rank": r,
            "chunk_id": c.get("chunk_id"),
            "fused_score": c.get("fused_score"),
            "dense_rank": c.get("dense_rank"),
            "bm25_rank": c.get("bm25_rank"),
            "source_id": c.get("source_id")
        }
        for r, c in enumerate(hybrid_chunks, start=1)
    ]

    # 6. Reranking
    if service.reranker and getattr(service.reranker, "use_reranker", False):
        reranked_chunks = service.reranker.rerank(sanitized_query, hybrid_chunks, top_k=top_k)
        reranked_results = [
            {
                "rank": r,
                "chunk_id": c.get("chunk_id"),
                "rerank_score": round(float(c.get("rerank_score", 0.0)), 4),
                "section": c.get("section")
            }
            for r, c in enumerate(reranked_chunks, start=1)
        ]
    else:
        reranked_chunks = hybrid_chunks
        reranked_results = []

    # 7. Standard Service Retrieval & Policy
    rag_resp = service.retrieve(RAGQueryRequest(query=query, mode="hybrid_rerank", top_k=top_k))

    # 8. Generation if allowed
    verification_data = None
    internal_provenance_data = None
    query_analysis_data = None
    if rag_resp.grounding and rag_resp.grounding.generation_allowed and rag_resp.context_text:
        pipeline = get_legacy_pipeline()
        chat_res = pipeline.query(user_query=query, mode="hybrid_rerank", top_k=top_k, generate_answer=True, verify_answer=True)
        final_answer = chat_res.get("answer", "")
        citations = chat_res.get("sources", [])
        verification_data = chat_res.get("verification")
        internal_provenance_data = chat_res.get("internal_provenance")
        query_analysis_data = chat_res.get("query_analysis")
    else:
        if safety_assessment.is_emergency:
            final_answer = safety_assessment.emergency_message or "Emergency triage active."
        else:
            final_answer = "I am not able to find sufficient verified medical evidence to answer this question."
        citations = []

    return {
        "query": query,
        "query_analysis": query_analysis_data,
        "safety": {
            "is_emergency": safety_assessment.is_emergency,
            "risk_category": safety_assessment.risk_category.value if hasattr(safety_assessment.risk_category, "value") else str(safety_assessment.risk_category),
            "emergency_protocol": safety_assessment.emergency_message
        },
        "embedding": embedding_info,
        "dense_results": dense_results,
        "bm25_results": bm25_results,
        "rrf_results": rrf_results,
        "reranked_results": reranked_results,
        "provenance": {
            "total_candidates": len(rag_resp.evidence),
            "provenance_valid": rag_resp.grounding.provenance_valid if rag_resp.grounding else False,
            "verified_sources": rag_resp.grounding.evidence_sources if rag_resp.grounding else []
        },
        "grounding": {
            "status": rag_resp.grounding.status.value if rag_resp.grounding else "unknown",
            "generation_allowed": rag_resp.grounding.generation_allowed if rag_resp.grounding else False,
            "accepted_chunk_ids": rag_resp.grounding.accepted_chunk_ids if rag_resp.grounding else [],
            "reason_codes": [r.value if hasattr(r, "value") else str(r) for r in rag_resp.grounding.reason_codes] if rag_resp.grounding else [],
            "warnings": rag_resp.grounding.warnings if rag_resp.grounding else []
        },
        "verification": verification_data,
        "internal_provenance": internal_provenance_data,
        "context_text_sample": rag_resp.context_text[:300] if rag_resp.context_text else "",
        "final_answer": final_answer,
        "citations": citations
    }


# =====================================================================
# Clinical Decision Support (CDS) Gateway Router (Phase 2 Integration)
# =====================================================================
from cds_module.router import router as cds_router

app.include_router(cds_router)


if __name__ == "__main__":
    import uvicorn
    import numpy as np
    uvicorn.run(app, host="0.0.0.0", port=8000)
