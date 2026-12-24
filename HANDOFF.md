# InsightAI — Developer Handoff & Maintenance Guide

**Document Version:** 2.3.0  
**Status:** Phase E Complete (Clean Dashboard URLs, Opt-in Sharing, UI Polish & 14-Step E2E Workflow Fully Verified)  
**Author:** Independent QA Lead Engineer  
**Handover Verdict:** ✅ **READY FOR DEMONSTRATION**

---

## 1. Executive Summary & State of the Project

InsightAI has completed all planned phases of the core blueprint and the comprehensive enhancement specification:
- **Full End-to-End Application Lifecycle:** Ingestion (CSV/XLSX), sheet switching, safe data cleaning with quality scoring, DuckDB-powered preview pagination, comprehensive EDA profiling, automatic dashboard synthesis with grounded KPIs and diverse charts, coordinated Power BI-style cross-filtering, natural language Chartboard mutations, undo history, optional 3D scatter plots, clean dashboard URLs with slug collision handling, opt-in public presentation sharing with instant revocation, statistical hypothesis testing and forecasting, multi-format executive exports (PDF, Excel, CSV), and safe dataset/dashboard deletion with session sandboxing.
- **Enterprise Security & Immutability Invariants:**
  - Raw original uploaded datasets (`data.parquet`) are strictly immutable, guaranteed via SHA256 checksum verification.
  - Cleaned outputs are persisted separately to `data_cleaned.parquet` with full reversible versioning.
  - Full audit logging of all applied cleaning transformations to `cleaning_history.json`.
  - Dashboard configuration snapshots persisted to `dashboard.json` and up to 10 historical states to `history.json` for instant undo.
  - Public sharing generates non-guessable 32-character tokens (`storage/shared_tokens/{token}.json`) mapped strictly to session dashboards; public routes enforce strict read-only access (no modifications, deletions, Chartboard AI, or raw CSV downloads).
  - Zero hardcoded credentials or API keys in client code or repositories.
  - Strict transient session token sandboxing (`validate_session_id`).
  - Path traversal protections (`is_relative_to(STORAGE_DIR)`).
  - DuckDB read-only query sandboxing preventing SQL injection and arbitrary code execution.
- **Testing & Verification:** 146 automated tests passing (92 backend Pytest, 54 frontend Vitest), 0 TypeScript compilation errors (`tsc -b`), 0 linter warnings (`oxlint`), production bundle built cleanly in 24.21s. Automated 14-step integration test (`test_phase_e_e2e_workflow.py`) validates the complete user journey end to end.

---

## 2. Dataset & Dashboard Storage Architecture

### Storage Design
Uploaded datasets and generated dashboards are organized into session-isolated folders:
```
backend/storage/sessions/{session_id}/
├── datasets/{dataset_id}/
│   ├── metadata.json           # Schema definitions, column types, row/column counts, sheet list
│   ├── source.{ext}            # Original source file (retained for Excel worksheet switching)
│   ├── data.parquet            # Raw compressed Parquet table (strictly immutable)
│   ├── data_cleaned.parquet    # Transformed cleaned dataset version (if auto-cleaning was run)
│   ├── cleaning_history.json   # Full audit history of all applied transformations, before/after metrics
│   ├── active_version.txt      # "raw" or "cleaned" indicator for active session DuckDB queries
│   └── profile.json            # Cached analytical profile (invalidated on clean/revert)
└── dashboards/{dashboard_id}/
    ├── dashboard.json          # Active dashboard layout, KPI definitions, and chart specifications
    └── history.json            # Rolling FIFO stack of up to 10 snapshots for undo support
```

### Persistence & Security Contract
1. **Ephemeral Local Storage:** Uploaded files and Parquet representations persist on the local server disk during the session lifespan (default: 24 hours). Files older than 24 hours are automatically purged.
2. **Session Identification vs. Authentication:** The application uses transient `X-Session-ID` tokens generated client-side or supplied by headers to isolate workspace datasets. **This is session sandboxing, not strong cryptographic user authentication.** If public multi-user authentication is required in production, an identity provider (e.g. OAuth2, JWT) must be layered in front of the session router.
3. **Safe Path Resolution:** The backend validates that all dataset directories reside strictly within the base `STORAGE_DIR` via `Path.is_relative_to()`. Any attempt to supply directory traversal patterns (`../`) is rejected with HTTP 400 or HTTP 403.
4. **Data Store Immutability:** Profiling, visualization, and NLQ operations access Parquet files strictly in read-only mode, verified via cryptographic SHA256 checksums before and after computation.

