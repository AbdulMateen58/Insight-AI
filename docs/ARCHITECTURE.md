# InsightAI — System Architecture & Engineering Blueprint

**Document Version:** 1.0.0  
**Status:** Approved Blueprint  
**Architecture Lead:** Lead Software Architect  

---

## 1. System Overview

InsightAI is an autonomous analytics web application engineered around a decoupled client-server architecture:
- **Frontend Presentation Layer:** Built with React 18/19, TypeScript, Vite, and Tailwind CSS. Provides a polished, accessible analytics workspace with Plotly.js visualizations.
- **Backend Analytics Engine:** Built with Python 3.13+, FastAPI, Pydantic v2, Pandas, NumPy, and DuckDB. Executes high-performance analytical processing, statistical algorithms, and natural language query translation.
- **Pluggable AI Adapter Layer:** A safe, modular provider interface that interfaces with LLMs (OpenAI, Anthropic, Ollama) or falls back to a deterministic rule-based engine when API keys are absent. Only schema and metadata are transmitted to external APIs—never row-level user data.

```mermaid
flowchart TD
    subgraph Client["Frontend Client (React + TypeScript + Vite)"]
        UI[Workspace UI & Pages]
        State[Dataset & Session Context]
        Plotly[Plotly.js Visualizations]
        ApiClient[Axios API Client]
        UI --> State
        State --> Plotly
        State --> ApiClient
    end

    subgraph Gateway["HTTP & API Gateway"]
        CORS[CORS & Session Middleware]
        RateLimit[Upload & Request Validation]
    end

    subgraph Backend["FastAPI Analytics Engine"]
        Router[API v1 Routers]
        FileSvc[File & Ingestion Service]
        ProfSvc[Profiling & EDA Service]
        DuckSvc[DuckDB Analytical Engine]
        StatsSvc[Statistical & Trend Service]
        AiAdapter[Pluggable AI Provider Layer]
        ExportSvc[Export & Report Generator]

        Router --> FileSvc
        Router --> ProfSvc
        Router --> DuckSvc
        Router --> StatsSvc
        Router --> AiAdapter
        Router --> ExportSvc
    end

    subgraph Storage["Storage & Isolation Engine"]
        SessionStore[(Transient Session Store)]
        ParquetData[(Parquet Optimized Files)]
        DuckDBFile[(In-Memory / File DuckDB)]
    end

    subgraph AIProviders["Optional External Providers"]
        OpenAI[OpenAI API]
        Anthropic[Anthropic Claude API]
        Ollama[Local Ollama Instance]
        RuleEngine[Deterministic Rule Engine (Fallback)]
    end

    ApiClient -->|HTTP/REST with X-Session-ID| Gateway
    Gateway --> Router
    FileSvc --> SessionStore
    FileSvc --> ParquetData
    DuckSvc --> DuckDBFile
    DuckSvc --> ParquetData
    AiAdapter --> OpenAI
    AiAdapter --> Anthropic
    AiAdapter --> Ollama
    AiAdapter --> RuleEngine
```

---

## 2. Directory Structure & Boundary Layout

