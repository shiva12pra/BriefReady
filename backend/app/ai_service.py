"""AI analysis service with isolated Gemini integration and explicit mock mode."""

from __future__ import annotations

import logging
import os
import re
import time
from abc import ABC, abstractmethod
from typing import Optional

import httpx
from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import ValidationError

from app.brief_builder import build_draft_brief
from app.prompts import SYSTEM_INSTRUCTION, build_analysis_prompt, build_repair_prompt
from app.question_prioritizer import prioritise_questions
from app.schemas import (
    AIAnalysisResult,
    AnalyzeResponse,
    ClientQuestion,
    ConfirmedRequirement,
    Deliverable,
    MissingDecision,
    UnclearRequirement,
    VagueTerm,
)
from app.validation import EvidenceValidationError, validate_analysis_evidence

logger = logging.getLogger(__name__)

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
DEFAULT_TIMEOUT_SECONDS = 30.0
_TRANSIENT_API_STATUS_CODES = frozenset({429, 500, 503, 504})
_RETRY_BACKOFF_SECONDS = (1.0, 2.0)


class AIServiceError(Exception):
    """Base exception for AI provider failures."""


class AIProviderConfigurationError(AIServiceError):
    """Raised when the AI provider is misconfigured (e.g., missing API key)."""


class AIProviderTimeoutError(AIServiceError):
    """Raised when the AI provider request times out."""


class AIProviderResponseError(AIServiceError):
    """Raised when the AI provider returns an empty, invalid, or error response."""


class AnalysisProvider(ABC):
    """Abstract interface for requirement analysis providers."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Identifier for the active provider."""

    @abstractmethod
    def analyze(self, prompt: str, system_instruction: str) -> AIAnalysisResult:
        """Run requirement analysis and return a validated AIAnalysisResult."""


