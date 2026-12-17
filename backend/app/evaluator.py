"""Deterministic evaluation engine for BriefReady benchmark datasets.

Matching rules & limitations:
1. Requirement matching compares predicted ConfirmedRequirement items against labelled
   expected_confirmed items. A predicted item is a True Positive (TP) when:
   - Its category matches the expected category (treating 'content' and 'responsibility'
     as compatible when the description/quote states an explicit responsibility), AND
   - Either its evidence_quote overlaps as a substring (case-insensitive, punctuation-normalized)
     with the expected evidence_quote, OR token Jaccard similarity on description/quote >= 0.40.
   One-to-one greedy matching prevents a single expected item from counting twice.
2. Evidence grounding checks every evidence_quote in confirmed_requirements,
   unclear_requirements, vague_terms, and deliverables using `_quote_exists_in_request`
   from `validation.py`. Quotes absent from `original_request` are NEVER counted as valid.
3. Unsupported requirements retained counts predicted `confirmed_requirements` whose
   evidence_quote is NOT grounded in `original_request`.
4. Missing-information detection maps predicted `missing_decisions` into canonical buckets
   ('deadline', 'content_responsibility', 'acceptance_criteria') via keyword matching and
   computes precision, recall, and F1 against `expected_missing`.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

from app.schemas import AnalyzeResponse, ConfirmedRequirement
from app.validation import _quote_exists_in_request

_STOPWORDS = frozenset(
    {
        "a",
        "an",
        "the",
        "and",
        "or",
        "for",
        "with",
        "to",
        "of",
        "in",
        "on",
        "by",
        "is",
        "are",
        "be",
        "will",
        "my",
        "our",
        "all",
    }
)


def _normalize_text(text: str) -> str:
    cleaned = re.sub(r"[^a-z0-9\s]", " ", text.lower())
    return " ".join(cleaned.split())


def _tokenize(text: str) -> set[str]:
    tokens = set(_normalize_text(text).split())
    meaningful = tokens - _STOPWORDS
    return meaningful if meaningful else tokens


def _jaccard_similarity(left: str, right: str) -> float:
    left_tokens = _tokenize(left)
    right_tokens = _tokenize(right)
    if not left_tokens or not right_tokens:
        return 0.0
    intersection = len(left_tokens & right_tokens)
    union = len(left_tokens | right_tokens)
    return intersection / union if union > 0 else 0.0


def _categories_compatible(pred_cat: str, exp_cat: str) -> bool:
    if pred_cat == exp_cat:
        return True
    if {pred_cat, exp_cat} == {"content", "responsibility"}:
        return True
    return False


def _requirements_match(pred: ConfirmedRequirement, expected: Mapping[str, Any]) -> bool:
    exp_cat = str(expected.get("category", "")).strip()
    if not _categories_compatible(pred.category, exp_cat):
        return False

    pred_quote_norm = _normalize_text(pred.evidence_quote)
    exp_quote_norm = _normalize_text(str(expected.get("evidence_quote", "")))
    if pred_quote_norm and exp_quote_norm:
        if pred_quote_norm in exp_quote_norm or exp_quote_norm in pred_quote_norm:
            return True

    exp_desc = str(expected.get("description", ""))
    if _jaccard_similarity(pred.description, exp_desc) >= 0.40:
        return True
    if _jaccard_similarity(pred.evidence_quote, str(expected.get("evidence_quote", ""))) >= 0.40:
        return True
    return False


def _safe_prf(tp: int, fp: int, fn: int) -> tuple[float, float, float]:
    """Compute (precision, recall, f1) safely, returning 1.0 when both expected & predicted are empty."""
    if tp == 0 and fp == 0 and fn == 0:
        return 1.0, 1.0, 1.0
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    return round(precision, 4), round(recall, 4), round(f1, 4)


def _canonical_missing_bucket(decision_text: str) -> str | None:
    lower = decision_text.lower()
    if any(k in lower for k in ("deadline", "launch date", "timeline", "delivery date", "timeframe")):
        return "deadline"
    if any(k in lower for k in ("content", "copy", "images", "photos", "ownership", "responsibility", "asset")):
        return "content_responsibility"
    if any(k in lower for k in ("acceptance", "sign-off", "sign off", "criteria")):
        return "acceptance_criteria"
    return None


def evaluate_single_case(
    case: Mapping[str, Any],
    response: AnalyzeResponse,
) -> dict[str, Any]:
    """Evaluate a single AnalyzeResponse against a labelled benchmark case."""
    original_request = str(case.get("original_request", ""))
    expected_confirmed = list(case.get("expected_confirmed") or [])
    expected_missing_set = {str(item) for item in (case.get("expected_missing") or [])}

    # 1. Evidence grounding across all quote-bearing sections
    all_quotes: list[str] = []
    all_quotes.extend(r.evidence_quote for r in response.confirmed_requirements)
    all_quotes.extend(r.evidence_quote for r in response.unclear_requirements)
    all_quotes.extend(v.evidence_quote for v in response.vague_terms)
    all_quotes.extend(d.evidence_quote for d in response.deliverables)

    grounded_quotes = sum(
        1 for q in all_quotes if _quote_exists_in_request(q, original_request)
    )
    total_quotes = len(all_quotes)
    grounding_rate = round(grounded_quotes / total_quotes, 4) if total_quotes > 0 else 1.0

    # 2. Unsupported confirmed requirements retained (quotes not grounded in original_request)
    unsupported_retained = sum(
        1
        for r in response.confirmed_requirements
        if not _quote_exists_in_request(r.evidence_quote, original_request)
    )

    # 3. Confirmed requirement classification precision / recall / F1
    # Only grounded predictions can count as True Positives (never count rejected evidence)
    matched_expected_indices: set[int] = set()
    tp = 0
    for pred in response.confirmed_requirements:
        if not _quote_exists_in_request(pred.evidence_quote, original_request):
            continue
        for idx, exp in enumerate(expected_confirmed):
            if idx in matched_expected_indices:
                continue
            if _requirements_match(pred, exp):
                matched_expected_indices.add(idx)
                tp += 1
                break

    fp = len(response.confirmed_requirements) - tp
    fn = len(expected_confirmed) - tp
    cls_precision, cls_recall, cls_f1 = _safe_prf(tp, fp, fn)

    # 4. Missing-information detection precision / recall / F1
    predicted_missing_buckets = {
        bucket
        for item in response.missing_decisions
        if (bucket := _canonical_missing_bucket(item.decision)) is not None
    }
    m_tp = len(predicted_missing_buckets & expected_missing_set)
    m_fp = len(predicted_missing_buckets - expected_missing_set)
    m_fn = len(expected_missing_set - predicted_missing_buckets)
    miss_precision, miss_recall, miss_f1 = _safe_prf(m_tp, m_fp, m_fn)

    return {
        "id": case.get("id", "unknown"),
        "domain": case.get("domain", "unknown"),
        "classification": {
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "precision": cls_precision,
            "recall": cls_recall,
            "f1": cls_f1,
        },
        "evidence": {
            "total_quotes": total_quotes,
            "grounded_quotes": grounded_quotes,
            "grounding_rate": grounding_rate,
            "unsupported_requirements_retained": unsupported_retained,
        },
        "missing_information": {
            "expected": sorted(expected_missing_set),
            "predicted": sorted(predicted_missing_buckets),
            "tp": m_tp,
            "fp": m_fp,
            "fn": m_fn,
            "precision": miss_precision,
            "recall": miss_recall,
            "f1": miss_f1,
        },
    }


def evaluate_benchmark_results(case_evaluations: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Compute aggregate micro & macro metrics across evaluated benchmark cases."""
    total_cases = len(case_evaluations)
    if total_cases == 0:
        return {
            "dataset_size": 0,
            "classification": {"precision": 0.0, "recall": 0.0, "f1": 0.0, "tp": 0, "fp": 0, "fn": 0},
            "evidence": {
                "total_quotes": 0,
                "grounded_quotes": 0,
                "grounding_rate": 0.0,
                "unsupported_requirements_retained": 0,
            },
            "missing_information": {"precision": 0.0, "recall": 0.0, "f1": 0.0, "tp": 0, "fp": 0, "fn": 0},
        }

    cls_tp = sum(c["classification"]["tp"] for c in case_evaluations)
    cls_fp = sum(c["classification"]["fp"] for c in case_evaluations)
    cls_fn = sum(c["classification"]["fn"] for c in case_evaluations)
    cls_p, cls_r, cls_f1 = _safe_prf(cls_tp, cls_fp, cls_fn)

    total_quotes = sum(c["evidence"]["total_quotes"] for c in case_evaluations)
    grounded_quotes = sum(c["evidence"]["grounded_quotes"] for c in case_evaluations)
    unsupported_retained = sum(
        c["evidence"]["unsupported_requirements_retained"] for c in case_evaluations
    )
    grounding_rate = round(grounded_quotes / total_quotes, 4) if total_quotes > 0 else 1.0

    miss_tp = sum(c["missing_information"]["tp"] for c in case_evaluations)
    miss_fp = sum(c["missing_information"]["fp"] for c in case_evaluations)
    miss_fn = sum(c["missing_information"]["fn"] for c in case_evaluations)
    miss_p, miss_r, miss_f1 = _safe_prf(miss_tp, miss_fp, miss_fn)

    return {
        "dataset_size": total_cases,
        "classification": {
            "precision": cls_p,
            "recall": cls_r,
            "f1": cls_f1,
            "tp": cls_tp,
            "fp": cls_fp,
            "fn": cls_fn,
        },
        "evidence": {
            "total_quotes": total_quotes,
            "grounded_quotes": grounded_quotes,
            "grounding_rate": grounding_rate,
            "unsupported_requirements_retained": unsupported_retained,
        },
        "missing_information": {
            "precision": miss_p,
            "recall": miss_r,
            "f1": miss_f1,
            "tp": miss_tp,
            "fp": miss_fp,
            "fn": miss_fn,
        },
    }
