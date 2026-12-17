import { useCallback, useEffect, useRef, useState } from "react";
import AnalysisResults from "./components/AnalysisResults.jsx";
import ConnectionStatus from "./components/ConnectionStatus.jsx";
import DraftBriefEditor from "./components/DraftBriefEditor.jsx";
import EvaluationSummary from "./components/EvaluationSummary.jsx";
import RequestInput from "./components/RequestInput.jsx";
import {
  analyzeRequest,
  checkBackendHealth,
  fetchEvaluationSummary,
} from "./services/api.js";

function cloneDraftBrief(brief) {
  return {
    project_overview: brief.project_overview,
    confirmed_scope: [...brief.confirmed_scope],
    deliverables: [...brief.deliverables],
    features: [...brief.features],
    constraints: [...brief.constraints],
    deadline_and_timeline: [...brief.deadline_and_timeline],
    responsibilities: [...brief.responsibilities],
    acceptance_criteria: [...brief.acceptance_criteria],
    open_decisions: [...brief.open_decisions],
  };
}

export default function App() {
  const [healthStatus, setHealthStatus] = useState("checking");
  const [healthDetails, setHealthDetails] = useState(null);
  const [healthError, setHealthError] = useState(null);

  const [requestText, setRequestText] = useState("");
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [analyzeError, setAnalyzeError] = useState(null);
  const [analysisResult, setAnalysisResult] = useState(null);
  const [deliverables, setDeliverables] = useState([]);
  const [editableBrief, setEditableBrief] = useState(null);

  const [evaluationReport, setEvaluationReport] = useState(null);
  const [evaluationLoading, setEvaluationLoading] = useState(true);
  const [evaluationError, setEvaluationError] = useState(null);

  const analyzeAbortRef = useRef(null);

  const verifyConnection = useCallback(async (signal) => {
    setHealthStatus("checking");
    setHealthError(null);

    try {
      const data = await checkBackendHealth(signal);
      setHealthDetails(data);
      setHealthStatus("connected");
    } catch (err) {
      if (err.name === "AbortError") {
        return;
      }
      setHealthDetails(null);
      setHealthError(err.message || "Unable to reach the backend service.");
      setHealthStatus("disconnected");
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    verifyConnection(controller.signal);

    fetchEvaluationSummary(controller.signal)
      .then((data) => {
        setEvaluationReport(data);
        setEvaluationError(null);
      })
      .catch((err) => {
        if (err.name === "AbortError") return;
        setEvaluationError(err.message || "Unable to load benchmark evaluation.");
      })
      .finally(() => {
        setEvaluationLoading(false);
      });

    return () => {
      controller.abort();
      analyzeAbortRef.current?.abort();
    };
  }, [verifyConnection]);

  const handleAnalyze = async () => {
    if (isAnalyzing) return;

    const trimmed = requestText.trim();
    if (trimmed.length < 5) {
      setAnalyzeError("Please enter at least 5 characters to analyse.");
      return;
    }

    analyzeAbortRef.current?.abort();
    const controller = new AbortController();
    analyzeAbortRef.current = controller;

    setIsAnalyzing(true);
    setAnalyzeError(null);

    try {
      const data = await analyzeRequest(trimmed, controller.signal);
      setAnalysisResult(data);
      setDeliverables(data.deliverables.map((item) => ({ ...item })));
      setEditableBrief(cloneDraftBrief(data.draft_brief));
    } catch (err) {
      if (err.name === "AbortError") {
        return;
      }
      const isNetworkError = err.message === "Failed to fetch";
      if (isNetworkError) {
        setHealthStatus("disconnected");
        setHealthDetails(null);
        setHealthError("Cannot reach the backend server.");
      }
      const message = isNetworkError
        ? "Cannot reach the backend server. Make sure the FastAPI server is running."
        : err.message || "An unexpected error occurred during analysis.";
      setAnalyzeError(message);
    } finally {
      setIsAnalyzing(false);
    }
  };

  const handleToggleDeliverable = (index) => {
    setDeliverables((prev) =>
      prev.map((item, idx) =>
        idx === index ? { ...item, completed: !item.completed } : item
      )
    );
  };

  const handleResetBrief = () => {
    if (analysisResult?.draft_brief) {
      setEditableBrief(cloneDraftBrief(analysisResult.draft_brief));
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-4 py-4 sm:px-6">
          <div>
            <h1 className="text-xl font-bold tracking-tight text-slate-900 sm:text-2xl">
              BriefReady
            </h1>
            <p className="text-xs text-slate-600 sm:text-sm">
              AI-powered Project Brief Review System — clarify client
              requirements before development starts.
            </p>
          </div>

          <ConnectionStatus
            status={healthStatus}
            details={healthDetails}
            error={healthError}
            onRetry={() => verifyConnection()}
          />
        </div>
      </header>

      <main className="mx-auto max-w-6xl space-y-6 px-4 py-6 sm:px-6 sm:py-8">
        <RequestInput
          value={requestText}
          onChange={setRequestText}
          onSubmit={handleAnalyze}
          isLoading={isAnalyzing}
          error={analyzeError}
        />

        {isAnalyzing && (
          <div
            aria-live="polite"
            className="flex items-center gap-3 rounded-2xl border border-indigo-200 bg-indigo-50/70 px-5 py-4 text-sm font-medium text-indigo-900"
          >
            <span className="h-4 w-4 animate-spin rounded-full border-2 border-indigo-600 border-t-transparent" />
            Analysing client request, verifying evidence quotes, and preparing
            your draft brief...
          </div>
        )}

        {analysisResult && editableBrief && (
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12 lg:items-start">
            <div className="lg:col-span-7">
              <AnalysisResults
                result={analysisResult}
                deliverables={deliverables}
                onToggleDeliverable={handleToggleDeliverable}
              />
            </div>

            <div className="lg:sticky lg:top-6 lg:col-span-5">
              <DraftBriefEditor
                brief={editableBrief}
                onChange={setEditableBrief}
                onReset={handleResetBrief}
                analysisResult={analysisResult}
                deliverables={deliverables}
                evaluationReport={evaluationReport}
              />
            </div>
          </div>
        )}

        <EvaluationSummary
          evaluation={evaluationReport}
          error={evaluationError}
          isLoading={evaluationLoading}
        />
      </main>
    </div>
  );
}