class GeminiAnalysisProvider(AnalysisProvider):
    """Google Gen AI (google-genai) provider using structured Pydantic output."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        timeout_seconds: Optional[float] = None,
    ) -> None:
        resolved_key = (api_key if api_key is not None else os.getenv("GEMINI_API_KEY", "")).strip()
        if not resolved_key:
            raise AIProviderConfigurationError(
                "GEMINI_API_KEY is not configured. Set GEMINI_API_KEY in your environment."
            )

        resolved_model = (
            model if model is not None else os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL)
        ).strip()
        self._model = resolved_model or DEFAULT_GEMINI_MODEL

        raw_timeout = os.getenv("AI_TIMEOUT_SECONDS", str(DEFAULT_TIMEOUT_SECONDS))
        resolved_timeout = timeout_seconds if timeout_seconds is not None else float(raw_timeout)
        self._timeout_ms = max(1000, int(resolved_timeout * 1000))
        self._client = genai.Client(
            api_key=resolved_key,
            http_options=types.HttpOptions(timeout=self._timeout_ms),
        )

    @property
    def name(self) -> str:
        return "gemini"

    @staticmethod
    def _format_api_error_message(status_code: object) -> str:
        if status_code == 429:
            return "AI provider rate limit reached. Please wait a few seconds and try again."
        if status_code in {500, 503, 504}:
            return "AI provider is temporarily busy. Please try again in a moment."
        if status_code in {401, 403}:
            return "AI provider authentication failed. Check GEMINI_API_KEY configuration."
        if status_code == 404:
            return "Configured Gemini model was not found. Check GEMINI_MODEL configuration."
        return f"AI provider returned an API error (status {status_code})."

    def analyze(self, prompt: str, system_instruction: str) -> AIAnalysisResult:
        """Send prompt to Gemini with transient retry and parse structured JSON into AIAnalysisResult."""
        max_attempts = len(_RETRY_BACKOFF_SECONDS) + 1
        response = None

        for attempt in range(max_attempts):
            try:
                response = self._client.models.generate_content(
                    model=self._model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=system_instruction,
                        response_mime_type="application/json",
                        response_schema=AIAnalysisResult,
                        temperature=0.1,
                    ),
                )
                break
            except (TimeoutError, httpx.TimeoutException) as exc:
                logger.warning("Gemini request timed out.")
                raise AIProviderTimeoutError("AI analysis request timed out.") from exc
            except genai_errors.APIError as exc:
                status_code = getattr(exc, "code", "unknown")
                logger.warning("Gemini API returned an error (status=%s, attempt=%s/%s).", status_code, attempt + 1, max_attempts)
                if status_code in _TRANSIENT_API_STATUS_CODES and attempt < len(_RETRY_BACKOFF_SECONDS):
                    time.sleep(_RETRY_BACKOFF_SECONDS[attempt])
                    continue
                raise AIProviderResponseError(self._format_api_error_message(status_code)) from exc
            except Exception as exc:
                logger.warning("Unexpected Gemini client failure: %s", type(exc).__name__)
                raise AIProviderResponseError("Failed to communicate with the AI provider.") from exc

        parsed = getattr(response, "parsed", None)
        if isinstance(parsed, AIAnalysisResult):
            return parsed

        raw_text = getattr(response, "text", None)
        if not raw_text or not raw_text.strip():
            raise AIProviderResponseError("AI provider returned an empty response.")

        try:
            return AIAnalysisResult.model_validate_json(raw_text)
        except ValidationError as exc:
            raise AIProviderResponseError(
                "AI provider returned a response that does not match the expected schema."
            ) from exc


class MockAnalysisProvider(AnalysisProvider):
    """Deterministic mock provider for automated tests (must be enabled explicitly)."""

    _VAGUE_PATTERNS: tuple[tuple[str, str, str], ...] = (
        ("modern", "Subjective visual style with no concrete design criteria.", "Define visual style references or design system requirements."),
        ("quickly", "Relative timeline expectation without a specific date.", "Specify an exact target launch date or milestone schedule."),
        ("asap", "Urgency term without a concrete deadline.", "Provide a specific calendar deadline."),
        ("fast", "Ambiguous performance or delivery expectation.", "Clarify whether this refers to load-time targets or delivery date."),
        ("clean", "Subjective aesthetic term without measurable criteria.", "Share layout or brand guidelines."),
        ("user-friendly", "Subjective usability goal without specific requirements.", "Define target user workflows and accessibility requirements."),
        ("mobile-friendly", "Imprecise responsiveness requirement without target breakpoints or devices.", "Specify supported devices, browsers, and responsive layout expectations."),
        ("soon", "Unspecified timeframe.", "Specify an exact target date."),
    )

    @property
    def name(self) -> str:
        return "mock"

    @staticmethod
    def _extract_original_request(prompt: str) -> str:
        marker_start = "--- ORIGINAL CLIENT REQUEST ---\n"
        marker_end = "\n--- END ORIGINAL CLIENT REQUEST ---"
        if marker_start in prompt and marker_end in prompt:
            return prompt.split(marker_start, 1)[1].rsplit(marker_end, 1)[0]
        return prompt

    @staticmethod
    def _split_sentences(text: str) -> list[str]:
        parts = [part.strip() for part in re.split(r"(?<=[.!?])\s+|\n+", text) if part.strip()]
        return parts if parts else [text.strip()]

    def analyze(self, prompt: str, system_instruction: str) -> AIAnalysisResult:
        """Analyze the extracted request deterministically using verbatim substrings."""
        original = self._extract_original_request(prompt)
        sentences = self._split_sentences(original)
        lower_text = original.lower()

        confirmed: list[ConfirmedRequirement] = []
        unclear: list[UnclearRequirement] = []
        missing: list[MissingDecision] = []
        vague: list[VagueTerm] = []
        deliverables: list[Deliverable] = []
        questions: list[ClientQuestion] = []

        # Detect vague terms verbatim
        for keyword, reason, clarification in self._VAGUE_PATTERNS:
            match = re.search(rf"\b{re.escape(keyword)}\b", original, flags=re.IGNORECASE)
            if match:
                exact_term = match.group(0)
                vague.append(
                    VagueTerm(
                        term=exact_term,
                        evidence_quote=exact_term,
                        reason_vague=reason,
                    )
                )
                unclear.append(
                    UnclearRequirement(
                        description=f"Clarify '{exact_term}' requirement",
                        evidence_quote=exact_term,
                        reason_unclear=reason,
                        clarification_needed=clarification,
                    )
                )
                questions.append(
                    ClientQuestion(
                        question=clarification,
                        priority="high" if keyword in {"quickly", "asap", "soon"} else "medium",
                        related_item=f"Unclear term '{exact_term}'",
                    )
                )

        # Classify explicit sentences that are not purely vague
        for sentence in sentences:
            s_lower = sentence.lower()
            has_deadline_date = bool(
                re.search(
                    r"\b(by|before|on)\s+((january|february|march|april|may|june|july|august|september|october|november|december)(\s+\d{1,2})?|\d{1,2}\s+(january|february|march|april|may|june|july|august|september|october|november|december)|\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2})\b|\bwithin\s+\d+\s+(days?|weeks?|months?)\b",
                    s_lower,
                )
            )
            if has_deadline_date:
                confirmed.append(
                    ConfirmedRequirement(
                        description=f"Timeline requirement: {sentence}",
                        evidence_quote=sentence,
                        category="deadline",
                    )
                )
            if any(token in s_lower for token in ("discuss", "later", "tbd", "to be decided", "remaining details")):
                unclear.append(
                    UnclearRequirement(
                        description=f"Deferred or unspecified scope: {sentence}",
                        evidence_quote=sentence,
                        reason_unclear="Details are explicitly deferred rather than defined.",
                        clarification_needed="Clarify the remaining scope details before development begins.",
                    )
                )
                questions.append(
                    ClientQuestion(
                        question="What specific details are being deferred, and when will they be finalized?",
                        priority="high",
                        related_item=f"Deferred scope: {sentence}",
                    )
                )
            if any(token in s_lower for token in ("client will provide", "we will provide", "freelancer will", "team will", "responsible for")):
                confirmed.append(
                    ConfirmedRequirement(
                        description=f"Responsibility: {sentence}",
                        evidence_quote=sentence,
                        category="responsibility",
                    )
                )
            if any(token in s_lower for token in ("budget", "must not", "must use", "constraint", "limit", "hosted on")):
                confirmed.append(
                    ConfirmedRequirement(
                        description=f"Constraint: {sentence}",
                        evidence_quote=sentence,
                        category="constraint",
                    )
                )
            if any(token in s_lower for token in ("acceptance", "success criteria", "passes", "tested on")):
                confirmed.append(
                    ConfirmedRequirement(
                        description=f"Acceptance criteria: {sentence}",
                        evidence_quote=sentence,
                        category="acceptance criteria",
                    )
                )
            if any(token in s_lower for token in ("page", "form", "menu", "booking", "reservation", "login", "search", "checkout", "gallery", "payment", "integration")):
                confirmed.append(
                    ConfirmedRequirement(
                        description=sentence,
                        evidence_quote=sentence,
                        category="feature",
                    )
                )
            if any(token in s_lower for token in ("website", "web app", "landing page", "logo", "deliverable", "prototype", "mobile app")):
                deliverables.append(
                    Deliverable(
                        description=sentence,
                        evidence_quote=sentence,
                        completed=False,
                    )
                )
                if not any(c.evidence_quote == sentence for c in confirmed):
                    confirmed.append(
                        ConfirmedRequirement(
                            description=sentence,
                            evidence_quote=sentence,
                            category="deliverable",
                        )
                    )

        # Detect missing decisions
        has_explicit_deadline = any(c.category == "deadline" for c in confirmed)
        if not has_explicit_deadline:
            missing.append(
                MissingDecision(
                    decision="Exact project deadline or target launch date",
                    why_it_matters="Timeline drives scope prioritization and resource planning.",
                    priority="high",
                )
            )
            questions.append(
                ClientQuestion(
                    question="What is the exact target launch date or milestone deadline?",
                    priority="high",
                    related_item="Missing deadline",
                )
            )

        has_content_or_resp = any(
            c.category in {"responsibility", "content"} for c in confirmed
        ) or any(word in lower_text for word in ("copy", "images", "photos", "content", "client will provide"))
        if not has_content_or_resp:
            missing.append(
                MissingDecision(
                    decision="Content and asset ownership (copy, images, branding)",
                    why_it_matters="Delays in receiving text and media often block delivery.",
                    priority="medium",
                )
            )
            questions.append(
                ClientQuestion(
                    question="Who will provide the written copy, images, and branding assets?",
                    priority="medium",
                    related_item="Missing content and responsibility details",
                )
            )

        has_acceptance = any(c.category == "acceptance criteria" for c in confirmed)
        if not has_acceptance:
            missing.append(
                MissingDecision(
                    decision="Acceptance criteria for project sign-off",
                    why_it_matters="Clear sign-off criteria prevent scope creep at handoff.",
                    priority="medium",
                )
            )
            questions.append(
                ClientQuestion(
                    question="What criteria must be met for final sign-off and acceptance?",
                    priority="medium",
                    related_item="Missing acceptance criteria",
                )
            )

        overview = (
            confirmed[0].description
            if confirmed
            else "To be confirmed"
        )

        return AIAnalysisResult(
            project_overview=overview,
            confirmed_requirements=confirmed,
            unclear_requirements=unclear,
            missing_decisions=missing,
            vague_terms=vague,
            deliverables=deliverables,
            client_questions=questions,
        )


def get_analysis_provider() -> AnalysisProvider:
    """Resolve the configured AI provider without silently falling back to mock mode."""
    provider_name = os.getenv("AI_PROVIDER", "gemini").strip().lower()
    if provider_name == "gemini":
        return GeminiAnalysisProvider()
    if provider_name == "mock":
        return MockAnalysisProvider()
    raise AIProviderConfigurationError(
        f"Unsupported AI_PROVIDER '{provider_name}'. Expected 'gemini' or 'mock'."
    )


def analyze_project_request(
    original_request: str,
    provider: Optional[AnalysisProvider] = None,
) -> AnalyzeResponse:
    """Run requirement analysis, validate evidence with one repair attempt, and build draft brief."""
    active_provider = provider if provider is not None else get_analysis_provider()

    prompt = build_analysis_prompt(original_request)
    analysis = active_provider.analyze(prompt, SYSTEM_INSTRUCTION)

    validation_errors = validate_analysis_evidence(analysis, original_request)
    if validation_errors:
        repair_prompt = build_repair_prompt(original_request, validation_errors)
        analysis = active_provider.analyze(repair_prompt, SYSTEM_INSTRUCTION)
        validation_errors = validate_analysis_evidence(analysis, original_request)
        if validation_errors:
            raise EvidenceValidationError(validation_errors)

    draft_brief = build_draft_brief(analysis)
    prioritised_questions = prioritise_questions(analysis.client_questions)

    return AnalyzeResponse(
        original_request=original_request,
        confirmed_requirements=analysis.confirmed_requirements,
        unclear_requirements=analysis.unclear_requirements,
        missing_decisions=analysis.missing_decisions,
        vague_terms=analysis.vague_terms,
        deliverables=analysis.deliverables,
        client_questions=prioritised_questions,
        draft_brief=draft_brief,
        provider=active_provider.name,
    )