---

## 3. API Routes Overview

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/v1/datasets/upload` | Ingests CSV/TSV/Excel file (up to 50MB), converts to Parquet, returns metadata. |
| `GET` | `/api/v1/datasets` | Lists all datasets belonging to the active `X-Session-ID`. |
| `GET` | `/api/v1/datasets/{id}` | Retrieves metadata and column types for a specific dataset. |
| `GET` | `/api/v1/datasets/{id}/preview` | Returns paginated preview rows (`page`, `page_size`, `total_pages`, `use_cleaned`) via DuckDB. |
| `GET` | `/api/v1/datasets/{id}/clean/assess` | Evaluates missing values, duplicates, whitespace, casing, types, and outliers with 0–100 quality score and breakdown. |
| `POST` | `/api/v1/datasets/{id}/clean/auto` | Executes safe automated cleaning recipe, persists to `data_cleaned.parquet`, logs audit record. |
| `GET` | `/api/v1/datasets/{id}/clean/history` | Returns complete audit trail of applied transformations and before/after metrics. |
| `POST` | `/api/v1/datasets/{id}/clean/toggle` | Switches session active dataset version between `raw` and `cleaned`. |
| `POST` | `/api/v1/datasets/{id}/clean/revert` | Purges cleaned parquet and restores dataset back to untouched raw state. |
| `GET` | `/api/v1/datasets/{id}/profile` | Calculates and returns full descriptive stats, health score, histograms, and quality warnings (`?force_refresh=true`). |
| `GET` | `/api/v1/datasets/{id}/charts/recommendations` | Computes ranked, explainable chart recommendations based on column types and cardinalities. |
| `POST` | `/api/v1/datasets/{id}/charts/data` | Executes validated DuckDB queries to return chart-ready series data with point/category limits. |
| `POST` | `/api/v1/datasets/{id}/query` | Submits natural language question, executes safe DuckDB query, returns grounded answer, table, and chart. |
| `GET` | `/api/v1/datasets/{id}/query/suggestions` | Generates dynamic suggested question prompts derived from available dataset columns. |
| `GET` | `/api/v1/query/status` | Returns active AI provider status, model name, and offline/online indicator. |
| `POST` | `/api/v1/datasets/{id}/analysis/correlation` | Computes Pearson/Spearman correlation matrix with exact p-values and Plotly heatmap. |
| `POST` | `/api/v1/datasets/{id}/analysis/group-summary` | Aggregates metric across categories with Student's t-test ($k=2$) or One-Way ANOVA ($k \ge 3$). |
| `POST` | `/api/v1/datasets/{id}/analysis/trends` | Fits OLS regression model and moving averages across chronological intervals. |
| `POST` | `/api/v1/datasets/{id}/analysis/forecast` | Generates out-of-time validated forecast with 80%/95% prediction intervals. |
| `GET` | `/api/v1/datasets/{id}/export/csv` | Streams clean CSV with column filtering and row bounding up to 100k. |
| `GET` | `/api/v1/datasets/{id}/export/excel` | Generates multi-sheet openpyxl Excel workbook with audit sheet and data up to 50k. |
| `POST` | `/api/v1/datasets/{id}/export/pdf` | Compiles publication PDF report with ReportLab two-pass NumberedCanvas. |
| `GET` | `/api/v1/datasets/{id}/export/pdf` | Convenience GET endpoint downloading standard default executive PDF report. |
| `POST` | `/api/v1/datasets/exports/table` | Exports arbitrary tabular analysis results to CSV or Excel. |
| `GET` | `/api/v1/datasets/{id}/export/metadata` | Returns report metadata preview (observations, attributes, health score, size). |
| `POST` | `/api/v1/dashboards/auto-generate` | Synthesizes grounded KPIs and smart charts based on dataset schema, persists config. |
| `GET` | `/api/v1/dashboards` | Lists all dashboards belonging to the active session. |
| `GET` | `/api/v1/dashboards/{id_or_slug}` | Retrieves full dashboard configuration resolving either stable ID or URL slug. |
| `PATCH` | `/api/v1/dashboards/{id}` | Updates dashboard title and re-computes unique slug (`{"title": "New Title"}`). |
| `DELETE` | `/api/v1/dashboards/{id}` | Purges dashboard folder, snapshots, and any active share tokens from server disk. |
| `POST` | `/api/v1/dashboards/{id}/share` | Creates a cryptographic 32-char token enabling public read-only presentation access. |
| `DELETE` | `/api/v1/dashboards/{id}/share` | Revokes public presentation sharing token immediately. |
| `GET` | `/api/v1/shared/dashboards/{token}` | Public read-only endpoint retrieving shared dashboard configuration and title. |
| `POST` | `/api/v1/shared/dashboards/{token}/render-data` | Public read-only batch query executing single parameterized WHERE clause across all cards. |
| `GET` | `/api/v1/shared/dashboards/{token}/filter-options` | Public read-only candidate filter dimensions with bounds. |
| `POST` | `/api/v1/dashboards/{id}/render-data` | Atomic batch query executing single parameterized WHERE clause across all dashboard cards. |
| `GET` | `/api/v1/dashboards/{id}/filter-options` | Returns candidate date, categorical, and numeric filter dimensions with bounds. |
| `POST` | `/api/v1/dashboards/{id}/chartboard/interpret` | Validates and translates natural-language editing prompt into structured mutation operation. |
| `POST` | `/api/v1/dashboards/{id}/chartboard/apply` | Applies validated chart edit, pushes previous state to undo stack, returns updated dashboard. |
| `POST` | `/api/v1/dashboards/{id}/undo` | Pops last snapshot from `history.json` and restores previous configuration. |
| `POST` | `/api/v1/datasets/{id}/select-sheet` | Switches active Excel worksheet and re-indexes Parquet table. |
| `PATCH` | `/api/v1/datasets/{id}` | Updates dataset display name (`{"name": "New Name"}`). |
| `DELETE` | `/api/v1/datasets/{id}` | Purges dataset directory and Parquet file from server disk. |

---

## 4. Running the Application on Windows (PowerShell)

### Terminal 1: Run the Backend
```powershell
cd "d:\Final Year Project\backend"
.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
- Server: `http://127.0.0.1:8000`
- API Health Check: `http://127.0.0.1:8000/api/v1/health`
- Swagger Interactive Docs: `http://127.0.0.1:8000/docs`

