# BriefReady

**BriefReady** is an AI-powered Project Brief Review System for freelancers and small teams.

Clients often send project requests that are vague, incomplete, or missing key decisions (*"Build a modern website ASAP"*). BriefReady analyses a pasted client request **before development starts**, separates confirmed facts from assumptions, and produces an evidence-backed review, prioritised clarification questions, and an editable draft brief ready for PDF export.

---

## What BriefReady Does

When you paste a client's project request, BriefReady breaks it down into seven analysis sections plus an editable draft brief:

- **A. Original Request** — Preserves the exact text the client sent.
- **B. Confirmed Requirements** — Only what the client explicitly stated, categorized and backed by a verbatim quote from the request.
- **C. Unclear Requirements** — Statements that are ambiguous or underspecified, with why they are unclear and what needs clarification.
- **D. Missing Decisions** — Important project details not mentioned at all (e.g., deadline, content ownership, acceptance criteria), ranked by priority (`high`, `medium`, `low`).
- **E. Vague Terms** — Subjective words like *"modern"*, *"fast"*, or *"ASAP"* flagged with their exact context.
- **F. Deliverables Checklist** — Interactive checklist of confirmed deliverables synchronized with the draft brief.
- **G. Client Questions** — Prioritised follow-up questions with priority explanations and impact areas, ready to copy individually or all at once.
- **Editable Draft Brief** — Built strictly from confirmed requirements only; unspecified sections display **`To be confirmed`** so nothing is silently invented.

> **Strict Evidence Rule:** Every confirmed requirement, unclear item, deliverable, and vague term must include a verbatim quote from the original request. Fabricated quotes are automatically rejected.

---

## Round 3 Improvements (CodeEncoders India 2026)

1. **Intelligent Question Prioritisation (`backend/app/question_prioritizer.py`)**
   - Deterministically ranks `client_questions` from `HIGH` → `MEDIUM` → `LOW` without an extra LLM call.
   - Assigns each question a clear `reason` and one or more `impact_areas` (`Project scope`, `Deliverables`, `Responsibilities`, `Acceptance criteria`), deduplicates repeated questions, and safely handles malformed entries.
2. **Requirement Evaluation System (`backend/app/evaluator.py`, `backend/run_benchmark.py`, `frontend/src/components/EvaluationSummary.jsx`)**
   - Evaluates BriefReady against a manually labelled 12-case benchmark dataset (`backend/benchmarks/dataset.json`).
   - Measures requirement classification Precision/Recall/F1, verbatim evidence grounding rate, unsupported requirements retained, and missing-information detection Precision/Recall/F1.
   - Surfaces pre-computed benchmark metrics in a separate collapsible UI panel via `GET /api/evaluation/latest`.
3. **Professional PDF Export (`frontend/src/utils/pdfExport.js`)**
   - Exports a multi-page A4 PDF (`briefready-project-brief-YYYY-MM-DD.pdf`) using `jspdf`.
   - Captures the **latest edited** `DraftBrief`, synchronized deliverables checklist status (`[x] COMPLETED` / `[ ] PENDING`), confirmed/unclear/missing items, prioritised client questions (with reasons and impact areas), and the offline benchmark evaluation summary.

---

## Architecture & Request Flow

1. **Health Check:** On load, the React frontend calls `GET /api/health` to display live backend connectivity in the header (`ConnectionStatus.jsx`).
2. **Analysis Request:** Submitting text in `RequestInput.jsx` sends `POST /api/analyze` (`{ "original_request": "..." }`) with double-submit prevention.
3. **AI Extraction (`ai_service.py`):** `GeminiAnalysisProvider` (`google-genai` structured output) or explicit `MockAnalysisProvider` classifies the request using `SYSTEM_INSTRUCTION` (`prompts.py`).
4. **Evidence Validation & Repair (`validation.py`):** `validate_analysis_evidence()` verifies every `evidence_quote` against `original_request`. If any quote is unsupported, `analyze_project_request()` performs **one repair attempt** via `build_repair_prompt()`. Persistent failures return `HTTP 422` (`evidence_validation_failed`).
5. **Post-Processing (`question_prioritizer.py`, `brief_builder.py`):** Client questions are deterministically prioritised and `build_draft_brief()` programmatically builds the assumption-free `DraftBrief` (using `"To be confirmed"` for missing items).
6. **Review & Export (`AnalysisResults.jsx`, `DraftBriefEditor.jsx`, `pdfExport.js`):** Users review Sections A–G, toggle deliverables, edit any draft brief section, copy questions/brief, or download the formatted PDF.

