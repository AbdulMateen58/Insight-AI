# InsightAI — Phase-by-Phase Quality Checklist

This document enforces strict entry and exit criteria for each phase. No phase may be marked complete without all criteria checked and signed off.

---

## Phase 0: Project Blueprint & Engineering Rules
- [x] Workspace inspected; confirm clean workspace or preserve existing files.
- [x] Local toolchains verified (Python 3.13+, Node 24+, Git 2.52+).
- [x] Git repository initialized (`git init`).
- [x] Comprehensive `.gitignore` created to prevent secret leakage, dependency tracking, cache inclusion, and dataset commits.
- [x] Safe `.env.example` created with template variables and zero real credentials.
- [x] Product Requirements Document created (`docs/PROJECT_REQUIREMENTS.md`).
- [x] System Architecture & Data Pipeline created (`docs/ARCHITECTURE.md`).
- [x] Master Implementation Plan created (`docs/IMPLEMENTATION_PLAN.md`).
- [x] Measurable Acceptance Criteria created (`docs/ACCEPTANCE_CRITERIA.md`).
- [x] Design System & UI Specification created (`docs/DESIGN_SYSTEM.md`).
- [x] Progress Log created (`docs/PROGRESS_LOG.md`).
- [x] Project Status report created (`PROJECT_STATUS.md`).
- [x] Master Task Tracker created with allowed statuses (`TASK_TRACKER.md`).
- [x] Test Report baseline created (`TEST_REPORT.md`).
- [x] Developer Handoff guide created (`HANDOFF.md`).
- [x] Changelog initialized (`CHANGELOG.md`).
- [x] Internal consistency check performed across all 13 documents (no contradictions).
- [x] **Phase 0 Exit Gate Signed Off:** Planning is complete; ready for Phase 1.

---

## Phase 1: Project Scaffolding, Core Infrastructure & Health Baseline
- [x] Python virtual environment created and activated (`backend/.venv`).
- [x] Backend dependencies pinned and installed (`backend/requirements.txt`).
- [x] FastAPI app factory, CORS middleware, and logging initialized.
- [x] `GET /api/v1/health` implemented and returns HTTP 200 with diagnostics.
- [x] React + TypeScript + Vite project created in `frontend/`.
- [x] Tailwind CSS configured with custom design tokens matching `docs/DESIGN_SYSTEM.md`.
- [x] Core layout components created (`AppLayout`, `Sidebar`, `Topbar`).
- [x] Reusable UI primitives created (`Button`, `Card`, `Badge`, `StateEmpty`, `StateLoading`, `StateError`).
- [x] Axios client configured with automatic `X-Session-ID` injection and error handling.
- [x] Pytest baseline passes with 100% green status (6 of 6 tests passing).
- [x] Vitest baseline passes with 100% green status (8 of 8 tests passing).
- [x] Frontend displays live backend health status in Topbar with polling.
- [x] Frontend builds with zero TypeScript errors (`tsc -b && vite build`).
- [x] Frontend linter runs clean with zero errors (`oxlint`).
- [x] **Phase 1 Exit Gate Signed Off:** Infrastructure operational, build clean, tests green. Ready for Phase 2.

---

## Phase 2: Dataset Ingestion, Storage & Session Management
- [x] `FileService` handles multipart uploads with 50MB size limit enforcement and 0-byte check.
- [x] CSV/TSV parser handles delimiters (comma, tab, semicolon) and encodings (`utf-8`, `latin1`).
- [x] Excel parser (`openpyxl`) handles `.xlsx` and `.xls` formats, extracting all worksheet names.
- [x] Uploaded data is converted to compressed Apache Parquet under `backend/storage/sessions/{session_id}/datasets/{dataset_id}/data.parquet`.
- [x] Filenames sanitized; directory traversal attempts blocked.
- [x] `POST /api/v1/datasets/upload` implemented and tested.
- [x] `GET /api/v1/datasets` lists active session datasets with isolation.
- [x] `GET /api/v1/datasets/{id}/preview` returns paginated rows via DuckDB in < 1.5s.
- [x] `POST /api/v1/datasets/{id}/select-sheet` switches active Excel worksheets without re-upload.
- [x] `PATCH /api/v1/datasets/{id}` renames dataset display names.
- [x] `DELETE /api/v1/datasets/{id}` deletes dataset and purges Parquet/source files safely.
- [x] `FileUploadZone.tsx` supports drag-and-drop, progress indication, and client validation.
- [x] `DatasetExplorer.tsx` renders preview with type badges, pagination, column search, and delete modal.
- [x] Automated tests for ingestion, path sanitization, pagination, sheets, and isolation pass (16 Pytest + 13 Vitest).
- [x] **Phase 2 Exit Gate Signed Off:** File upload, storage, and preview fully functional. Ready for Phase 3.

