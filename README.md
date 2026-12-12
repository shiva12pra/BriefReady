# BriefReady

AI-powered Project Brief Review System for freelancers and small teams.

> **Current status:** Foundation setup (React + Vite + Tailwind CSS frontend connected to a FastAPI backend via `/api/health`). AI review features are not implemented yet.

## Project Structure

```text
BriefReady/
├── frontend/
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js
│   └── src/
│       ├── components/
│       │   └── ConnectionStatus.jsx
│       ├── services/
│       │   └── api.js
│       ├── App.jsx
│       ├── index.css
│       └── main.jsx
├── backend/
│   ├── requirements.txt
│   └── app/
│       ├── __init__.py
│       ├── main.py
│       ├── routes.py
│       └── schemas.py
├── .env.example
├── .gitignore
└── README.md
```

## Prerequisites

- **Node.js** (v18+ recommended) and **npm**
- **Python** (3.9+ recommended) and **pip**

## Environment Setup

Copy `.env.example` as needed and never commit `.env` files or real API keys:

- Backend loads `.env` from `backend/.env` or project-root `.env`. Set `AI_PROVIDER=gemini`, `GEMINI_API_KEY`, and `GEMINI_MODEL=gemini-3.5-flash-lite` (default) for real Gemini analysis, or `AI_PROVIDER=mock` for offline testing.
- Frontend reads `VITE_API_BASE_URL` from `frontend/.env` (defaults to `http://localhost:8000`).

## Running the Backend

From the `backend/` directory:

```powershell
# 1. Create and activate virtual environment (first time)
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Start the FastAPI server
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Health-check endpoint: `GET http://127.0.0.1:8000/api/health`

## Running the Frontend

From the `frontend/` directory:

```powershell
# 1. Install dependencies (first time)
npm install

# 2. Start the Vite dev server
npm run dev
```

Frontend URL: `http://localhost:5173`
