"""Programmatic, assumption-free draft brief generator."""

import re

from app.schemas import AIAnalysisResult, ConfirmedRequirement, DraftBrief

TO_BE_CONFIRMED = "To be confirmed"

_ACTOR_PATTERN = (
    r"\b(?:(?:the\s+)?(?:client|customer|freelancer|developer|agency|vendor|contractor|"
    r"(?:development\s+|design\s+|project\s+)?team)|we|you)\b"
)
_ACTION_PATTERN = (
    r"\b(?:will\s+(?:provide|supply|deliver|build|design|develop|create|write|send|share|"
    r"handle|manage|maintain|host|review|approve)|"
    r"(?:is|are)\s+responsible\s+for|"
    r"must\s+(?:provide|supply|deliver|handle|manage))\b"
)
_EXPLICIT_RESPONSIBILITY_RE = re.compile(
    rf"{_ACTOR_PATTERN}.*?{_ACTION_PATTERN}",
    flags=re.IGNORECASE,
)


def _is_explicit_responsibility(item: ConfirmedRequirement) -> bool:
    """Return True if the confirmed item is categorized as responsibility or states an explicit actor+duty."""
    if item.category == "responsibility":
        return True
    combined = f"{item.description} {item.evidence_quote}"
    return bool(_EXPLICIT_RESPONSIBILITY_RE.search(combined))


def _dedupe_or_default(items: list[str]) -> list[str]:
    """Preserve order while deduplicating, returning 'To be confirmed' if empty."""
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        cleaned = item.strip()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            result.append(cleaned)
    return result if result else [TO_BE_CONFIRMED]


def build_draft_brief(analysis: AIAnalysisResult) -> DraftBrief:
    """Construct a structured draft brief using ONLY validated confirmed requirements."""
    confirmed = analysis.confirmed_requirements

    confirmed_scope = [item.description for item in confirmed]
    deliverables = [item.description for item in analysis.deliverables] + [
        item.description for item in confirmed if item.category == "deliverable"
    ]
    features = [item.description for item in confirmed if item.category == "feature"]
    constraints = [item.description for item in confirmed if item.category == "constraint"]
    deadlines = [item.description for item in confirmed if item.category == "deadline"]
    responsibilities = [
        item.description for item in confirmed if _is_explicit_responsibility(item)
    ]
    acceptance_criteria = [
        item.description for item in confirmed if item.category == "acceptance criteria"
    ]

    open_decisions = [
        f"[{item.priority.upper()}] {item.decision}" for item in analysis.missing_decisions
    ] + [
        f"[CLARIFY] {item.description}: {item.clarification_needed}"
        for item in analysis.unclear_requirements
    ]

    overview = (
        analysis.project_overview.strip()
        if confirmed and analysis.project_overview.strip()
        else TO_BE_CONFIRMED
    )

    return DraftBrief(
        project_overview=overview,
        confirmed_scope=_dedupe_or_default(confirmed_scope),
        deliverables=_dedupe_or_default(deliverables),
        features=_dedupe_or_default(features),
        constraints=_dedupe_or_default(constraints),
        deadline_and_timeline=_dedupe_or_default(deadlines),
        responsibilities=_dedupe_or_default(responsibilities),
        acceptance_criteria=_dedupe_or_default(acceptance_criteria),
        open_decisions=_dedupe_or_default(open_decisions),
    )
