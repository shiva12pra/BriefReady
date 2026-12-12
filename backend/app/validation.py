"""Evidence quote validation for BriefReady AI analysis outputs."""

from app.schemas import AIAnalysisResult


class EvidenceValidationError(Exception):
    """Raised when AI-returned evidence quotes are not supported by the original request."""

    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        message = "Evidence validation failed: " + "; ".join(errors)
        super().__init__(message)


def _quote_exists_in_request(quote: str, original_request: str) -> bool:
    """Check that a non-empty quote appears verbatim in the original request."""
    stripped = quote.strip()
    if not stripped:
        return False

    if stripped in original_request:
        return True

    normalized_quote = " ".join(stripped.split())
    normalized_request = " ".join(original_request.split())
    return normalized_quote in normalized_request


def validate_analysis_evidence(
    analysis: AIAnalysisResult,
    original_request: str,
) -> list[str]:
    """Return a list of validation error messages for unsupported evidence quotes."""
    errors: list[str] = []

    for index, item in enumerate(analysis.confirmed_requirements):
        if not _quote_exists_in_request(item.evidence_quote, original_request):
            errors.append(
                f"confirmed_requirements[{index}] quote not found in original request: {item.evidence_quote!r}"
            )

    for index, item in enumerate(analysis.unclear_requirements):
        if not _quote_exists_in_request(item.evidence_quote, original_request):
            errors.append(
                f"unclear_requirements[{index}] quote not found in original request: {item.evidence_quote!r}"
            )

    for index, item in enumerate(analysis.vague_terms):
        if not _quote_exists_in_request(item.evidence_quote, original_request):
            errors.append(
                f"vague_terms[{index}] quote not found in original request: {item.evidence_quote!r}"
            )

    for index, item in enumerate(analysis.deliverables):
        if not _quote_exists_in_request(item.evidence_quote, original_request):
            errors.append(
                f"deliverables[{index}] quote not found in original request: {item.evidence_quote!r}"
            )

    return errors