---

## Phase 3: Automated Data Profiling & Exploratory Data Analysis (EDA)
- [x] `ProfilingService` computes row/column count, null counts, duplicate row count & percentage.
- [x] Numeric profiling computes mean, median, std, min, max, 25th/75th percentiles, IQR, skewness, and histogram bins.
- [x] Categorical profiling computes unique counts and top 10 values with frequencies.
- [x] `GET /api/v1/datasets/{id}/profile` endpoint responds under 2.0s for 100k rows.
- [x] `ProfilingPage.tsx` displays high-level health cards, missing value charts, and column profiles.
- [x] Automated mathematical verification tests pass against known reference datasets.
- [x] **Phase 3 Exit Gate Signed Off:** EDA profiling verified and accurate. Ready for Phase 4.

---

## Phase 4: Interactive Visualizations & Charting Engine
- [x] Plotly.js integrated with custom light theme and accessible qualitative colors.
- [x] Smart Chart Recommendation suggests 3-5 charts based on column data types and explainable rationales.
- [x] `ChartConfigurator.tsx` allows manual selection of chart type, X/Y axes, and aggregations (Sum, Avg, Count, Min, Max, Median).
- [x] Supported chart types functional: Bar, Line, Scatter, Box, Histogram, Heatmap, and Pie (readability limit <= 10 categories enforced).
- [x] Chart export utility downloads high-res PNG (2x resolution) and vector SVG.
- [x] Component and visual tests pass (30 backend Pytest, 23 frontend Vitest).
- [x] **Phase 4 Exit Gate Signed Off:** Charting engine interactive and responsive. Ready for Phase 5.

---

## Phase 5: Natural Language Querying (NLQ) & Analytical Engine
- [x] `AIProvider` interface supports OpenAI, Claude, Ollama, and deterministic `MockProvider`.
- [x] `PromptBuilder` sends only schema and statistics; zero raw user data rows sent to LLMs.
- [x] SQL validation sandbox permits only read-only `SELECT` statements; blocks destructive SQL.
- [x] DuckDB executes query against Parquet virtual view in sub-second time.
- [x] `POST /api/v1/datasets/{id}/query` returns tabular data, narrative explanation, and recommended chart.
- [x] `NLQueryPage.tsx` provides query input, suggested pills, result table, and SQL audit view.
- [x] Automated security and query execution tests pass (12 backend + 5 frontend tests).
- [x] **Phase 5 Exit Gate Signed Off:** NLQ verified with privacy guard and offline fallback.

---

## Phase 6: Statistical Analysis & Trend Forecasting
- [x] Pearson and Spearman correlation matrices computed in `AnalysisService` with p-values and zero-variance guardrails.
- [x] Grouped comparisons compute Student's t-test ($k=2$) and One-Way ANOVA ($k \ge 3$) with explicit assumptions.
- [x] OLS trend detection calculates slope, intercept, $R^2$, direction, and rolling moving averages.
- [x] Time-series forecasting generates projections with 80% and 95% confidence intervals and out-of-time holdout backtesting (MAE, RMSE, MAPE).
- [x] `AnalysisPage.tsx` renders interactive 4-tab workspace (Correlation, Group Summaries, Trends, Forecasting).
- [x] Automated mathematical tests pass (11 Pytest backend tests + 7 Vitest frontend tests).
- [x] **Phase 6 Exit Gate Signed Off:** Statistical and forecasting models verified with zero data leakage.

---

## Phase 7: Reports, Exports & Workspace Polish
- [x] Export dataset to cleaned CSV with RFC 4180 standard and column filtering / row limits.
- [x] Multi-sheet styled Excel export (.xlsx) via openpyxl with KPI audit sheet, freeze panes, and auto-adjusted column widths.
- [x] Generate executive summary report in print-ready PDF via ReportLab with two-pass dynamic "Page X of Y" canvas, schema profiles, quality warnings, and methodological assumptions/limitations.
- [x] Generic tabular export endpoint (/exports/table) for arbitrary query/analysis tables.
- [x] `ReportsPage.tsx` provides comprehensive configuration, live metadata preview, and download feedback.
- [x] Direct export actions integrated into DatasetExplorer and AnalysisPage tables.
- [x] Chart export supported for high-res PNG and vector SVG across visualizations.
- [x] Automated export tests pass (11 Pytest backend tests + 8 Vitest frontend tests; total 70 backend / 45 frontend).
- [x] **Phase 7 Exit Gate Signed Off:** Polish and report generation complete.

---

