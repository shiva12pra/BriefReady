"""Pydantic schemas for the BriefReady API."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator

RequirementCategory = Literal[
    "feature",
    "deliverable",
    "deadline",
    "constraint",
    "responsibility",
    "content",
    "acceptance criteria",
    "other",
]

PriorityLevel = Literal["high", "medium", "low"]

ImpactArea = Literal[
    "Project scope",
    "Deliverables",
    "Responsibilities",
    "Acceptance criteria",
]


class HealthResponse(BaseModel):
    """Response model for the backend health-check endpoint."""

    status: str
    service: str
    version: str


class AnalyzeRequest(BaseModel):
    """Request payload for analyzing a client project request."""

    original_request: str = Field(
        ...,
        min_length=5,
        max_length=15000,
        description="Raw client project request text to analyze.",
    )

    @field_validator("original_request")
    @classmethod
    def validate_non_empty_request(cls, value: str) -> str:
        """Ensure the request is not blank whitespace and meets minimum length."""
        cleaned = value.strip()
        if len(cleaned) < 5:
            raise ValueError("original_request must contain at least 5 non-whitespace characters.")
        return cleaned


class ConfirmedRequirement(BaseModel):
    """A requirement explicitly stated in the original request with verbatim evidence."""

    description: str = Field(..., min_length=1)
    evidence_quote: str = Field(..., min_length=1)
    category: RequirementCategory


class UnclearRequirement(BaseModel):
    """A stated requirement that is ambiguous or underspecified."""

    description: str = Field(..., min_length=1)
    evidence_quote: str = Field(..., min_length=1)
    reason_unclear: str = Field(..., min_length=1)
    clarification_needed: str = Field(..., min_length=1)


class MissingDecision(BaseModel):
    """An important project decision or detail omitted from the original request."""

    decision: str = Field(..., min_length=1)
    why_it_matters: str = Field(..., min_length=1)
    priority: PriorityLevel


class VagueTerm(BaseModel):
    """A subjective or imprecise word/phrase found in the original request."""

    term: str = Field(..., min_length=1)
    evidence_quote: str = Field(..., min_length=1)
    reason_vague: str = Field(..., min_length=1)


class Deliverable(BaseModel):
    """A confirmed deliverable explicitly requested by the client."""

    description: str = Field(..., min_length=1)
    evidence_quote: str = Field(..., min_length=1)
    completed: bool = False


class ClientQuestion(BaseModel):
    """A prioritised clarification question derived from unclear items or missing decisions."""

    question: str = Field(..., min_length=1)
    priority: PriorityLevel
    related_item: str = Field(..., min_length=1)
    reason: str = Field(default="")
    impact_areas: list[ImpactArea] = Field(default_factory=list)


class AIAnalysisResult(BaseModel):
    """Structured output returned by the AI analysis provider before brief assembly."""

    project_overview: str = Field(..., min_length=1)
    confirmed_requirements: list[ConfirmedRequirement] = Field(default_factory=list)
    unclear_requirements: list[UnclearRequirement] = Field(default_factory=list)
    missing_decisions: list[MissingDecision] = Field(default_factory=list)
    vague_terms: list[VagueTerm] = Field(default_factory=list)
    deliverables: list[Deliverable] = Field(default_factory=list)
    client_questions: list[ClientQuestion] = Field(default_factory=list)


class DraftBrief(BaseModel):
    """Assumption-free draft brief built programmatically from validated requirements."""

    project_overview: str
    confirmed_scope: list[str]
    deliverables: list[str]
    features: list[str]
    constraints: list[str]
    deadline_and_timeline: list[str]
    responsibilities: list[str]
    acceptance_criteria: list[str]
    open_decisions: list[str]


class AnalyzeResponse(BaseModel):
    """Full API response for POST /api/analyze."""

    original_request: str
    confirmed_requirements: list[ConfirmedRequirement]
    unclear_requirements: list[UnclearRequirement]
    missing_decisions: list[MissingDecision]
    vague_terms: list[VagueTerm]
    deliverables: list[Deliverable]
    client_questions: list[ClientQuestion]
    draft_brief: DraftBrief
    provider: str
