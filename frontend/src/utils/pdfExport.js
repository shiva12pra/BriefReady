import { jsPDF } from "jspdf";

const PAGE_MARGIN_X = 16;
const PAGE_TOP_Y = 22;
const PAGE_BOTTOM_MARGIN = 18;
const LINE_HEIGHT = 5.2;

/**
 * Normalize common Unicode punctuation/symbols so standard PDF Helvetica renders cleanly
 * without garbled glyphs while preserving Latin-1 characters and readable meaning.
 */
export function sanitizePdfText(value) {
  if (value === null || value === undefined) {
    return "";
  }
  return String(value)
    .replace(/\u2014/g, "--")
    .replace(/\u2013/g, "-")
    .replace(/[\u2018\u2019]/g, "'")
    .replace(/[\u201C\u201D]/g, '"')
    .replace(/\u2026/g, "...")
    .replace(/\u2022/g, "-")
    .replace(/\u00A0/g, " ")
    .replace(/\u20AC/g, "EUR ")
    .replace(/\u20B9/g, "INR ")
    .replace(/[\u2713\u2714\u2611]/g, "[x]")
    .replace(/[\u2610]/g, "[ ]")
    .replace(/[^\x09\x0A\x0D\x20-\xFF]/g, " ");
}

function cleanLines(items) {
  if (!Array.isArray(items)) return ["To be confirmed"];
  const cleaned = items.map((item) => String(item ?? "").trim()).filter(Boolean);
  return cleaned.length > 0 ? cleaned : ["To be confirmed"];
}

/**
 * Synchronize edited draft deliverable lines with the interactive checklist state.
 * Preserves any user edits/additions in `briefDeliverables` while attaching
 * checked/unchecked status from `checklistDeliverables`.
 */
export function synchronizeDeliverables(briefDeliverables, checklistDeliverables) {
  const checklist = Array.isArray(checklistDeliverables) ? checklistDeliverables : [];
  const editedLines = cleanLines(briefDeliverables);

  if (
    editedLines.length === 1 &&
    editedLines[0] === "To be confirmed" &&
    checklist.length === 0
  ) {
    return [];
  }

  const checklistByDesc = new Map();
  for (const item of checklist) {
    if (item?.description) {
      checklistByDesc.set(item.description.trim().toLowerCase(), item);
    }
  }

  const synced = [];
  const matchedKeys = new Set();

  for (const line of editedLines) {
    if (line === "To be confirmed") continue;
    const key = line.toLowerCase();
    const matched = checklistByDesc.get(key);
    if (matched) {
      matchedKeys.add(key);
      synced.push({
        description: line,
        completed: Boolean(matched.completed),
        evidence_quote: matched.evidence_quote || "",
      });
    } else {
      synced.push({
        description: line,
        completed: false,
        evidence_quote: "",
      });
    }
  }

  return synced;
}

function formatPercent(value) {
  if (typeof value !== "number" || Number.isNaN(value)) {
    return "N/A";
  }
  return `${(value * 100).toFixed(1)}%`;
}

