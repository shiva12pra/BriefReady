"""API route definitions for BriefReady."""

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, status

from app.ai_service import (
    AIProviderConfigurationError,
    AIProviderResponseError,
    AIProviderTimeoutError,
    AIServiceError,
    analyze_project_request,
)
from app.schemas import AnalyzeRequest, AnalyzeResponse, HealthResponse
from app.validation import EvidenceValidationError

router = APIRouter(prefix="/api", tags=["briefready"])
LATEST_BENCHMARK_PATH = Path(__file__).resolve().parents[1] / "benchmarks" / "latest_report.json"


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    """Return service health status for frontend connectivity checks."""
    return HealthResponse(
        status="ok",
        service="BriefReady API",
        version="0.1.0",
    )


@router.get("/evaluation/latest")
def get_latest_evaluation() -> dict[str, Any]:
    """Return the latest generated benchmark evaluation report without running a benchmark."""
    if not LATEST_BENCHMARK_PATH.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error": "evaluation_not_found",
                "message": "No benchmark evaluation report has been generated yet.",
            },
        )
    try:
        return json.loads(LATEST_BENCHMARK_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error": "evaluation_read_error",
                "message": "Could not read the benchmark evaluation report.",
            },
        ) from exc


@router.post("/analyze", response_model=AnalyzeResponse)
def analyze_request(payload: AnalyzeRequest) -> AnalyzeResponse:
    """Analyze a pasted client project request into validated requirements and a draft brief."""
    try:
        return analyze_project_request(payload.original_request)
    except AIProviderConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"error": "ai_not_configured", "message": str(exc)},
        ) from exc
    except AIProviderTimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail={"error": "ai_timeout", "message": str(exc)},
        ) from exc
    except AIProviderResponseError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={"error": "ai_provider_error", "message": str(exc)},
        ) from exc
    except EvidenceValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "error": "evidence_validation_failed",
                "message": "AI analysis could not be verified against the original request.",
                "errors": exc.errors,
            },
        ) from exc
    except AIServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={"error": "ai_service_error", "message": str(exc)},
        ) from exc
