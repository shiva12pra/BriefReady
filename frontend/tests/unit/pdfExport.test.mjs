import assert from "node:assert/strict";
import test from "node:test";
import {
  buildBriefPdfDocument,
  sanitizePdfText,
  synchronizeDeliverables,
} from "../../src/utils/pdfExport.js";

test("synchronizeDeliverables preserves edited lines and attaches checklist state", () => {
  const synced = synchronizeDeliverables(
    ["Portfolio website", "Custom edited deliverable"],
    [
      {
        description: "Portfolio website",
        evidence_quote: "Build a portfolio website.",
        completed: true,
      },
    ]
  );

  assert.equal(synced.length, 2);
  assert.deepEqual(synced[0], {
    description: "Portfolio website",
    completed: true,
    evidence_quote: "Build a portfolio website.",
  });
  assert.deepEqual(synced[1], {
    description: "Custom edited deliverable",
    completed: false,
    evidence_quote: "",
  });
});

test("sanitizePdfText normalizes typographic Unicode without crashing", () => {
  const cleaned = sanitizePdfText(
    "Café — “Modern” site • €5,000 & ₹50,000 ✓"
  );
  assert.ok(cleaned.includes("Café"));
  assert.ok(cleaned.includes("--"));
  assert.ok(cleaned.includes('"Modern"'));
  assert.ok(cleaned.includes("EUR 5,000"));
  assert.ok(cleaned.includes("INR 50,000"));
  assert.ok(cleaned.includes("[x]"));
});

test("buildBriefPdfDocument handles missing evaluation, empty sections, and error cases", () => {
  assert.throws(
    () => buildBriefPdfDocument({ analysisResult: null, editableBrief: null }),
    /required to export a PDF/
  );

  const { doc, filename, pageCount } = buildBriefPdfDocument({
    analysisResult: {
      original_request: "Build a site — café & bakery.",
      confirmed_requirements: [],
      unclear_requirements: [],
      missing_decisions: [],
      vague_terms: [],
      deliverables: [],
      client_questions: [],
      provider: "mock",
    },
    editableBrief: {
      project_overview: "To be confirmed",
      confirmed_scope: ["To be confirmed"],
      deliverables: ["To be confirmed"],
      features: ["To be confirmed"],
      constraints: ["To be confirmed"],
      deadline_and_timeline: ["To be confirmed"],
      responsibilities: ["To be confirmed"],
      acceptance_criteria: ["To be confirmed"],
      open_decisions: ["To be confirmed"],
    },
    deliverables: [],
    evaluationReport: null,
    generatedAt: new Date("2026-12-17T10:00:00Z"),
  });

  assert.equal(filename, "briefready-project-brief-2026-12-17.pdf");
  assert.ok(pageCount >= 1);
  const rawPdf = doc.output("arraybuffer");
  const text = Buffer.from(rawPdf).toString("latin1");
  assert.ok(text.startsWith("%PDF-"));
  assert.ok(text.includes("Benchmark evaluation report is not available."));
  assert.ok(text.includes("Page 1 of "));
});

test("buildBriefPdfDocument paginates long multi-page content cleanly", () => {
  const longQuestions = Array.from({ length: 22 }, (_, idx) => ({
    question: `Clarification question #${idx + 1}: Please confirm the detailed requirements for module ${idx + 1} including user roles and edge cases.`,
    priority: idx % 2 === 0 ? "high" : "medium",
    related_item: `Module ${idx + 1}`,
    reason: "Affects project scope and deliverables significantly.",
    impact_areas: ["Project scope", "Deliverables"],
  }));

  const { doc, pageCount } = buildBriefPdfDocument({
    analysisResult: {
      original_request: "Long multi-page request. ".repeat(35),
      confirmed_requirements: [
        {
          description: "Core platform deliverable",
          evidence_quote: "Long multi-page request.",
          category: "deliverable",
        },
      ],
      unclear_requirements: [],
      missing_decisions: [],
      vague_terms: [],
      deliverables: [
        {
          description: "Core platform deliverable",
          evidence_quote: "Long multi-page request.",
          completed: true,
        },
      ],
      client_questions: longQuestions,
      provider: "mock",
    },
    editableBrief: {
      project_overview: "Edited multi-page brief overview.",
      confirmed_scope: ["Core platform deliverable"],
      deliverables: ["Core platform deliverable"],
      features: ["To be confirmed"],
      constraints: ["To be confirmed"],
      deadline_and_timeline: ["To be confirmed"],
      responsibilities: ["Client provides content."],
      acceptance_criteria: ["To be confirmed"],
      open_decisions: ["To be confirmed"],
    },
    deliverables: [
      {
        description: "Core platform deliverable",
        evidence_quote: "Long multi-page request.",
        completed: true,
      },
    ],
    evaluationReport: {
      timestamp: "2026-12-17T08:26:15Z",
      provider: "mock",
      model: "mock-deterministic",
      methodology: "Deterministic evaluation.",
      aggregate_metrics: {
        dataset_size: 12,
        classification: { precision: 1.0, recall: 0.75, f1: 0.8571 },
        evidence: { grounding_rate: 1.0, grounded_quotes: 56, total_quotes: 56, unsupported_requirements_retained: 0 },
        missing_information: { precision: 1.0, recall: 1.0, f1: 1.0 },
      },
    },
  });

  assert.ok(pageCount >= 2, `Expected multi-page PDF, got ${pageCount} pages`);
  const text = Buffer.from(doc.output("arraybuffer")).toString("latin1");
  assert.ok(text.includes("Page 2 of "));
  assert.ok(text.includes("[x] COMPLETED - Core platform deliverable"));
  assert.ok(text.includes("Edited multi-page brief overview."));
  assert.ok(text.includes("Dataset Size: 12 cases"));
});