```
d:/Final Year Project/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                 # FastAPI application factory & lifespan
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   ├── router.py           # Master v1 router aggregating all endpoints
│   │   │   └── v1/
│   │   │       ├── __init__.py
│   │   │       ├── endpoints/
│   │   │       │   ├── __init__.py
│   │   │       │   ├── health.py       # Health check & system diagnostics
│   │   │       │   ├── datasets.py     # Upload, list, preview, delete datasets
│   │   │       │   ├── profiling.py    # Summary statistics, nulls, distributions
│   │   │       │   ├── analysis.py     # Correlation, trends, forecasting
│   │   │       │   ├── query.py        # Natural language querying (NLQ)
│   │   │       │   └── exports.py      # Report & data downloads
│   │   ├── core/
│   │   │   ├── __init__.py
│   │   │   ├── config.py           # Pydantic Settings & environment variables
│   │   │   ├── logging.py          # Structured loggers
│   │   │   └── security.py         # Session isolation & filename sanitization
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── schemas.py          # Pydantic Request/Response models
│   │   │   └── domain.py           # Internal domain entities
│   │   └── services/
│   │       ├── __init__.py
│   │       ├── file_service.py     # Parsing CSV/Excel, conversion to Parquet
│   │       ├── profiling_service.py# Computing stats, histograms, duplicates
│   │       ├── query_service.py    # DuckDB SQL execution & validation
│   │       ├── analysis_service.py # Correlation matrices, OLS trends, forecasts
│   │       ├── export_service.py   # PDF, Markdown, CSV report generation
│   │       └── ai/
│   │           ├── __init__.py
│   │           ├── base.py         # Abstract AI Provider Interface
│   │           ├── prompt_builder.py # Safe prompt construction (schema only)
│   │           ├── openai_provider.py
│   │           ├── anthropic_provider.py
│   │           ├── ollama_provider.py
│   │           └── mock_provider.py # Deterministic offline fallback engine
│   ├── storage/                    # Ephemeral disk storage (excluded in .gitignore)
│   │   └── sessions/               # Per-session dataset folders
│   ├── tests/
│   │   ├── __init__.py
│   │   ├── conftest.py             # Pytest fixtures & test clients
│   │   ├── test_health.py
│   │   ├── test_datasets.py
│   │   ├── test_profiling.py
│   │   ├── test_analysis.py
│   │   └── test_query.py
│   ├── requirements.txt            # Strict dependency pinning
│   └── pyproject.toml              # Tooling configuration (pytest, ruff)
├── frontend/
│   ├── public/
│   │   └── favicon.svg
│   ├── src/
│   │   ├── assets/
│   │   ├── components/
│   │   │   ├── common/             # Reusable UI primitives
│   │   │   │   ├── Button.tsx
│   │   │   │   ├── Card.tsx
│   │   │   │   ├── Badge.tsx
│   │   │   │   ├── Modal.tsx
│   │   │   │   ├── Table.tsx
│   │   │   │   ├── StateEmpty.tsx
│   │   │   │   ├── StateLoading.tsx
│   │   │   │   └── StateError.tsx
│   │   │   ├── layout/             # Navigation & chrome
│   │   │   │   ├── AppLayout.tsx
│   │   │   │   ├── Sidebar.tsx
│   │   │   │   └── Topbar.tsx
│   │   │   ├── datasets/           # Ingestion & table preview
│   │   │   │   ├── FileUploadZone.tsx
│   │   │   │   ├── DatasetTablePreview.tsx
│   │   │   │   └── DatasetCard.tsx
│   │   │   ├── charts/             # Plotly visualizations
│   │   │   │   ├── ChartViewer.tsx
│   │   │   │   └── ChartConfigurator.tsx
│   │   │   ├── profiling/          # EDA components
│   │   │   │   ├── MetricGrid.tsx
│   │   │   │   ├── ColumnProfileCard.tsx
│   │   │   │   └── MissingValuesChart.tsx
│   │   │   └── nlq/                # Natural language querying
│   │   │       ├── QueryInput.tsx
│   │   │       ├── QueryResultCard.tsx
│   │   │       └── SqlViewerModal.tsx
│   │   ├── context/
│   │   │   └── DatasetContext.tsx  # Active dataset & session state
│   │   ├── hooks/
│   │   │   ├── useDatasets.ts
│   │   │   ├── useProfiling.ts
│   │   │   └── useQueryAnalysis.ts
│   │   ├── pages/
│   │   │   ├── DatasetsPage.tsx
│   │   │   ├── ProfilingPage.tsx
│   │   │   ├── VisualizationPage.tsx
│   │   │   ├── NLQueryPage.tsx
│   │   │   ├── AnalysisPage.tsx
│   │   │   └── ReportsPage.tsx
│   │   ├── services/
│   │   │   └── api.ts              # Axios typed client
│   │   ├── types/
│   │   │   └── api.ts              # TypeScript interfaces mirroring Pydantic schemas
│   │   ├── App.tsx
│   │   ├── main.tsx
│   │   └── index.css               # Tailwind & base styling
│   ├── package.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   ├── tailwind.config.js
│   └── postcss.config.js
├── docs/                           # Architectural blueprints & specifications
├── README.md
├── PROJECT_STATUS.md
├── TASK_TRACKER.md
├── PHASE_CHECKLIST.md
├── TEST_REPORT.md
├── HANDOFF.md
├── CHANGELOG.md
├── .gitignore
└── .env.example
```

