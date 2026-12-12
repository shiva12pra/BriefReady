# BriefReady

**BriefReady** is an AI-powered Project Brief Review System for freelancers and small teams.

Clients often send project requests that are vague, incomplete, or missing key decisions (*"Build a modern website ASAP"*). BriefReady analyses a pasted client request **before development starts**, separates confirmed facts from assumptions, and produces a clean, editable draft brief alongside prioritised follow-up questions.

---

## What BriefReady Does

When you paste a client's project request, BriefReady breaks it down into seven clear sections:

- **Original Request** — Preserves the exact text the client sent.
- **Confirmed Requirements** — Only what the client explicitly stated, backed by a verbatim quote from the request.
- **Unclear Requirements** — Statements that are ambiguous or underspecified, with what needs clarification.
- **Missing Decisions** — Important project details not mentioned at all (e.g., deadline, content ownership, acceptance criteria), ranked by priority.
- **Vague Terms** — Subjective words like *"modern"*, *"fast"*, or *"ASAP"* flagged with their exact context.
- **Deliverables Checklist** — Interactive checklist of confirmed deliverables.
- **Client Questions** — Prioritised questions ready to copy and send back to the client.
- **Editable Draft Brief** — Built strictly from confirmed requirements only; unspecified sections display **`To be confirmed`** so nothing is silently invented.

> **Strict Evidence Rule:** Every confirmed requirement, unclear item, deliverable, and vague term must include an exact quote from the original request. Fabricated quotes are automatically rejected.

---

## Tech Stack

- **Frontend:** React, Vite, Tailwind CSS
- **Backend:** Python, FastAPI, Pydantic
- **AI Integration:** Google Gen AI SDK (`google-genai`) using `gemini-3.5-flash-lite` (plus an explicit `mock` mode for offline testing)
- **Testing:** `pytest` (backend) and Playwright (end-to-end browser tests)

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
│   ├── app/
│   │   ├── __init__.py
│   │   ├── ai_service.py      # Gemini & explicit mock analysis providers
│   │   ├── brief_builder.py   # Assumption-free draft brief generator
│   │   ├── main.py            # FastAPI app & CORS setup
│   │   ├── prompts.py         # Strict analysis & repair prompts
│   │   ├── routes.py          # GET /api/health & POST /api/analyze
│   │   ├── schemas.py         # Pydantic request/response models
│   │   └── validation.py      # Verbatim evidence quote validator
│   └── tests/
│       └── test_analyze.py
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
    │   │   └── RequestInput.jsx
    │   ├── services/
    │   │   └── api.js
    │   └── utils/
    │       └── clipboard.js
    └── tests/
        └── e2e/
            └── briefready.spec.js
```

---

## Local Setup

### Prerequisites

- **Node.js** (v18+) and **npm**
- **Python** (3.9+) and **pip**
- A **Google Gemini API key** *(optional — you can use `AI_PROVIDER=mock` to test locally without a key)*

### 1. Configure Environment Variables

Create `backend/.env` (never commit `.env` files or API keys to Git):

```env
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
AI_PROVIDER=gemini
GEMINI_API_KEY=your-gemini-api-key-here
GEMINI_MODEL=gemini-3.5-flash-lite
```

*(To run offline without an API key, set `AI_PROVIDER=mock` and leave `GEMINI_API_KEY` empty.)*

### 2. Start the Backend

From `backend/`:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Verify it is running at `http://127.0.0.1:8000/api/health`.

### 3. Start the Frontend

From `frontend/`:

```powershell
npm install
npm run dev
```

Open `http://localhost:5173` in your browser.

---

## Running Tests

**Backend tests** (from `backend/`):
```powershell
pytest -v
```

**Frontend production build** (from `frontend/`):
```powershell
npm run build
```

**End-to-end browser tests** (from `frontend/`, with backend running in `mock` mode and frontend dev server running):
```powershell
npm run test:e2e
```

---

## Deployment Overview

- **Backend (Render):** Root Directory `backend`, Build Command `pip install -r requirements.txt`, Start Command `uvicorn app.main:app --host 0.0.0.0 --port $PORT`. Set `AI_PROVIDER=gemini`, `GEMINI_API_KEY`, `GEMINI_MODEL=gemini-3.5-flash-lite`, and `CORS_ORIGINS=<your-frontend-url>`.
- **Frontend (Vercel):** Root Directory `frontend`, Build Command `npm run build`, Output Directory `dist`. Set `VITE_API_BASE_URL=<your-render-backend-url>`. Never expose `GEMINI_API_KEY` in frontend environment variables.