## Phase 8: End-to-End Verification, Performance Optimization & Final Delivery
- [x] Full backend Pytest suite passes: 71/71 tests green including comprehensive 10-step E2E lifecycle test.
- [x] Full frontend Vitest suite passes: 47/47 tests green including complete user journey integration test.
- [x] End-to-end integration verified: upload, inspect, profile, chart, ask NLQ questions, advanced analysis, exports, deletion, and session boundary isolation.
- [x] Security and reliability audit confirms zero hardcoded credentials, safe path handling, and error leak prevention.
- [x] Accessibility audit meets WCAG 2.1 AA with global focus-visible styling, visible focus rings, and screen-reader semantics.
- [x] Responsive layout verified across desktop, tablet, and mobile breakpoints with collapsible sidebar.
- [x] Production build passes cleanly (`tsc -b && vite build` in 1.99s); linter (`oxlint`) passes with 0 warnings.
- [x] `TEST_REPORT.md`, `PROJECT_STATUS.md`, `CHANGELOG.md`, and `HANDOFF.md` finalized.
- [x] **Phase 8 Exit Gate Signed Off:** InsightAI fully verified and production-ready.

---

## Phase 9: Final Acceptance and Handover
- [x] Independent QA audit executed across all 38 measurable acceptance criteria in `docs/ACCEPTANCE_CRITERIA.md` (38/38 PASS).
- [x] Complete automated test suites executed: 71 backend Pytest tests pass, 47 frontend Vitest tests pass (118/118 total, 100% pass rate).
- [x] Frontend production build verified (`tsc -b && vite build`) with zero TypeScript errors.
- [x] Frontend linting verified (`oxlint`) with 0 errors and 0 warnings across 52 files.
- [x] Application startup tested live on Windows: FastAPI backend on port 8000, Vite frontend on port 5173.
- [x] Live end-to-end verification executed against active server: dataset upload, listing, preview, profiling, chart generation, NLQ query, correlation, group summary (ANOVA), trends (OLS), forecasting, exports (CSV, Excel, PDF), and deletion revocation.
- [x] Security audit completed: zero hardcoded credentials, zero committed `.env` files, safe path traversal prevention (`is_relative_to`), session sandboxing, and non-leaking error responses.
- [x] UI review completed: desktop, tablet, and mobile breakpoints verified; empty states and loading feedback inspected; outdated "Planned" placeholders updated to "Operational".
- [x] Project documentation updated: `README.md` comprehensively revised with setup, startup, AI configuration, troubleshooting, and known limitations.
- [x] Project control documents synchronized: `PROJECT_STATUS.md`, `TASK_TRACKER.md`, `PHASE_CHECKLIST.md`, `TEST_REPORT.md`, and `CHANGELOG.md`.
- [x] **Phase 9 Exit Gate Signed Off:** InsightAI accepted and verified as READY FOR DEMONSTRATION.

---

## Phase A: Codebase Audit and Enhancement Planning
- [x] Complete codebase audit executed without breaking or deleting working functionality.
- [x] Feature matrix created comparing existing implementations against requested enhancement capabilities.
- [x] Architecture design specifications created:
  - `docs/AUTO_DASHBOARD_PLAN.md`
  - `docs/DATA_CLEANING_POLICY.md`
  - `docs/CHARTBOARD_DESIGN.md`
  - `docs/DASHBOARD_INTERACTIONS.md`
  - `docs/DASHBOARD_URLS.md`
  - `docs/ENHANCEMENT_ACCEPTANCE_CRITERIA.md`
- [x] Task tracking updated with granular tasks TSK-ENH-B01 through TSK-ENH-H04.
- [x] **Phase A Exit Gate Signed Off:** Audit and architectural planning complete; ready for implementation.

---

## Phase B: Safe Automatic Data Cleaning
- [x] Data-quality assessment evaluates missing/blank values, duplicates, whitespace, casing, text numbers, date parsing, constant columns, and outliers.
- [x] Documented 0–100 quality score formula with breakdown transparently surfaced to the user.
- [x] Safe non-destructive storage architecture: raw `data.parquet` immutable (verified bitwise by SHA256); clean results persisted to `data_cleaned.parquet`.
- [x] Full audit trail persisted to `cleaning_history.json` with step details, affected row counts, and cell counts.
- [x] Instant toggle between `raw` and `cleaned` versions and revert endpoint restoring original state.
- [x] Interactive Data Quality Review UI built into `DatasetExplorer.tsx` with score badge, issue cards, policy options, before/after metrics, and audit drawer.
- [x] Unified consistency: active version governs DuckDB reads across preview, profiling, visualizations, analysis, NLQ, and exports.
- [x] Automated test suites verified: 76 backend Pytest tests and 48 frontend Vitest tests pass (124/124 total, 100% pass rate).
- [x] Production build passes cleanly (`tsc -b && vite build`) and linter (`oxlint`) passes with 0 warnings.
- [x] **Phase B Exit Gate Signed Off:** Safe automatic data cleaning implemented and verified; ready for Phase C.