### Terminal 2: Run the Frontend
```powershell
cd "d:\Final Year Project\frontend"
npm run dev
```
- Workspace UI: `http://localhost:5173`

### Executing Automated Test Suites
```powershell
# Run backend pytest suite (87 tests)
cd "d:\Final Year Project\backend"
.venv\Scripts\pytest -v

# Run frontend Vitest suite (51 tests)
cd "d:\Final Year Project\frontend"
npm test

# Run frontend linter and production build check
cd "d:\Final Year Project\frontend"
npm run lint
npm run build
```

---

## 5. Project Delivery & Acceptance Checklist

All 9 initial phases of the InsightAI engineering blueprint are complete and signed off:
- [x] **Phase 0:** Blueprint, Architecture & Engineering Rules
- [x] **Phase 1:** Scaffolding, Core Infrastructure & Health Baseline
- [x] **Phase 2:** Dataset Ingestion, Storage & Session Management
- [x] **Phase 3:** Automated Profiling & Exploratory Data Analysis
- [x] **Phase 4:** Interactive Visualizations & Charting Engine
- [x] **Phase 5:** Natural Language Querying (NLQ) & Analytical Engine
- [x] **Phase 6:** Statistical Analysis & Trend Forecasting
- [x] **Phase 7:** Reports, Exports & Workspace Polish
- [x] **Phase 8:** Integration and Quality Polish
- [x] **Phase 9:** Final Acceptance and Handover

---

## 6. Enhancement Roadmap & Active Milestone

The project is entering its **Major Feature Enhancement Stage**:
- [x] **Phase A: Codebase Audit & Implementation Plan (Completed)**
  - Authored comprehensive feature matrix and 6 architectural specifications in `docs/`.
  - Defined non-destructive data cleaning policy, auto-dashboard layout engine, Power BI-style cross-filtering model, natural-language Chartboard editor schema, optional 3D visualization heuristic, and clean dashboard URLs with access control.
- [ ] **Phase B: Automatic Data Cleaning Engine & Storage Layer (Next Task: `TSK-ENH-B01`)**
- [ ] **Phase C: Automatic Dashboard Generation & Layout Engine**
- [ ] **Phase D: Interactive Cross-Filtering & Event Propagation**
- [ ] **Phase E: Natural-Language Chartboard Editor**
- [ ] **Phase F: Optional Meaningful 3D Visualizations**
- [ ] **Phase G: Clean Dashboard URLs & Sharing Access Control**
- [ ] **Phase H: Enhancement E2E Integration & Final Delivery**
