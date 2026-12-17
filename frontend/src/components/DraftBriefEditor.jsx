import { useState } from "react";
import { copyToClipboard } from "../utils/clipboard.js";
import {
  downloadBriefPdf,
  synchronizeDeliverables,
} from "../utils/pdfExport.js";

const BRIEF_LIST_SECTIONS = [
  { key: "confirmed_scope", label: "Confirmed Scope" },
  { key: "deliverables", label: "Deliverables" },
  { key: "features", label: "Features" },
  { key: "constraints", label: "Constraints" },
  { key: "deadline_and_timeline", label: "Deadline and Timeline" },
  { key: "responsibilities", label: "Responsibilities" },
  { key: "acceptance_criteria", label: "Acceptance Criteria" },
  { key: "open_decisions", label: "Open Decisions" },
];

function formatBriefAsText(brief) {
  const lines = [
    "# Project Brief (Draft)",
    "",
    "## Project Overview",
    brief.project_overview?.trim() || "To be confirmed",
  ];

  for (const section of BRIEF_LIST_SECTIONS) {
    lines.push("", `## ${section.label}`);
    const items = (brief[section.key] || [])
      .map((item) => item.trim())
      .filter(Boolean);
    if (items.length === 0) {
      lines.push("- To be confirmed");
    } else {
      for (const item of items) {
        lines.push(`- ${item}`);
      }
    }
  }

  return lines.join("\n");
}

export default function DraftBriefEditor({
  brief,
  onChange,
  onReset,
  analysisResult,
  deliverables = [],
  evaluationReport = null,
}) {
  const [copied, setCopied] = useState(false);
  const [isExportingPdf, setIsExportingPdf] = useState(false);
  const [pdfError, setPdfError] = useState(null);

  const syncedDeliverables = synchronizeDeliverables(
    brief.deliverables,
    deliverables
  );
  const completedDeliverablesCount = syncedDeliverables.filter(
    (d) => d.completed
  ).length;

  const handleOverviewChange = (value) => {
    onChange({
      ...brief,
      project_overview: value,
    });
  };

  const handleSectionChange = (key, rawText) => {
    const lines = rawText.split("\n");
    onChange({
      ...brief,
      [key]: lines,
    });
  };

  const handleCopyBrief = async () => {
    const ok = await copyToClipboard(formatBriefAsText(brief));
    if (ok) {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  const handleDownloadPdf = async () => {
    if (isExportingPdf) return;
    setIsExportingPdf(true);
    setPdfError(null);

    try {
      await Promise.resolve();
      downloadBriefPdf({
        analysisResult,
        editableBrief: brief,
        deliverables,
        evaluationReport,
      });
    } catch (err) {
      setPdfError(err?.message || "Failed to generate PDF report.");
    } finally {
      setIsExportingPdf(false);
    }
  };

  return (
    <aside className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-4">
        <div>
          <h2 className="text-base font-semibold text-slate-900">
            Editable Draft Brief
          </h2>
          <p className="text-xs text-slate-500">
            Built from confirmed requirements only. Edit any section before
            copying.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={onReset}
            disabled={isExportingPdf}
            className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-600 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
          >
            Reset
          </button>
          <button
            type="button"
            onClick={handleCopyBrief}
            disabled={isExportingPdf}
            className="rounded-lg bg-slate-900 px-3.5 py-1.5 text-xs font-semibold text-white transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {copied ? "Copied Brief!" : "Copy Brief"}
          </button>
          <button
            type="button"
            onClick={handleDownloadPdf}
            disabled={isExportingPdf || !analysisResult}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:bg-slate-300"
          >
            {isExportingPdf && (
              <span
                aria-hidden="true"
                className="h-3 w-3 animate-spin rounded-full border-2 border-white border-t-transparent"
              />
            )}
            {isExportingPdf ? "Generating PDF..." : "Download PDF"}
          </button>
        </div>
      </div>

      {pdfError && (
        <div
          role="alert"
          className="mb-4 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-700"
        >
          <strong className="font-semibold">PDF export failed: </strong>
          {pdfError}
        </div>
      )}

      <div className="space-y-4">
        <div>
          <label
            htmlFor="brief-project-overview"
            className="mb-1.5 block text-xs font-semibold tracking-wide text-slate-700 uppercase"
          >
            Project Overview
          </label>
          <textarea
            id="brief-project-overview"
            rows={2}
            value={brief.project_overview}
            onChange={(e) => handleOverviewChange(e.target.value)}
            className="w-full rounded-xl border border-slate-200 bg-slate-50/70 px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:bg-white focus:ring-2 focus:ring-indigo-500/20 focus:outline-none"
          />
        </div>

        {BRIEF_LIST_SECTIONS.map((section) => {
          const items = brief[section.key] || ["To be confirmed"];
          const textValue = items.join("\n");
          const rowCount = Math.max(2, Math.min(items.length + 1, 6));

          return (
            <div key={section.key}>
              <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2">
                <label
                  htmlFor={`brief-${section.key}`}
                  className="block text-xs font-semibold tracking-wide text-slate-700 uppercase"
                >
                  {section.label}
                </label>
                {section.key === "deliverables" &&
                  syncedDeliverables.length > 0 && (
                    <span className="rounded-full border border-slate-200 bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600">
                      Checklist synced: {completedDeliverablesCount} /{" "}
                      {syncedDeliverables.length} completed
                    </span>
                  )}
              </div>
              <textarea
                id={`brief-${section.key}`}
                rows={rowCount}
                value={textValue}
                onChange={(e) =>
                  handleSectionChange(section.key, e.target.value)
                }
                className="w-full rounded-xl border border-slate-200 bg-slate-50/70 px-3 py-2 text-sm leading-relaxed text-slate-900 focus:border-indigo-500 focus:bg-white focus:ring-2 focus:ring-indigo-500/20 focus:outline-none"
              />
            </div>
          );
        })}
      </div>
    </aside>
  );
}