---

## API Endpoints

| Method | Path | Responsibility |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Returns service health (`status`, `service`, `version`) without exposing secrets. |
| `POST` | `/api/analyze` | Validates `original_request` (5–15,000 non-whitespace chars), runs AI analysis + evidence validation (max 1 repair attempt), prioritises questions, and returns `AnalyzeResponse`. Maps failures to `422` (invalid input / evidence validation failed), `502` (provider error), `503` (missing config), and `504` (timeout). |
| `GET` | `/api/evaluation/latest` | Returns the latest pre-generated benchmark report from `backend/benchmarks/latest_report.json` (`404` if not yet generated). |

---

## Tech Stack

- **Frontend:** React 19, Vite 6, Tailwind CSS v4, `jspdf`
- **Backend:** Python, FastAPI, Pydantic v2, `uvicorn`, `python-dotenv`
- **AI Integration:** Google Gen AI SDK (`google-genai`) using `gemini-3.5-flash-lite` (plus an explicit `mock` mode for offline testing)
- **Testing:** `pytest` + `httpx` (backend), Node built-in test runner `node --test` (PDF export unit tests), Playwright `@playwright/test` (E2E browser tests)

---

## Project Structure

```text
BriefReady/
├── .env.example
├── .gitignore
├── README.md
├── backend/
│   ├── pytest.ini
│   ├── requirements.txt
│   ├── run_benchmark.py               # Standalone benchmark runner
│   ├── app/
│   │   ├── __init__.py
│   │   ├── ai_service.py              # Gemini & explicit mock analysis providers
│   │   ├── brief_builder.py           # Assumption-free draft brief generator
│   │   ├── evaluator.py               # Deterministic benchmark evaluator
│   │   ├── main.py                    # FastAPI app, dotenv loading & CORS setup
│   │   ├── prompts.py                 # Strict analysis & repair prompts
│   │   ├── question_prioritizer.py    # Deterministic question ranking & impact areas
│   │   ├── routes.py                  # /api/health, /api/analyze, /api/evaluation/latest
│   │   ├── schemas.py                 # Pydantic request/response models
│   │   └── validation.py              # Verbatim evidence quote validator
│   ├── benchmarks/
│   │   ├── dataset.json               # 12-case manually labelled benchmark dataset
│   │   ├── latest_report.json         # Latest generated benchmark report
│   │   └── reports/                   # Timestamped benchmark JSON reports
│   └── tests/
│       └── test_analyze.py            # Backend unit & integration tests
└── frontend/
    ├── index.html
    ├── package.json
    ├── playwright.config.js
    ├── vite.config.js
    ├── src/
    │   ├── App.jsx
    │   ├── index.css
    │   ├── main.jsx
    │   ├── components/
    │   │   ├── AnalysisResults.jsx
    │   │   ├── ConnectionStatus.jsx
    │   │   ├── DraftBriefEditor.jsx
    │   │   ├── EvaluationSummary.jsx  # Benchmark evaluation summary panel
    │   │   └── RequestInput.jsx
    │   ├── services/
    │   │   └── api.js
    │   └── utils/
    │       ├── clipboard.js
    │       └── pdfExport.js           # Client-side A4 PDF generator
    └── tests/
        ├── e2e/
        │   └── briefready.spec.js     # Playwright E2E tests
        └── unit/
            └── pdfExport.test.mjs     # PDF export unit tests
```

---

## Local Setup

### Prerequisites

- **Git**
- **Node.js** (v18+ recommended) and **npm**
- **Python** (3.9+ recommended) and **pip**
- A **Google Gemini API key** *(optional — set `AI_PROVIDER=mock` to run offline without a key)*

### 1. Clone the Repository

```bash
git clone https://github.com/shiva12pra/BriefReady.git
cd BriefReady
```

### 2. Configure Environment Variables

Create `backend/.env` (never commit `.env` files or API keys to Git):

```env
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
AI_PROVIDER=gemini
GEMINI_API_KEY=your-gemini-api-key-here
GEMINI_MODEL=gemini-3.5-flash-lite
AI_TIMEOUT_SECONDS=30
```

