"""Standalone benchmark runner for BriefReady requirement evaluation.

Usage (from backend/):
    python run_benchmark.py
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

from app.ai_service import DEFAULT_GEMINI_MODEL, analyze_project_request, get_analysis_provider
from app.evaluator import evaluate_benchmark_results, evaluate_single_case

BACKEND_DIR = Path(__file__).resolve().parent
DATASET_PATH = BACKEND_DIR / "benchmarks" / "dataset.json"
REPORTS_DIR = BACKEND_DIR / "benchmarks" / "reports"
LATEST_REPORT_PATH = BACKEND_DIR / "benchmarks" / "latest_report.json"

METHODOLOGY_SUMMARY = (
    "Deterministic micro-averaged precision, recall, and F1 against a manually labelled "
    "12-case benchmark dataset. Confirmed requirements require category compatibility and "
    "verbatim/token-overlap match; evidence grounding checks every quote against the original "
    "request; missing information is mapped into canonical deadline, content/responsibility, "
    "and acceptance-criteria buckets."
)


def run_benchmark() -> dict:
    """Execute the benchmark dataset using the configured provider and write JSON reports."""
    load_dotenv(BACKEND_DIR / ".env")
    load_dotenv(BACKEND_DIR.parent / ".env")

    dataset = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    provider = get_analysis_provider()
    model_name = (
        os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
        if provider.name == "gemini"
        else "mock-deterministic"
    )

    per_case_results: list[dict] = []
    for case in dataset:
        response = analyze_project_request(case["original_request"], provider=provider)
        per_case_results.append(evaluate_single_case(case, response))

    aggregate = evaluate_benchmark_results(per_case_results)
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    file_stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    report = {
        "timestamp": timestamp,
        "provider": provider.name,
        "model": model_name,
        "methodology": METHODOLOGY_SUMMARY,
        "aggregate_metrics": aggregate,
        "per_case_results": per_case_results,
    }

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    timestamped_path = REPORTS_DIR / f"benchmark_{file_stamp}.json"
    serialized = json.dumps(report, indent=2)
    timestamped_path.write_text(serialized, encoding="utf-8")
    LATEST_REPORT_PATH.write_text(serialized, encoding="utf-8")

    return report


def main() -> None:
    report = run_benchmark()
    agg = report["aggregate_metrics"]
    cls = agg["classification"]
    ev = agg["evidence"]
    miss = agg["missing_information"]

    print("=== BriefReady Benchmark Evaluation Summary ===")
    print(f"Timestamp : {report['timestamp']}")
    print(f"Provider  : {report['provider']} ({report['model']})")
    print(f"Dataset   : {agg['dataset_size']} cases")
    print(
        f"Classification -> P={cls['precision']:.2%}, R={cls['recall']:.2%}, F1={cls['f1']:.2%} "
        f"(TP={cls['tp']}, FP={cls['fp']}, FN={cls['fn']})"
    )
    print(
        f"Evidence       -> Grounding={ev['grounding_rate']:.2%} ({ev['grounded_quotes']}/{ev['total_quotes']}), "
        f"Unsupported retained={ev['unsupported_requirements_retained']}"
    )
    print(
        f"Missing Info   -> P={miss['precision']:.2%}, R={miss['recall']:.2%}, F1={miss['f1']:.2%} "
        f"(TP={miss['tp']}, FP={miss['fp']}, FN={miss['fn']})"
    )


if __name__ == "__main__":
    main()
