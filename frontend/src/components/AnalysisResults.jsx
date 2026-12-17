import { useState } from "react";
import { copyToClipboard } from "../utils/clipboard.js";

const PRIORITY_STYLES = {
  high: "border-rose-200 bg-rose-50 text-rose-700",
  medium: "border-amber-200 bg-amber-50 text-amber-700",
  low: "border-slate-200 bg-slate-100 text-slate-700",
};

function PriorityBadge({ priority }) {
  const style = PRIORITY_STYLES[priority] || PRIORITY_STYLES.medium;
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold uppercase ${style}`}
    >
      {priority}
    </span>
  );
}

function EvidenceQuote({ quote }) {
  return (
    <blockquote className="mt-2 rounded-lg border-l-4 border-slate-300 bg-slate-50 px-3 py-2 text-xs text-slate-700">
      <span className="font-semibold text-slate-500">Evidence: </span>
      <span className="font-mono text-slate-800">&ldquo;{quote}&rdquo;</span>
    </blockquote>
  );
}

function EmptySection({ message }) {
  return <p className="text-sm text-slate-500 italic">{message}</p>;
}

export default function AnalysisResults({
  result,
  deliverables,
  onToggleDeliverable,
}) {
  const [copiedQuestionIndex, setCopiedQuestionIndex] = useState(null);
  const [copiedAllQuestions, setCopiedAllQuestions] = useState(false);

  const completedCount = deliverables.filter((item) => item.completed).length;

  const copyText = async (text, onSuccess) => {
    const copied = await copyToClipboard(text);
    if (copied) {
      onSuccess();
    }
  };

  const handleCopyAllQuestions = () => {
    const formatted = result.client_questions
      .map(
        (q, idx) =>
          `${idx + 1}. [${q.priority.toUpperCase()}] ${q.question} (Re: ${q.related_item})`
      )
      .join("\n");
    copyText(formatted, () => {
      setCopiedAllQuestions(true);
      setTimeout(() => setCopiedAllQuestions(false), 2000);
    });
  };

  const handleCopySingleQuestion = (questionText, index) => {
    copyText(questionText, () => {
      setCopiedQuestionIndex(index);
      setTimeout(() => setCopiedQuestionIndex(null), 1500);
    });
  };

  return (
    <div className="space-y-6">
      {/* A. Original Request */}
      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-3 flex items-center justify-between gap-2">
          <h2 className="text-base font-semibold text-slate-900">
            A. Original Request
          </h2>
          {result.provider && (
            <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-xs font-medium text-slate-600">
              Provider: {result.provider}
            </span>
          )}
        </div>
        <p className="whitespace-pre-wrap rounded-xl bg-slate-50 p-4 text-sm leading-relaxed text-slate-800">
          {result.original_request}
        </p>
      </section>

      {/* B. Confirmed Requirements */}
      <section className="rounded-2xl border border-emerald-200 bg-white p-5 shadow-sm">
        <div className="mb-3 flex items-center justify-between gap-2">
          <h2 className="text-base font-semibold text-emerald-950">
            B. Confirmed Requirements
          </h2>
          <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-xs font-semibold text-emerald-800">
            {result.confirmed_requirements.length}
          </span>
        </div>

        {result.confirmed_requirements.length === 0 ? (
          <EmptySection message="No explicit confirmed requirements were found in the original request." />
        ) : (
          <ul className="space-y-3">
            {result.confirmed_requirements.map((req, idx) => (
              <li
                key={`${req.description}-${idx}`}
                className="rounded-xl border border-emerald-100 bg-emerald-50/40 p-4"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <p className="text-sm font-medium text-slate-900">
                    {req.description}
                  </p>
                  <span className="rounded-full border border-emerald-200 bg-emerald-100 px-2.5 py-0.5 text-xs font-medium text-emerald-800 capitalize">
                    {req.category}
                  </span>
                </div>
                <EvidenceQuote quote={req.evidence_quote} />
              </li>
            ))}
          </ul>
        )}
      </section>

      {/* C. Unclear Requirements */}
      <section className="rounded-2xl border border-amber-200 bg-white p-5 shadow-sm">
        <div className="mb-3 flex items-center justify-between gap-2">
          <h2 className="text-base font-semibold text-amber-950">
            C. Unclear Requirements
          </h2>
          <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-semibold text-amber-800">
            {result.unclear_requirements.length}
          </span>
        </div>

        {result.unclear_requirements.length === 0 ? (
          <EmptySection message="No unclear requirements flagged." />
        ) : (
          <ul className="space-y-3">
            {result.unclear_requirements.map((item, idx) => (
              <li
                key={`${item.description}-${idx}`}
                className="rounded-xl border border-amber-100 bg-amber-50/40 p-4"
              >
                <p className="text-sm font-semibold text-slate-900">
                  {item.description}
                </p>
                <p className="mt-1 text-xs text-slate-700">
                  <span className="font-semibold">Why unclear: </span>
                  {item.reason_unclear}
                </p>
                <p className="mt-1 text-xs text-amber-900">
                  <span className="font-semibold">Clarification needed: </span>
                  {item.clarification_needed}
                </p>
                <EvidenceQuote quote={item.evidence_quote} />
              </li>
            ))}
          </ul>
        )}
      </section>

      {/* D. Missing Decisions */}
      <section className="rounded-2xl border border-rose-200 bg-white p-5 shadow-sm">
        <div className="mb-3 flex items-center justify-between gap-2">
          <h2 className="text-base font-semibold text-rose-950">
            D. Missing Decisions
          </h2>
          <span className="rounded-full bg-rose-100 px-2.5 py-0.5 text-xs font-semibold text-rose-800">
            {result.missing_decisions.length}
          </span>
        </div>

        {result.missing_decisions.length === 0 ? (
          <EmptySection message="No missing decisions detected." />
        ) : (
          <ul className="space-y-3">
            {result.missing_decisions.map((item, idx) => (
              <li
                key={`${item.decision}-${idx}`}
                className="rounded-xl border border-rose-100 bg-rose-50/40 p-4"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <p className="text-sm font-semibold text-slate-900">
                    {item.decision}
                  </p>
                  <PriorityBadge priority={item.priority} />
                </div>
                <p className="mt-1.5 text-xs text-slate-700">
                  <span className="font-semibold">Why it matters: </span>
                  {item.why_it_matters}
                </p>
              </li>
            ))}
          </ul>
        )}
      </section>

      {/* E. Vague Terms */}
      <section className="rounded-2xl border border-amber-200 bg-white p-5 shadow-sm">
        <div className="mb-3 flex items-center justify-between gap-2">
          <h2 className="text-base font-semibold text-slate-900">
            E. Vague Terms
          </h2>
          <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-semibold text-amber-800">
            {result.vague_terms.length}
          </span>
        </div>

        {result.vague_terms.length === 0 ? (
          <EmptySection message="No vague words or phrases detected." />
        ) : (
          <ul className="space-y-3">
            {result.vague_terms.map((item, idx) => (
              <li
                key={`${item.term}-${idx}`}
                className="rounded-xl border border-amber-100 bg-amber-50/30 p-4"
              >
                <div className="flex items-center gap-2">
                  <span className="rounded-md bg-amber-200/80 px-2 py-0.5 font-mono text-xs font-semibold text-amber-950">
                    {item.term}
                  </span>
                  <span className="text-xs text-slate-700">
                    {item.reason_vague}
                  </span>
                </div>
                <EvidenceQuote quote={item.evidence_quote} />
              </li>
            ))}
          </ul>
        )}
      </section>

      {/* F. Deliverables Checklist */}
      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-3 flex items-center justify-between gap-2">
          <h2 className="text-base font-semibold text-slate-900">
            F. Deliverables Checklist
          </h2>
          <span className="text-xs font-medium text-slate-600">
            {completedCount} / {deliverables.length} completed
          </span>
        </div>

        {deliverables.length === 0 ? (
          <EmptySection message="No explicit deliverables were confirmed in the request." />
        ) : (
          <ul className="space-y-3">
            {deliverables.map((item, idx) => (
              <li
                key={`${item.description}-${idx}`}
                className="rounded-xl border border-slate-200 bg-slate-50/60 p-4"
              >
                <label className="flex cursor-pointer items-start gap-3">
                  <input
                    type="checkbox"
                    checked={item.completed}
                    onChange={() => onToggleDeliverable(idx)}
                    className="mt-1 h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                  />
                  <div className="flex-1">
                    <span
                      className={`text-sm font-medium ${
                        item.completed
                          ? "text-slate-400 line-through"
                          : "text-slate-900"
                      }`}
                    >
                      {item.description}
                    </span>
                    <EvidenceQuote quote={item.evidence_quote} />
                  </div>
                </label>
              </li>
            ))}
          </ul>
        )}
      </section>

      {/* G. Client Questions */}
      <section className="rounded-2xl border border-indigo-200 bg-white p-5 shadow-sm">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-base font-semibold text-slate-900">
            G. Client Questions
          </h2>

          {result.client_questions.length > 0 && (
            <button
              type="button"
              onClick={handleCopyAllQuestions}
              className="rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700 transition hover:bg-indigo-100"
            >
              {copiedAllQuestions ? "Copied All Questions!" : "Copy All Questions"}
            </button>
          )}
        </div>

        {result.client_questions.length === 0 ? (
          <EmptySection message="No follow-up client questions generated." />
        ) : (
          <ul className="space-y-3">
            {result.client_questions.map((item, idx) => (
              <li
                key={`${item.question}-${idx}`}
                className="rounded-xl border border-slate-200 bg-slate-50/60 p-4"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <PriorityBadge priority={item.priority} />
                      <span className="text-xs text-slate-500">
                        {item.related_item}
                      </span>
                    </div>
                    <p className="text-sm font-medium text-slate-900">
                      {item.question}
                    </p>
                    {item.reason && (
                      <p className="text-xs text-slate-600">
                        <span className="font-semibold text-slate-700">
                          Why this priority:{" "}
                        </span>
                        {item.reason}
                      </p>
                    )}
                    {Array.isArray(item.impact_areas) &&
                      item.impact_areas.length > 0 && (
                        <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
                          <span className="text-[11px] font-semibold text-slate-500 uppercase">
                            Impact:
                          </span>
                          {item.impact_areas.map((area) => (
                            <span
                              key={area}
                              className="rounded-md border border-indigo-200 bg-indigo-50 px-2 py-0.5 text-[11px] font-medium text-indigo-800"
                            >
                              {area}
                            </span>
                          ))}
                        </div>
                      )}
                  </div>

                  <button
                    type="button"
                    onClick={() => handleCopySingleQuestion(item.question, idx)}
                    className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 transition hover:bg-slate-100"
                  >
                    {copiedQuestionIndex === idx ? "Copied!" : "Copy"}
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