- `AI_PROVIDER`: `"gemini"` (default) or `"mock"` for offline testing. Never silently falls back to mock mode.
- `AI_TIMEOUT_SECONDS`: Optional request timeout in seconds (defaults to `30.0`).
- `VITE_API_BASE_URL`: Optional frontend override in `frontend/.env` (defaults to `http://localhost:8000`).

### 3. Start the Backend

From `backend/`:

```powershell
# Windows PowerShell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

```bash
# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Verify it is running at `http://127.0.0.1:8000/api/health`.

### 4. Start the Frontend

From `frontend/`:

```bash
npm install
npm run dev
```

Open `http://localhost:5173` in your browser.

---

## Running Tests

**Backend tests** (from `backend/`):
```bash
pytest -v
```

**Frontend PDF export unit tests** (from `frontend/`):
```bash
node --test tests/unit/pdfExport.test.mjs
```

**Frontend production build** (from `frontend/`):
```bash
npm run build
```

**End-to-end browser tests** (from `frontend/`):
> **Prerequisite:** Google Chrome must be installed (`playwright.config.js` uses `channel: "chrome"`), with the backend running in `mock` mode (`AI_PROVIDER=mock`) on port `8000` and the Vite dev server running on port `5173`.
```bash
npm run test:e2e
```

---

## Benchmark Evaluation & Methodology

BriefReady includes a deterministic evaluation suite (`backend/run_benchmark.py`) run offline against a **12-case manually labelled dataset** (`backend/benchmarks/dataset.json`) spanning college, e-commerce, portfolio, booking, mobile, educational, consulting, event, restaurant, SaaS, nonprofit, and fitness projects.

### How Metrics Are Calculated
- **Classification (Precision, Recall, F1):** Micro-averaged 1-to-1 greedy matching of grounded `confirmed_requirements` against expected requirements using category compatibility and normalized quote substring / token Jaccard overlap (`>= 0.40`). Ungrounded predictions never count as true positives.
- **Evidence Grounding:** Percentage of `evidence_quote` values across `confirmed_requirements`, `unclear_requirements`, `vague_terms`, and `deliverables` that appear verbatim in `original_request`.
- **Unsupported Retained:** Count of `confirmed_requirements` whose `evidence_quote` is absent from `original_request`.
- **Missing-Information Detection (Precision, Recall, F1):** Micro-averaged matching of `missing_decisions` mapped into canonical buckets (`deadline`, `content_responsibility`, `acceptance_criteria`).

### Running the Benchmark

From `backend/` (uses the configured `AI_PROVIDER` in `backend/.env` or your shell):
```bash
python run_benchmark.py
```

### Recorded Benchmark Results (`mock` provider — NOT live Gemini performance)

The report stored in `backend/benchmarks/latest_report.json` (`2026-12-17T08:26:15Z`) was executed with **`AI_PROVIDER=mock` (`mock-deterministic`)** for deterministic verification and does **not** represent live Gemini model accuracy:

- **Dataset Size:** `12` cases
- **Classification:** Precision `100.00%` | Recall `73.53%` | F1 `84.75%` (`TP=25`, `FP=0`, `FN=9`)
- **Evidence Grounding:** `100.00%` (`56/56` quotes verified), Unsupported retained: `0`
- **Missing-Information Detection:** Precision `100.00%` | Recall `100.00%` | F1 `100.00%` (`TP=25`, `FP=0`, `FN=0`)

---

## Deployment Overview

- **Backend (Render):**
  - **Root Directory:** `backend`
  - **Build Command:** `pip install -r requirements.txt`
  - **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
  - **Environment Variables:** `AI_PROVIDER=gemini`, `GEMINI_API_KEY`, `GEMINI_MODEL=gemini-3.5-flash-lite`, `CORS_ORIGINS=<exact-frontend-origin>`
  - **CORS Note:** `CORS_ORIGINS` must list exact scheme + host origins with **no trailing slash** (e.g., `https://brief-ready-pi-gold.vercel.app,http://localhost:5173`).
  - **Cold Starts:** On Render's free tier, idle services sleep after ~15 minutes; the first request after sleep may take ~30–50 seconds while the backend wakes up.
- **Frontend (Vercel):**
  - **Root Directory:** `frontend`
  - **Build Command:** `npm run build`
  - **Output Directory:** `dist`
  - **Environment Variable:** `VITE_API_BASE_URL=<your-render-backend-url>` (no trailing slash). Never expose `GEMINI_API_KEY` in frontend environment variables.
