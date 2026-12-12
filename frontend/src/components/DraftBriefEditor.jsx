import { useState } from "react";
import { copyToClipboard } from "../utils/clipboard.js";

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

export default function DraftBriefEditor({ brief, onChange, onReset }) {
  const [copied, setCopied] = useState(false);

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

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={onReset}
            className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-600 transition hover:bg-slate-50"
          >
            Reset
          </button>
          <button
            type="button"
            onClick={handleCopyBrief}
            className="rounded-lg bg-slate-900 px-3.5 py-1.5 text-xs font-semibold text-white transition hover:bg-slate-800"
          >
            {copied ? "Copied Brief!" : "Copy Brief"}
          </button>
        </div>
      </div>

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
              <label
                htmlFor={`brief-${section.key}`}
                className="mb-1.5 block text-xs font-semibold tracking-wide text-slate-700 uppercase"
              >
                {section.label}
              </label>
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