export function buildBriefPdfDocument({
  analysisResult,
  editableBrief,
  deliverables,
  evaluationReport,
  generatedAt = new Date(),
}) {
  if (!analysisResult || !editableBrief) {
    throw new Error("Analysis results and draft brief are required to export a PDF.");
  }

  const doc = new jsPDF({
    orientation: "portrait",
    unit: "mm",
    format: "a4",
  });

  const pageWidth = doc.internal.pageSize.getWidth();
  const pageHeight = doc.internal.pageSize.getHeight();
  const contentWidth = pageWidth - PAGE_MARGIN_X * 2;
  const maxY = pageHeight - PAGE_BOTTOM_MARGIN;
  let y = PAGE_TOP_Y;

  const ensureSpace = (neededHeight = LINE_HEIGHT * 2) => {
    if (y + neededHeight > maxY) {
      doc.addPage();
      y = PAGE_TOP_Y;
    }
  };

  const writeWrappedText = (text, options = {}) => {
    const {
      fontSize = 10,
      fontStyle = "normal",
      color = [30, 41, 59],
      indent = 0,
      spacingAfter = 2,
    } = options;

    doc.setFont("helvetica", fontStyle);
    doc.setFontSize(fontSize);
    doc.setTextColor(...color);

    const safeText = sanitizePdfText(text);
    const wrapped = doc.splitTextToSize(safeText, contentWidth - indent);
    for (const line of wrapped) {
      ensureSpace(LINE_HEIGHT);
      doc.text(line, PAGE_MARGIN_X + indent, y);
      y += LINE_HEIGHT;
    }
    y += spacingAfter;
  };

  const writeSectionHeading = (title) => {
    ensureSpace(14);
    y += 2;
    doc.setDrawColor(203, 213, 225);
    doc.line(PAGE_MARGIN_X, y, pageWidth - PAGE_MARGIN_X, y);
    y += 5.5;
    doc.setFont("helvetica", "bold");
    doc.setFontSize(12);
    doc.setTextColor(15, 23, 42);
    doc.text(sanitizePdfText(title), PAGE_MARGIN_X, y);
    y += 6;
  };

  const writeBulletList = (items, emptyText = "To be confirmed") => {
    const normalized = Array.isArray(items)
      ? items.map((i) => String(i ?? "").trim()).filter(Boolean)
      : [];
    if (normalized.length === 0) {
      writeWrappedText(emptyText, {
        fontStyle: "italic",
        color: [100, 116, 139],
        indent: 2,
      });
      return;
    }
    for (const item of normalized) {
      writeWrappedText(`- ${item}`, { indent: 2, spacingAfter: 1.5 });
    }
  };

  // Document Title Banner
  doc.setFont("helvetica", "bold");
  doc.setFontSize(18);
  doc.setTextColor(15, 23, 42);
  doc.text("BriefReady - Project Brief Review Report", PAGE_MARGIN_X, y);
  y += 6.5;

  doc.setFont("helvetica", "normal");
  doc.setFontSize(9);
  doc.setTextColor(100, 116, 139);
  const providerLabel = analysisResult.provider
    ? `Analysis Provider: ${analysisResult.provider}`
    : "Analysis Provider: unknown";
  doc.text(
    sanitizePdfText(
      `Generated: ${generatedAt.toISOString().replace("T", " ").slice(0, 19)} UTC  |  ${providerLabel}`
    ),
    PAGE_MARGIN_X,
    y
  );
  y += 6;

  // 1. Original Client Request
  writeSectionHeading("1. Original Client Request");
  writeWrappedText(analysisResult.original_request || "To be confirmed", {
    color: [51, 65, 85],
    indent: 2,
  });

  // 2. Project Overview & Confirmed Scope (Latest Edited Draft)
  writeSectionHeading("2. Draft Brief Overview & Scope (Latest Edited)");
  writeWrappedText("Project Overview:", {
    fontStyle: "bold",
    fontSize: 10,
    spacingAfter: 1,
  });
  writeWrappedText(editableBrief.project_overview?.trim() || "To be confirmed", {
    indent: 2,
    spacingAfter: 2.5,
  });

  writeWrappedText("Confirmed Scope:", {
    fontStyle: "bold",
    fontSize: 10,
    spacingAfter: 1,
  });
  writeBulletList(editableBrief.confirmed_scope);

  writeWrappedText("Features:", {
    fontStyle: "bold",
    fontSize: 10,
    spacingAfter: 1,
  });
  writeBulletList(editableBrief.features);

  writeWrappedText("Constraints:", {
    fontStyle: "bold",
    fontSize: 10,
    spacingAfter: 1,
  });
  writeBulletList(editableBrief.constraints);

  writeWrappedText("Deadline and Timeline:", {
    fontStyle: "bold",
    fontSize: 10,
    spacingAfter: 1,
  });
  writeBulletList(editableBrief.deadline_and_timeline);

  writeWrappedText("Acceptance Criteria:", {
    fontStyle: "bold",
    fontSize: 10,
    spacingAfter: 1,
  });
  writeBulletList(editableBrief.acceptance_criteria);

  // 3. Confirmed Requirements (with Verbatim Evidence)
  writeSectionHeading("3. Confirmed Requirements");
  const confirmed = analysisResult.confirmed_requirements || [];
  if (confirmed.length === 0) {
    writeWrappedText("No explicit confirmed requirements were found in the original request.", {
      fontStyle: "italic",
      color: [100, 116, 139],
      indent: 2,
    });
  } else {
    confirmed.forEach((req, idx) => {
      writeWrappedText(`${idx + 1}. [${req.category}] ${req.description}`, {
        fontStyle: "bold",
        indent: 2,
        spacingAfter: 0.5,
      });
      writeWrappedText(`Evidence: "${req.evidence_quote}"`, {
        fontSize: 9,
        color: [71, 85, 105],
        indent: 6,
        spacingAfter: 2,
      });
    });
  }

  // 4. Unclear Requirements
  writeSectionHeading("4. Unclear Requirements");
  const unclear = analysisResult.unclear_requirements || [];
  if (unclear.length === 0) {
    writeWrappedText("No unclear requirements flagged.", {
      fontStyle: "italic",
      color: [100, 116, 139],
      indent: 2,
    });
  } else {
    unclear.forEach((item, idx) => {
      writeWrappedText(`${idx + 1}. ${item.description}`, {
        fontStyle: "bold",
        indent: 2,
        spacingAfter: 0.5,
      });
      writeWrappedText(`Why unclear: ${item.reason_unclear}`, {
        fontSize: 9,
        indent: 6,
        spacingAfter: 0.5,
      });
      writeWrappedText(`Clarification needed: ${item.clarification_needed}`, {
        fontSize: 9,
        indent: 6,
        spacingAfter: 0.5,
      });
      writeWrappedText(`Evidence: "${item.evidence_quote}"`, {
        fontSize: 9,
        color: [71, 85, 105],
        indent: 6,
        spacingAfter: 2,
      });
    });
  }

  // 5. Missing Information & Open Decisions
  writeSectionHeading("5. Missing Information & Open Decisions");
  const missing = analysisResult.missing_decisions || [];
  if (missing.length === 0) {
    writeWrappedText("No missing decisions detected.", {
      fontStyle: "italic",
      color: [100, 116, 139],
      indent: 2,
    });
  } else {
    missing.forEach((item, idx) => {
      writeWrappedText(
        `${idx + 1}. [${String(item.priority || "medium").toUpperCase()}] ${item.decision}`,
        {
          fontStyle: "bold",
          indent: 2,
          spacingAfter: 0.5,
        }
      );
      writeWrappedText(`Why it matters: ${item.why_it_matters}`, {
        fontSize: 9,
        color: [71, 85, 105],
        indent: 6,
        spacingAfter: 2,
      });
    });
  }

  writeWrappedText("Open Decisions (Draft Brief):", {
    fontStyle: "bold",
    fontSize: 10,
    spacingAfter: 1,
  });
  writeBulletList(editableBrief.open_decisions);

  // 6. Project Responsibilities (Latest Edited Draft)
  writeSectionHeading("6. Project Responsibilities");
  writeBulletList(editableBrief.responsibilities);

  // 7. Deliverables Checklist (Synchronised Status)
  writeSectionHeading("7. Deliverables Checklist");
  const syncedDeliverables = synchronizeDeliverables(
    editableBrief.deliverables,
    deliverables
  );
  if (syncedDeliverables.length === 0) {
    writeWrappedText("To be confirmed", {
      fontStyle: "italic",
      color: [100, 116, 139],
      indent: 2,
    });
  } else {
    const completedCount = syncedDeliverables.filter((d) => d.completed).length;
    writeWrappedText(
      `Status Summary: ${completedCount} / ${syncedDeliverables.length} completed`,
      {
        fontSize: 9,
        fontStyle: "bold",
        color: [71, 85, 105],
        indent: 2,
        spacingAfter: 1.5,
      }
    );
    syncedDeliverables.forEach((item) => {
      const box = item.completed ? "[x] COMPLETED" : "[ ] PENDING";
      writeWrappedText(`${box} - ${item.description}`, {
        fontStyle: "bold",
        indent: 2,
        spacingAfter: item.evidence_quote ? 0.5 : 1.5,
      });
      if (item.evidence_quote) {
        writeWrappedText(`Evidence: "${item.evidence_quote}"`, {
          fontSize: 9,
          color: [71, 85, 105],
          indent: 6,
          spacingAfter: 1.5,
        });
      }
    });
  }

  // 8. Prioritised Client Questions (with Reasons & Impact Areas)
  writeSectionHeading("8. Prioritised Client Questions");
  const questions = analysisResult.client_questions || [];
  if (questions.length === 0) {
    writeWrappedText("No follow-up client questions generated.", {
      fontStyle: "italic",
      color: [100, 116, 139],
      indent: 2,
    });
  } else {
    questions.forEach((q, idx) => {
      const priority = String(q.priority || "medium").toUpperCase();
      writeWrappedText(`${idx + 1}. [${priority}] ${q.question}`, {
        fontStyle: "bold",
        indent: 2,
        spacingAfter: 0.5,
      });
      if (q.related_item) {
        writeWrappedText(`Related item: ${q.related_item}`, {
          fontSize: 9,
          color: [71, 85, 105],
          indent: 6,
          spacingAfter: 0.5,
        });
      }
      if (q.reason) {
        writeWrappedText(`Priority reason: ${q.reason}`, {
          fontSize: 9,
          indent: 6,
          spacingAfter: 0.5,
        });
      }
      if (Array.isArray(q.impact_areas) && q.impact_areas.length > 0) {
        writeWrappedText(`Impact areas: ${q.impact_areas.join(", ")}`, {
          fontSize: 9,
          color: [55, 48, 163],
          indent: 6,
          spacingAfter: 2,
        });
      } else {
        y += 1.5;
      }
    });
  }

  // 9. System Benchmark Evaluation Summary (Clearly Separated from Single-Request Analysis)
  writeSectionHeading("9. System Benchmark Evaluation Summary (Offline Dataset)");
  writeWrappedText(
    "Note: These aggregate metrics measure BriefReady against a curated offline benchmark dataset and are separate from the single client request analysis above.",
    {
      fontSize: 8.5,
      fontStyle: "italic",
      color: [100, 116, 139],
      indent: 2,
      spacingAfter: 2,
    }
  );

  const metrics = evaluationReport?.aggregate_metrics;
  if (!evaluationReport || !metrics) {
    writeWrappedText(
      "Benchmark evaluation report is not available.",
      {
        fontStyle: "italic",
        color: [100, 116, 139],
        indent: 2,
      }
    );
  } else {
    const cls = metrics.classification || {};
    const ev = metrics.evidence || {};
    const miss = metrics.missing_information || {};

    writeWrappedText(
      `Provider / Model: ${evaluationReport.provider || "unknown"} (${evaluationReport.model || "unknown"})  |  Evaluated At: ${evaluationReport.timestamp || "unknown"}`,
      { fontSize: 9, indent: 2, spacingAfter: 1 }
    );
    writeWrappedText(`Dataset Size: ${metrics.dataset_size ?? 0} cases`, {
      fontSize: 9,
      indent: 2,
      spacingAfter: 1,
    });
    writeWrappedText(
      `Classification: F1 ${formatPercent(cls.f1)} (Precision ${formatPercent(cls.precision)}, Recall ${formatPercent(cls.recall)})`,
      { fontSize: 9.5, indent: 2, spacingAfter: 1 }
    );
    writeWrappedText(
      `Evidence Grounding: ${formatPercent(ev.grounding_rate)} (${ev.grounded_quotes ?? 0}/${ev.total_quotes ?? 0} quotes verified), Unsupported retained: ${ev.unsupported_requirements_retained ?? 0}`,
      { fontSize: 9.5, indent: 2, spacingAfter: 1 }
    );
    writeWrappedText(
      `Missing Information Detection: F1 ${formatPercent(miss.f1)} (Precision ${formatPercent(miss.precision)}, Recall ${formatPercent(miss.recall)})`,
      { fontSize: 9.5, indent: 2, spacingAfter: 1.5 }
    );
    if (evaluationReport.methodology) {
      writeWrappedText(`Methodology: ${evaluationReport.methodology}`, {
        fontSize: 8.5,
        color: [71, 85, 105],
        indent: 2,
      });
    }
  }

  // Add running header (from page 2+) & Page X of Y footer on all pages
  const totalPages = doc.getNumberOfPages();
  for (let pageNum = 1; pageNum <= totalPages; pageNum += 1) {
    doc.setPage(pageNum);
    if (pageNum > 1) {
      doc.setFont("helvetica", "normal");
      doc.setFontSize(8.5);
      doc.setTextColor(148, 163, 184);
      doc.text("BriefReady - Project Brief Review Report", PAGE_MARGIN_X, 12);
    }
    doc.setFont("helvetica", "normal");
    doc.setFontSize(8.5);
    doc.setTextColor(148, 163, 184);
    doc.text(
      `Page ${pageNum} of ${totalPages}`,
      pageWidth - PAGE_MARGIN_X,
      pageHeight - 10,
      { align: "right" }
    );
    doc.text(
      "BriefReady | Evidence-Grounded Project Brief Review",
      PAGE_MARGIN_X,
      pageHeight - 10
    );
  }

  const dateSlug = generatedAt.toISOString().slice(0, 10);
  const filename = `briefready-project-brief-${dateSlug}.pdf`;
  return { doc, filename, pageCount: totalPages };
}

export function downloadBriefPdf(params) {
  const { doc, filename, pageCount } = buildBriefPdfDocument(params);
  doc.save(filename);
  return { filename, pageCount };
}
