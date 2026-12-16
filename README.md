# ClimaMed AI

ClimaMed AI is a research and demonstration prototype for **climate-informed pharmaceutical demand forecasting and inventory decision support**.

> **Scope & Safety Notice:** ClimaMed AI is a decision-support research prototype. It is **not** a diagnostic system, prescribing tool, or automated medicine-ordering system. Phase 2 establishes the core full-stack application foundation only; domain schemas, datasets, forecasting models, inventory calculations, and recommendation engines belong to subsequent phases.

---

## Technology Stack

### Backend
- Python 3.13
- FastAPI
- Uvicorn
- SQLAlchemy 2.x
- Alembic
- SQLite
- Pydantic & `pydantic-settings`
- `pytest` & `httpx`

### Frontend
- React 18
- Vite
- TypeScript
- Tailwind CSS
- Recharts
- React Router

---

## Repository Structure

```text
ClimaMed-AI/
├── backend/
│   ├── alembic/
│   │   ├── versions/
│   │   ├── env.py
│   │   └── script.py.mako
│   ├── app/
│   │   ├── api/
│   │   │   ├── deps.py
│   │   │   └── v1/
│   │   │       ├── endpoints/
│   │   │       │   └── health.py
│   │   │       └── router.py
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   ├── exceptions.py
│   │   │   └── security.py
│   │   ├── db/
│   │   │   ├── base.py
│   │   │   └── session.py
│   │   └── main.py
│   ├── tests/
│   │   ├── conftest.py
│   │   ├── test_config_and_auth.py
│   │   └── test_health.py
│   ├── .env.example
│   ├── .gitignore
│   ├── alembic.ini
│   └── requirements.txt
├── frontend/
│   ├── public/
│   │   └── favicon.svg
│   ├── src/
│   │   ├── assets/
│   │   ├── components/
│   │   ├── hooks/
│   │   ├── layouts/
│   │   ├── pages/
│   │   ├── services/
│   │   ├── types/
│   │   ├── App.tsx
│   │   ├── index.css
│   │   ├── main.tsx
│   │   └── vite-env.d.ts
│   ├── .env.example
│   ├── .gitignore
│   ├── index.html
│   ├── package-lock.json
│   ├── package.json
│   ├── postcss.config.js
│   ├── tailwind.config.js
│   ├── tsconfig.app.json
│   ├── tsconfig.json
│   ├── tsconfig.node.json
│   └── vite.config.ts
├── .gitignore
└── README.md
```

---

## Python Environment & Backend Setup (Windows PowerShell)

All commands below assume you start in the repository root (`ClimaMed-AI`).

1. Navigate to the backend directory and create the Python 3.13 virtual environment:

```powershell
cd backend
py -3.13 -m venv .venv
```

> If `py` is not yet on your PowerShell `PATH` after installing Python 3.13, you can invoke the installed Python 3.13 executable directly (for example `& "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe" -m venv .venv`).

2. Install backend dependencies using the virtual environment's Python executable (this works without modifying Windows PowerShell execution policies):

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

3. (Optional) Create a local `.env` file from the example template:

```powershell
Copy-Item .env.example .env
```

4. Start the FastAPI development server (from `backend/`):

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

> **Working Directory Note:** Run `uvicorn`, `alembic`, and `pytest` from inside `backend/` so `app` imports, `alembic.ini`, and relative `DATABASE_URL` overrides resolve consistently. When `DATABASE_URL` is not overridden, the backend anchors both `.env` lookup and the default SQLite file (`backend/climamed.db`) to the `backend/` directory regardless of the terminal's working directory.

Once running:
- Root metadata: `http://127.0.0.1:8000/`
- Interactive API docs: `http://127.0.0.1:8000/docs`
- Health endpoint: `http://127.0.0.1:8000/api/v1/health`

---

## Frontend Setup & Startup (Windows PowerShell)

1. Open a second PowerShell terminal and navigate to `frontend`:

```powershell
cd frontend
```

2. Install Node.js dependencies:

```powershell
npm.cmd install
```

> Using `npm.cmd` (rather than `npm`, which resolves to `npm.ps1`) avoids Windows PowerShell script execution policy blocks without altering global system settings.

3. (Optional) Create a local `.env.local` file from `.env.example`:

```powershell
Copy-Item .env.example .env.local
```

4. Start the Vite development server:

```powershell
npm.cmd run dev
```

The frontend dev server runs at `http://localhost:5173` and connects to `VITE_API_BASE_URL` (default `http://localhost:8000`). To preview the production build locally after running `npm.cmd run build`, run `npm.cmd run preview` (served on `http://localhost:4173`, which is included in the backend's default CORS origins).

---

## Environment Configuration

### Backend (`backend/.env.example`)

| Variable | Default | Description |
| --- | --- | --- |
| `APP_NAME` | `"ClimaMed AI API"` | Service display name |
| `APP_VERSION` | `"0.2.0"` | API version string |
| `ENVIRONMENT` | `"development"` | Runtime environment name |
| `DEBUG` | `true` | FastAPI debug flag |
| `API_V1_PREFIX` | `"/api/v1"` | Versioned API route prefix |
| `DATABASE_URL` | `<backend>/climamed.db` (`sqlite:///...`) | SQLAlchemy database connection URL (`backend/.env.example` provides `sqlite:///./climamed.db`) |
| `CORS_ORIGINS` | `'["http://localhost:5173","http://127.0.0.1:5173","http://localhost:4173","http://127.0.0.1:4173"]'` | Allowed frontend CORS origins for Vite dev (`5173`) and preview (`4173`) |
| `AUTH_ENABLED` | `false` | Auth preparation toggle (disabled in Phase 2; `/api/v1/health` remains public) |

### Frontend (`frontend/.env.example`)

| Variable | Default | Description |
| --- | --- | --- |
| `VITE_API_BASE_URL` | `http://localhost:8000` | Base URL for the FastAPI backend |

---

## API Health Endpoint

`GET /api/v1/health`

Remains publicly accessible regardless of `AUTH_ENABLED`. Returns HTTP `200 OK` when the application and SQLite database connectivity check (`SELECT 1`) succeed, or HTTP `503 Service Unavailable` with `"status": "degraded"` if the database check fails (diagnostic details are logged server-side and omitted from production responses).

Example `200 OK` response:

```json
{
  "status": "ok",
  "service": "ClimaMed AI API",
  "version": "0.2.0",
  "environment": "development",
  "auth_mode": "prototype_unauthenticated",
  "database": {
    "status": "connected",
    "dialect": "sqlite",
    "detail": null
  },
  "timestamp": "2026-12-15T00:00:00Z"
}
```

---

## Testing & Verification

### Backend (`pytest`)

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

### Frontend (TypeScript Check & Production Build)

```powershell
cd frontend
npm.cmd run typecheck
npm.cmd run build
```