---

## Phase C: Automatic Dashboard Generation
- [x] Grounded KPI selection heuristic identifies valid numeric metrics, aggregations, and period-over-period comparison deltas.
- [x] Smart chart selection heuristic generates complementary visualizations (time-series, category breakdown, donut shares, histograms) based on dataset profile.
- [x] Dashboard configuration persistence (`DashboardConfig`) stored in `storage/sessions/{session_id}/dashboards/{id}/dashboard.json`.
- [x] Responsive 12-column grid layout rendering KPI cards and visualization cards with customizable row layouts.
- [x] Single-query DuckDB batch execution (`/dashboards/{id}/render-data`) eliminates N+1 query storms.
- [x] Full test coverage: 5 backend tests in `test_dashboards.py` + 4 frontend tests in `DashboardPage.test.tsx`.
- [x] **Phase C Exit Gate Signed Off:** Automatic dashboard generator complete and verified.

---

## Phase D: Interactive Dashboard, Chartboard & 3D Charts
- [x] Coordinated cross-filtering: clicking any bar, pie slice, or scatter point in `PlotlyChart.tsx` applies category filter across all cards.
- [x] Single calculation model: client invokes `POST /dashboards/{id}/render-data` where DuckDB applies atomic parameterized `WHERE` clause across all KPIs and charts.
- [x] Dynamic filter bar discovers candidate date ranges, categorical dimensions ($k \le 50$), and numeric bounds with active removable chips and "Reset All Filters".
- [x] Graceful empty filter state displays clean recovery card when filters match 0 rows without application crashes.
- [x] Chartboard natural-language side drawer parses editing instructions, performs semantic type/column validation, and suggests alternatives when invalid.
- [x] Direct GUI controls for chart type, axes, aggregation, sort order, and title customization.
- [x] Undo stack snapshots configurations to `history.json` and supports rolling back edits via `POST /dashboards/{id}/undo`.
- [x] Optional meaningful 3D scatter plots (`scatter3d`) supported with 3 continuous numeric axes, full orbital rotation, and accessible 2D toggle button.
- [x] Strict session isolation: users cannot access, filter, or edit dashboards across session boundaries.
- [x] Automated test suites verified: 87 backend Pytest tests and 51 frontend Vitest tests pass (138/138 total, 100% pass rate).
- [x] Production build passes cleanly (`tsc -b && vite build`) and linter (`oxlint`) passes with 0 warnings.
- [x] **Phase D Exit Gate Signed Off:** Interactive cross-filtering, Chartboard editor, and 3D charts fully implemented and verified; ready for Phase G.

---

## Phase E: Dashboard URLs, UI Polish, and End-to-End Acceptance
- [x] Clean semantic URLs: `/dashboards/:id` and collision-free alphanumeric title slugs (e.g. `/dashboards/sales-performance`, `/dashboards/sales-performance-2`).
- [x] Direct URL access & reload: loading dashboard by slug or ID restores exact saved configuration.
- [x] Renaming persistence: renaming a dashboard updates displayed title and re-computes clean URL slug consistently.
- [x] Non-existent or deleted route handling: clean Not Found card with return actions.
- [x] Safe URL filter serialization & hydration: active cross-filters serialize to query parameters and hydrate on mount with strict candidate whitelist validation.
- [x] Zero sensitive data in URLs: no database paths, raw records, or session tokens exposed.
- [x] Explicit access control & session sandboxing: users cannot access other sessions' dashboards via ID or slug.
- [x] Opt-in public sharing (`POST /dashboards/{id}/share`): generates 32-character cryptographic token granting read-only presentation access (`/d/shared/:token`).
- [x] Immediate public share revocation (`DELETE /dashboards/{id}/share`): subsequent access to shared URL returns 404.
- [x] Standalone unbranded public view (`SharedDashboardPage.tsx`): supports interactive cross-filtering with strict read-only boundaries (editing, raw downloads, mutations forbidden).
- [x] Design polish: restrained palette, consistent typography, responsive grid, loading skeletons, and accessible keyboard focus states.
- [x] Complete 14-step user journey verified end-to-end with multiple dirty datasets in `test_phase_e_e2e_workflow.py`.
- [x] Full automated test suite passing: 92 backend Pytest tests + 54 frontend Vitest tests = 146/146 tests passing (100% pass rate).
- [x] Production build passes cleanly (`tsc -b && vite build`) and linter (`oxlint`) passes with 0 errors and 0 warnings.
- [x] **Phase E Exit Gate Signed Off:** InsightAI Enhancement fully verified and accepted as READY FOR DEMONSTRATION.