---

## 3. Data Pipeline & Storage Lifecycle

### Ingestion Flow
1. **Upload Request:** User submits a file through `FileUploadZone.tsx` via multipart POST `/api/v1/datasets/upload` with header `X-Session-ID`.
2. **Sanitization:** Backend validates file extension (`.csv`, `.tsv`, `.xlsx`, `.xls`) and checks size <= `MAX_UPLOAD_SIZE_MB` (50MB). Sanitizes file name to prevent path traversal using UUID-based storage tokens.
3. **Parsing & Normalization:**
   - CSV/TSV: parsed with Pandas with automatic delimiter detection and encoding fallbacks (`utf-8`, `latin1`).
   - Excel: parsed using `openpyxl`.
4. **Storage:** In-memory DataFrame is immediately persisted as a compressed Apache Parquet file under `backend/storage/sessions/{session_id}/datasets/{dataset_id}.parquet`.
5. **Metadata Index:** A session metadata record (in JSON/DuckDB) tracks dataset name, original filename, row count, column count, schema, and creation timestamp.
6. **Persistence Contract:** Datasets are retained on server disk for 24 hours. A background cleanup task removes orphaned session directories older than 24 hours. No data is falsely claimed to be permanent cloud storage.

---

## 4. Query Execution & Natural Language Engine

### Privacy & Prompt Construction
Under no circumstances are raw user data rows transmitted to external LLM APIs.
The prompt contains exclusively:
- Column names and data types (e.g., `revenue: float`, `region: string`).
- Summary distributions (e.g., distinct count, min/max).
- Target user query (e.g., "Find the top 5 regions by total revenue in 2023").

### Execution Sandbox
1. LLM or Rule Engine outputs a parameterized DuckDB-compatible SQL query.
2. Query validator confirms:
   - Must be a `SELECT` statement.
   - Forbids destructive keywords (`DROP`, `DELETE`, `INSERT`, `UPDATE`, `ALTER`, `ATTACH`, `COPY`, `INSTALL`, `LOAD`).
   - Table references are restricted strictly to the user's active session Parquet file: `read_parquet('path/to/dataset.parquet')` registered as a virtual view `df`.
3. DuckDB executes the query in sub-second time.
4. Output is serialized into JSON: tabular rows, column metadata, and recommended chart specifications.

---

## 5. Security & Reliability Architecture

- **Session Isolation:** All operations require a valid `X-Session-ID` header. The backend strictly prevents any cross-session file or data access.
- **Path Sanitization:** File operations use `pathlib.Path` with explicit boundary validation (`resolved_path.is_relative_to(session_dir)`).
- **Graceful Error Handling:**
  - Standardized JSON error response format:
    ```json
    {
      "success": false,
      "error": {
        "code": "INVALID_FILE_FORMAT",
        "message": "Only CSV, TSV, and Excel files (.xlsx, .xls) are supported.",
        "details": null
      }
    }
    ```
  - Unhandled exceptions are logged with full stack traces on the server while returning a clean HTTP 500 error message with a correlation ID to the client.

---

## 6. Testing Strategy

1. **Backend Tests (Pytest + HTTPX):**
   - Unit tests: Data parsing, summary statistics calculations, correlation algorithms, SQL query validator.
   - Integration tests: End-to-end endpoint tests for dataset upload, profiling retrieval, query execution, and report downloads.
2. **Frontend Tests (Vitest + React Testing Library):**
   - Unit tests: Formatting helpers, type guards, query parsers.
   - Component tests: FileUploadZone drag-and-drop behavior, Table rendering, Modal controls, and State views (Empty, Loading, Error).
3. **Acceptance Verification:**
   - Every phase defines strict automated and manual test scenarios in `docs/ACCEPTANCE_CRITERIA.md`.
