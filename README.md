# InsightAI — Autonomous Data Analysis Web Application

> **An enterprise-grade, privacy-first analytics platform that turns raw CSV and Excel datasets into interactive visualizations, exploratory data profiles, statistical trends, and natural language insights.**

[![Phase](https://img.shields.io/badge/Phase-E%3A%20Complete%20%26%20Ready%20for%20Demo-success.svg)](#roadmap)
[![Stack](https://img.shields.io/badge/Stack-FastAPI%20%7C%20DuckDB%20%7C%20React%20%7C%20TypeScript%20%7C%20Vite-blue.svg)](#technology-stack)
[![Tests](https://img.shields.io/badge/Tests-146%2F146%20Passing-brightgreen.svg)](#running-tests)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](#license)

---

## 1. What is InsightAI?

**InsightAI** is an AI-powered autonomous data analysis workspace bridging the gap between raw data files and executive decision-making. Non-technical and technical users can:
- **Upload Datasets:** Ingest CSV, TSV, and Excel (`.xlsx`, `.xls`) files up to 50MB via drag-and-drop, with instant multi-worksheet selection.
- **Automated Data Cleaning:** Evaluate quality scores (0–100), trim whitespace, standardize casing, impute missing values, and handle outliers safely with non-destructive reversible Parquet versioning.
- **Automated Dashboard Generation:** Instantly synthesize publication-ready dashboards with grounded KPI metric cards, comparative period-over-period deltas, and diverse charts.
- **Power BI-Style Coordinated Cross-Filtering:** Filter across all charts, tables, and KPIs simultaneously by clicking data points or using the dynamic filter bar.
- **Natural-Language Chartboard Editor:** Modify charts using plain English instructions (*"Change this to a line chart"*, *"Sort by value descending"*) with built-in undo history and direct GUI controls.
- **Optional Meaningful 3D Visualizations:** 3D scatter plots with interactive orbit and depth cues, plus accessible 2D toggle.
- **Clean Dashboard URLs & Public Sharing:** Human-readable slugs (`/dashboards/sales-performance`) with collision handling, plus cryptographic read-only presentation sharing (`/d/shared/:token`).
- **Automated Profiling & EDA:** Instantly inspect dataset completeness, duplicate rows, missing value percentages, and full statistical distributions.
- **Natural Language Querying (NLQ):** Ask plain-language analytical questions (*"What are the top 5 regions by sales?"*) and receive grounded DuckDB SQL answers locally.
- **Statistical Trends & Forecasting:** Calculate Pearson/Spearman correlations, ANOVA/t-tests, OLS regression trends, and prediction interval forecasts.
- **Multi-Format Exports:** Download cleaned datasets and print-ready executive summary PDF reports.

---

## 2. Technology Stack

| Layer | Technologies | Purpose |
| :--- | :--- | :--- |
| **Frontend** | React 19, TypeScript 5.x, Vite, Tailwind CSS v3.4 | High-performance, accessible, responsive analytics UI |
| **Data Viz** | Plotly.js, react-plotly.js, Lucide React | Interactive charting, zoom, pan, tooltip inspection, and export |
| **API Client** | Axios with Session Interceptor | Type-safe REST communication with automated session isolation |
| **Frontend Tests** | Vitest, React Testing Library | Component and integration state verification (47 passing tests) |
| **Backend** | Python 3.13+, FastAPI, Uvicorn, Pydantic v2 | High-throughput asynchronous REST API & schema validation |
| **Data Engine** | Pandas >= 2.2, DuckDB, NumPy, openpyxl | In-memory analytical SQL, Parquet storage, fast statistics |
| **Backend Tests** | Pytest, HTTPX | Unit and API integration testing (71 passing tests) |
| **PDF Engine** | ReportLab | Two-pass dynamic canvas executive report generator |
| **AI Layer** | Pluggable Adapter (OpenAI, Claude, Ollama, Mock) | Safe query generation; offline deterministic fallback |

---

## 3. Project Structure

```
d:/Final Year Project/
├── backend/                  # FastAPI application & analytical engines
│   ├── app/                  # Application core, API routes, and services
│   │   ├── api/              # Versioned API routes (/api/v1/...)
│   │   ├── core/             # Configuration, logging, and security boundaries
│   │   ├── models/           # Pydantic v2 schemas and validation contracts
│   │   └── services/         # Analytical, file, query, and profiling engines
│   ├── storage/              # Ephemeral session data (Parquet files, untracked)
│   ├── tests/                # Pytest unit, integration, and E2E lifecycle tests
│   └── requirements.txt      # Pinned Python dependencies
├── frontend/                 # React + TypeScript + Vite application
│   ├── src/                  # Components, layouts, hooks, pages, and styles
│   │   ├── components/       # Common primitives, dataset, chart, and NLQ UI
│   │   ├── context/          # Global session & active dataset state
│   │   ├── pages/            # View routes (Dashboard, Datasets, Profiling, etc.)
│   │   └── services/         # Axios API client and error mappers
│   ├── dist/                 # Optimized production build artifacts
│   └── package.json          # Frontend dependencies and scripts
├── docs/                     # Architectural blueprints & engineering specs
│   ├── ARCHITECTURE.md       # System design, data pipeline, and security model
│   ├── PROJECT_REQUIREMENTS.md # Functional & Non-Functional Requirements
│   ├── IMPLEMENTATION_PLAN.md# Phased build sequence and milestones
│   ├── ACCEPTANCE_CRITERIA.md# Measurable acceptance criteria for all phases
│   ├── DESIGN_SYSTEM.md      # UI design tokens, typography, and accessibility
│   └── PROGRESS_LOG.md       # Chronological engineering decisions
├── README.md                 # Project overview and quickstart guide
├── PROJECT_STATUS.md         # Current health, completed phases, and metrics
├── TASK_TRACKER.md           # Granular task tracking with strict verification states
├── PHASE_CHECKLIST.md        # Checklists for Phase 0 through Phase 9
├── TEST_REPORT.md            # Comprehensive test verification records
├── HANDOFF.md                # Maintenance and handoff instructions
├── CHANGELOG.md              # Semantic release notes and version history
├── .gitignore                # Protects secrets, node_modules, and user data
└── .env.example              # Environment variable template
```

---

## 4. Prerequisites

Before running InsightAI, verify the following are installed:
- **Python:** Version 3.13+ installed and added to your `PATH`.
- **Node.js:** Version 20+ or 24+ with `npm` installed.
- **Git:** Version 2.40+ installed.
- **OS:** Windows 10/11, macOS, or Linux.

---

## 5. Environment Setup & Installation

### Step 1: Clone and Configure Environment Files
```bash
# Clone the repository (or navigate to workspace)
cd "d:/Final Year Project"

# Configure root environment file
copy .env.example .env
```

Review `.env` settings:
```ini
ENVIRONMENT=development
DEBUG=True
PORT=8000
HOST=127.0.0.1
CORS_ORIGINS=["http://localhost:5173","http://127.0.0.1:5173"]
STORAGE_DIR=storage/sessions
MAX_UPLOAD_SIZE_MB=50
SESSION_EXPIRY_HOURS=24

# AI Configuration (Optional)
AI_PROVIDER=mock
AI_API_KEY=
AI_MODEL_NAME=gpt-4o-mini
AI_TEMPERATURE=0.2
```

### Step 2: Backend Setup
```powershell
cd "d:\Final Year Project\backend"

# Create Python virtual environment
python -m venv .venv

# Activate virtual environment
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux/macOS:
# source .venv/bin/activate

# Install pinned dependencies
pip install -r requirements.txt
```

### Step 3: Frontend Setup
```powershell
cd "d:\Final Year Project\frontend"

# Install npm dependencies
npm install
```

---

## 6. Running the Application (Windows PowerShell)

InsightAI runs as two decoupled services: the FastAPI analytical backend and the Vite React frontend.

### Terminal 1: Start Backend Server
```powershell
cd "d:\Final Year Project"
.\backend\.venv\Scripts\uvicorn.exe app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
```
- **Backend API:** `http://127.0.0.1:8000`
- **Health Diagnostic:** `http://127.0.0.1:8000/api/v1/health`
- **Swagger Interactive API Docs:** `http://127.0.0.1:8000/docs`

### Terminal 2: Start Frontend Server
```powershell
cd "d:\Final Year Project\frontend"
npm run dev
```
- **Web Application Workspace:** `http://localhost:5173`

---

## 7. Running Quality Checks & Tests

All tests can be executed locally from PowerShell.

### Backend Automated Tests (Pytest)
```powershell
cd "d:\Final Year Project"
.\backend\.venv\Scripts\python.exe -m pytest
```
*Executes all 71 unit, integration, and end-to-end lifecycle tests.*

### Frontend Automated Tests (Vitest)
```powershell
cd "d:\Final Year Project\frontend"
npm test
```
*Executes all 47 component, hook, and user journey tests across 12 test suites.*

### Frontend Linting
```powershell
cd "d:\Final Year Project\frontend"
npm run lint
```
*Runs `oxlint` across 52 source files with 0 errors and 0 warnings.*

### Frontend Production Build
```powershell
cd "d:\Final Year Project\frontend"
npm run build
```
*Executes `tsc -b && vite build` verifying 100% type safety and emitting production bundles.*

---

## 8. Optional AI Configuration

InsightAI features a pluggable AI adapter designed with strict privacy boundaries:
- **Raw User Data Rows are NEVER sent to LLMs.**
- Only column headers, inferred types, and aggregate statistical summaries are included in prompt schemas.
- If no external API key is supplied, InsightAI automatically operates in **Offline / Mock Mode** using a deterministic SQL rule engine.

To connect an external provider, configure the backend `.env`:

### OpenAI
```ini
AI_PROVIDER=openai
AI_API_KEY=sk-...
AI_MODEL_NAME=gpt-4o-mini
AI_TEMPERATURE=0.2
```

### Anthropic Claude
```ini
AI_PROVIDER=anthropic
AI_API_KEY=sk-ant-...
AI_MODEL_NAME=claude-3-5-sonnet-20241022
AI_TEMPERATURE=0.2
```

### Local Ollama
```ini
AI_PROVIDER=ollama
AI_API_KEY=ollama
AI_MODEL_NAME=llama3.2
AI_TEMPERATURE=0.2
```

---

## 9. Troubleshooting & FAQ

### 1. `ModuleNotFoundError: No module named 'app'` when running Uvicorn
- **Cause:** Running `uvicorn` from the repository root without specifying `--app-dir backend`.
- **Solution:** Pass `--app-dir backend` or `cd backend` before invoking `uvicorn app.main:app`.

### 2. Windows Python venv executable access issue
- **Cause:** `pyvenv.cfg` pointing to a moved or uninstalled Python directory.
- **Solution:** Verify `backend\.venv\pyvenv.cfg` points to the active Python installation path (e.g. `C:\Users\<user>\AppData\Local\Programs\Python\Python313`).

### 3. Frontend Cannot Connect to Backend
- **Cause:** Backend server not running or CORS mismatch.
- **Solution:** Verify backend is healthy at `http://127.0.0.1:8000/api/v1/health` and verify `VITE_API_BASE_URL` in `frontend/.env` is set to `http://127.0.0.1:8000/api/v1`.

### 4. Port 8000 or 5173 Already in Use
- **Cause:** Another process is listening on the default port.
- **Solution:** Run backend on another port (`--port 8001`) and update `VITE_API_BASE_URL=http://127.0.0.1:8001/api/v1`.

---

## 10. Security & Architectural Limitations

1. **Session Sandboxing vs. User IAM:**
   - InsightAI uses client-generated transient `X-Session-ID` tokens to partition datasets into dedicated disk folders.
   - This provides workspace isolation for demonstrations and team workflows, but **does not constitute cryptographic user authentication**. For production enterprise multi-tenant deployments, an identity provider (OAuth2, OIDC, SAML) must be placed in front of the API.
2. **File Size Boundaries:**
   - Ingestion enforces a hard 50MB ceiling client-side and server-side to safeguard memory bounds and guarantee sub-second DuckDB query latencies.
3. **Data Retention:**
   - Datasets are stored as Apache Parquet files locally on disk under `storage/sessions/{session_id}/` for 24 hours before automatic purging.
4. **SQL Sandboxing:**
   - DuckDB queries generated by the NLQ engine are strictly validated: only read-only `SELECT` statements are executed against virtual Parquet views. Destructive commands (`DROP`, `DELETE`, `INSERT`, `UPDATE`, `ALTER`, `ATTACH`) are rejected before execution.

---

## 11. Roadmap & Verification Status

- [x] **Phase 0: Project Blueprint & Engineering Rules** (Verified)
- [x] **Phase 1: Project Scaffolding, Core Infrastructure & Health Baseline** (Verified)
- [x] **Phase 2: Dataset Ingestion, Storage & Session Management** (Verified)
- [x] **Phase 3: Automated Data Profiling & Exploratory Data Analysis (EDA)** (Verified)
- [x] **Phase 4: Interactive Visualizations & Charting Engine** (Verified)
- [x] **Phase 5: Natural Language Querying (NLQ) & Analytical Engine** (Verified)
- [x] **Phase 6: Statistical Analysis & Trend Forecasting** (Verified)
- [x] **Phase 7: Reports, Exports & Workspace Polish** (Verified)
- [x] **Phase 8: End-to-End Verification, Performance Optimization & Final Delivery** (Verified)
- [x] **Phase 9: Final Acceptance and Handover** (Verified & Ready for Demonstration)

See [`PROJECT_STATUS.md`](PROJECT_STATUS.md), [`TEST_REPORT.md`](TEST_REPORT.md), and [`HANDOFF.md`](HANDOFF.md) for detailed verification logs.

---

## 12. License

This project is licensed under the MIT License — see the LICENSE file for details.
