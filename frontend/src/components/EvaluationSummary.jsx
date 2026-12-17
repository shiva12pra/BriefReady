import { useState } from "react";

function formatPercent(value) {
  if (typeof value !== "number" || Number.isNaN(value)) {
    return "N/A";
  }
  return `${(value * 100).toFixed(1)}%`;
}

export default function EvaluationSummary({ evaluation, error, isLoading }) {
  const [isExpanded, setIsExpanded] = useState(false);

  const metrics = evaluation?.aggregate_metrics;
  const cls = metrics?.classification;
  const evidence = metrics?.evidence;
  const missing = metrics?.missing_information;

  return (
    <section
      aria-label="Benchmark Evaluation Summary"
      className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-base font-semibold text-slate-900">
              System Benchmark Evaluation
            </h2>
            <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-xs font-medium text-slate-600">
              Curated Dataset (Separate from single-request analysis)
            </span>
          </div>
          <p className="mt-1 text-xs text-slate-500">
            Measured offline against manually labelled client project requests.
          </p>
        </div>

        <button
          type="button"
          onClick={() => setIsExpanded((prev) => !prev)}
          className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-100"
        >
          {isExpanded ? "Hide Benchmark Details" : "View Benchmark Metrics"}
        </button>
      </div>

      {isExpanded && (
        <div className="mt-4 space-y-4 border-t border-slate-100 pt-4">
          {isLoading && (
            <p className="text-xs text-slate-500">
              Loading benchmark evaluation report...
            </p>
          )}

          {!isLoading && error && (
            <p className="text-xs text-rose-600">
              Could not load benchmark report: {error}
            </p>
          )}

          {!isLoading && !error && !evaluation && (
            <p className="text-xs text-slate-500 italic">
              No benchmark report has been generated yet. Run{" "}
              <code className="rounded bg-slate-100 px-1 py-0.5 font-mono">
                python run_benchmark.py
              </code>{" "}
              in <code className="rounded bg-slate-100 px-1 py-0.5 font-mono">backend/</code>{" "}
              to generate real metrics.
            </p>
          )}

          {!isLoading && !error && evaluation && metrics && (
            <>
              <div className="flex flex-wrap gap-3 text-xs text-slate-600">
                <span>
                  <strong className="text-slate-800">Dataset Size:</strong>{" "}
                  {metrics.dataset_size} cases
                </span>
                <span>
                  <strong className="text-slate-800">Provider / Model:</strong>{" "}
                  {evaluation.provider} ({evaluation.model})
                </span>
                <span>
                  <strong className="text-slate-800">Evaluated At:</strong>{" "}
                  {evaluation.timestamp}
                </span>
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <div className="rounded-xl border border-emerald-200 bg-emerald-50/40 p-3.5">
                  <p className="text-xs font-semibold text-emerald-900">
                    Classification (P / R / F1)
                  </p>
                  <p className="mt-1 text-lg font-bold text-slate-900">
                    {formatPercent(cls?.f1)}
                    <span className="ml-1 text-xs font-normal text-slate-600">
                      F1
                    </span>
                  </p>
                  <p className="mt-1 text-xs text-slate-600">
                    Precision {formatPercent(cls?.precision)} · Recall{" "}
                    {formatPercent(cls?.recall)}
                  </p>
                </div>

                <div className="rounded-xl border border-indigo-200 bg-indigo-50/40 p-3.5">
                  <p className="text-xs font-semibold text-indigo-900">
                    Evidence Grounding
                  </p>
                  <p className="mt-1 text-lg font-bold text-slate-900">
                    {formatPercent(evidence?.grounding_rate)}
                  </p>
                  <p className="mt-1 text-xs text-slate-600">
                    {evidence?.grounded_quotes} / {evidence?.total_quotes} quotes
                    verified
                  </p>
                </div>

                <div className="rounded-xl border border-amber-200 bg-amber-50/40 p-3.5">
                  <p className="text-xs font-semibold text-amber-900">
                    Unsupported Retained
                  </p>
                  <p className="mt-1 text-lg font-bold text-slate-900">
                    {evidence?.unsupported_requirements_retained ?? 0}
                  </p>
                  <p className="mt-1 text-xs text-slate-600">
                    Unverified confirmed items kept
                  </p>
                </div>

                <div className="rounded-xl border border-rose-200 bg-rose-50/40 p-3.5">
                  <p className="text-xs font-semibold text-rose-900">
                    Missing Info Detection
                  </p>
                  <p className="mt-1 text-lg font-bold text-slate-900">
                    {formatPercent(missing?.f1)}
                    <span className="ml-1 text-xs font-normal text-slate-600">
                      F1
                    </span>
                  </p>
                  <p className="mt-1 text-xs text-slate-600">
                    Precision {formatPercent(missing?.precision)} · Recall{" "}
                    {formatPercent(missing?.recall)}
                  </p>
                </div>
              </div>

              {evaluation.methodology && (
                <p className="rounded-xl bg-slate-50 px-3.5 py-2.5 text-xs leading-relaxed text-slate-600">
                  <strong className="text-slate-800">How metrics are calculated: </strong>
                  {evaluation.methodology}
                </p>
              )}
            </>
          )}
        </div>
      )}
    </section>
  );
}
