"""Deterministic, explainable prioritisation for BriefReady client questions."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

from app.schemas import ClientQuestion, ImpactArea, PriorityLevel

_PRIORITY_ORDER: dict[PriorityLevel, int] = {
    "high": 0,
    "medium": 1,
    "low": 2,
}

_IMPACT_AREA_PATTERNS: tuple[tuple[ImpactArea, tuple[str, ...]], ...] = (
    (
        "Project scope",
        (
            "scope",
            "feature",
            "features",
            "page",
            "pages",
            "functionality",
            "workflow",
            "deferred",
            "remaining details",
            "deadline",
            "launch date",
            "milestone",
            "timeline",
            "timeframe",
            "asap",
            "quickly",
            "soon",
            "budget",
            "constraint",
            "requirement",
        ),
    ),
    (
        "Deliverables",
        (
            "deliverable",
            "deliverables",
            "delivery",
            "handoff",
            "prototype",
            "website",
            "web app",
            "landing page",
            "mobile app",
            "asset",
            "assets",
            "output",
            "package",
        ),
    ),
    (
        "Responsibilities",
        (
            "responsibility",
            "responsibilities",
            "responsible",
            "who will",
            "ownership",
            "client will",
            "team will",
            "provide",
            "supply",
            "written copy",
            "copy",
            "images",
            "photos",
            "content",
            "manage",
            "maintain",
        ),
    ),
    (
        "Acceptance criteria",
        (
            "acceptance",
            "sign-off",
            "sign off",
            "criteria",
            "definition of done",
            "success criteria",
            "tested",
            "testing",
            "approval",
            "verify",
            "verification",
            "pass",
        ),
    ),
)

_HIGH_PRIORITY_KEYWORDS: tuple[str, ...] = (
    "scope",
    "pages and features",
    "specific pages",
    "deferred",
    "remaining details",
    "deadline",
    "launch date",
    "milestone",
    "asap",
    "quickly",
    "soon",
    "deliverable",
    "who will provide",
    "responsibility",
    "responsibilities",
    "ownership",
    "acceptance",
    "sign-off",
    "sign off",
    "criteria",
    "budget",
)

_LOW_PRIORITY_KEYWORDS: tuple[str, ...] = (
    "color",
    "colour",
    "palette",
    "font",
    "typography",
    "cosmetic",
    "aesthetic",
    "visual style",
    "design reference",
    "style reference",
    "brand guideline",
    "theme",
    "icon",
    "animation",
    "spacing",
    "minor",
    "preference",
    "nice to have",
)

_MEDIUM_PRIORITY_KEYWORDS: tuple[str, ...] = (
    "hosting",
    "platform",
    "cms",
    "tech stack",
    "technology stack",
    "analytics",
    "browser",
    "device",
    "responsive",
    "accessibility",
    "integration",
    "email service",
    "seo",
)


def _contains_any(text: str, keywords: tuple[str, ...]) -> bool:
    for kw in keywords:
        if re.search(rf"\b{re.escape(kw)}\b", text):
            return True
    return False


def _detect_impact_areas(combined_text: str) -> list[ImpactArea]:
    matched: list[ImpactArea] = []
    for area, keywords in _IMPACT_AREA_PATTERNS:
        if _contains_any(combined_text, keywords):
            matched.append(area)
    if not matched:
        return ["Project scope"]
    return matched


def _classify_question(
    question_text: str,
    related_item: str,
) -> tuple[PriorityLevel, str, list[ImpactArea]]:
    combined = f"{question_text} {related_item}".lower()
    impact_areas = _detect_impact_areas(combined)

    is_high = _contains_any(combined, _HIGH_PRIORITY_KEYWORDS)
    is_low = _contains_any(combined, _LOW_PRIORITY_KEYWORDS)
    is_medium = _contains_any(combined, _MEDIUM_PRIORITY_KEYWORDS)

    if is_high:
        area_list = ", ".join(impact_areas)
        reason = (
            f"Directly affects {area_list.lower()}; an unclear answer can alter core project commitments."
        )
        return "high", reason, impact_areas

    if is_low and not is_medium:
        reason = (
            "Concerns cosmetic or visual style preferences that can be finalized later without blocking core scope."
        )
        return "low", reason, impact_areas

    if is_medium:
        area_list = ", ".join(impact_areas)
        reason = (
            f"Clarifies important implementation details ({area_list.lower()}) without changing the overall project scope."
        )
        return "medium", reason, impact_areas

    if "Responsibilities" in impact_areas or "Acceptance criteria" in impact_areas or "Deliverables" in impact_areas:
        area_list = ", ".join(impact_areas)
        reason = (
            f"Directly affects {area_list.lower()}; an unclear answer can alter core project commitments."
        )
        return "high", reason, impact_areas

    return (
        "medium",
        "Clarifies implementation details needed before finalizing technical setup.",
        impact_areas,
    )


def _extract_raw_fields(raw_item: Any) -> tuple[str, str] | None:
    """Safely extract (question, related_item) from a ClientQuestion, mapping, or malformed item."""
    if isinstance(raw_item, ClientQuestion):
        question = raw_item.question
        related_item = raw_item.related_item
    elif isinstance(raw_item, Mapping):
        question = raw_item.get("question")
        related_item = raw_item.get("related_item")
    else:
        question = getattr(raw_item, "question", None)
        related_item = getattr(raw_item, "related_item", None)

    if not isinstance(question, str):
        return None
    cleaned_question = " ".join(question.split()).strip()
    if not cleaned_question:
        return None

    if isinstance(related_item, str) and related_item.strip():
        cleaned_related = " ".join(related_item.split()).strip()
    else:
        cleaned_related = "General clarification"

    return cleaned_question, cleaned_related


def prioritise_questions(
    questions: Sequence[ClientQuestion | Mapping[str, Any] | Any] | None,
) -> list[ClientQuestion]:
    """Assign deterministic priority, reason, and impact_areas to client questions and sort HIGH -> MEDIUM -> LOW."""
    if not questions:
        return []

    deduped: list[ClientQuestion] = []
    seen_questions: set[str] = set()

    for raw_item in questions:
        extracted = _extract_raw_fields(raw_item)
        if extracted is None:
            continue
        question_text, related_item = extracted

        dedupe_key = question_text.lower()
        if dedupe_key in seen_questions:
            continue
        seen_questions.add(dedupe_key)

        priority, reason, impact_areas = _classify_question(question_text, related_item)
        deduped.append(
            ClientQuestion(
                question=question_text,
                priority=priority,
                related_item=related_item,
                reason=reason,
                impact_areas=impact_areas,
            )
        )

    deduped.sort(key=lambda item: _PRIORITY_ORDER[item.priority])
    return deduped
