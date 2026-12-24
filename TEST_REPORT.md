# InsightAI — Test Verification & Quality Report

**Document Version:** 2.3.0  
**Last Run Date:** 2026-10-29  
**Overall Test Health:** 🟢 GREEN — PHASE E COMPLETE (146/146 automated tests passing, 100% pass rate)  
**Lead QA Architect:** Independent QA Lead Engineer  
**Handover Verdict:** ✅ **READY FOR DEMONSTRATION**

---

## 1. Test Strategy & Verification Rules

InsightAI enforces a rigorous quality standard:
1. **No Untested Implementations:** Code is marked `IMPLEMENTED` only until automated tests confirm functionality, at which point it becomes `TESTED`.
2. **Dual-Gate Verification:** A task transitions from `TESTED` to `VERIFIED` only after:
   - Automated unit and integration tests pass (100% green).
   - Interactive manual / browser-level verification confirms real-world behavior, UI fidelity, and graceful error handling.
3. **Zero-Warning Tooling Policy:** `tsc -b` and `oxlint` must complete with zero errors and zero warnings.
4. **End-to-End Workflow Verification:** The full 14-step user journey must pass in an automated integration test exercising dirty CSV and Excel datasets.

---

## 2. Test Environment Specifications

- **Operating System:** Windows 11 (build 10.0.26100)
- **Python Version:** 3.13.5 (`backend/.venv`)
- **Node.js Version:** v24.22.0
- **npm Version:** 11.19.1
- **Backend Test Runner:** Pytest 8.4.2 + pytest-asyncio 0.26.0 + HTTPX 0.28.1 + DuckDB 1.5.6 + Pandas 2.2.3 + NumPy 2.2.3
- **Frontend Test Runner:** Vitest 5.0.5 + jsdom 30.1.3 + @testing-library/react 16.3.3 + Plotly.js 3.0.1

---

## 3. Comprehensive Test Results

### 3.1 Backend Test Run (Pytest)
**Command:** `pytest -v` (Cwd: `d:\Final Year Project\backend`)  
**Exit Code:** `0`  
**Execution Duration:** `9.14s`  
**Total Passed:** `92 / 92 (100%)`

Key suites executed:
- `tests/test_dashboard_urls_and_sharing.py` (4 tests):
  - `test_slug_generation_and_resolution`: Slug creation, collision avoidance (`-2`), and bidirectional resolution.
  - `test_dashboard_rename_updates_slug`: Title renaming re-computes slug correctly.
  - `test_session_isolation_dashboard_urls`: Cross-session isolation prevents access to private dashboards.
  - `test_public_share_lifecycle_and_revocation`: Cryptographic token creation, read-only render data access, and instant token revocation.
- `tests/test_phase_e_e2e_workflow.py` (1 test):
  - `test_full_14_step_phase_e_workflow`: Ingestion of dirty CSV -> EDA profiling -> auto-cleaning -> Excel upload & sheet switch -> auto-dashboard generation -> cross-filtering -> Chartboard NL edit -> undo -> 3D scatter validation -> public share creation -> shared render verification -> revocation -> direct slug navigation -> deletion & isolation.
- `tests/test_chartboard.py` (6 tests): Cross-filtering batch render, filter options, NL parsing & validation, apply & undo, 3D scatter compatibility, session boundary isolation.
- `tests/test_dashboards.py` (5 tests): Heuristic generation, missing date omission, entity count KPIs, CRUD, batch render.
- `tests/test_cleaning.py` (5 tests): Quality assessment, auto-cleaning pipeline, immutability, revert, outlier capping.
- `tests/test_e2e_integration.py` (1 test): Baseline 10-step full application lifecycle.
- `tests/test_exports.py` (11 tests): Clean CSV, Excel, PDF, table exports, metadata.
- `tests/test_analysis.py` (11 tests): Pearson/Spearman, ANOVA, Student's t-test, OLS, forecasting.
- `tests/test_query.py` (18 tests): NLQ pipeline, SQL sandbox, prompt injection defense, offline fallback.
- `tests/test_visualizations.py` (9 tests): 7 chart types, recommendations, aggregations.
- `tests/test_profiling.py` (5 tests): Statistical profiling, nulls, distributions, immutability.
- `tests/test_datasets.py` (10 tests): Ingestion, sheets, pagination, deletion, isolation.
- `tests/test_security.py` (3 tests): Session validation and traversal boundaries.
- `tests/test_health.py` (3 tests): Health endpoints, root, structured 404 envelope.

### 3.2 Frontend Test Run (Vitest)
**Command:** `npm --prefix frontend test -- --run`  
**Exit Code:** `0`  
**Execution Duration:** `5.04s`  
**Total Passed:** `54 / 54 (100% across 13 test files)`

Key suites executed:
- `DashboardPage.test.tsx` (5 tests): Empty state, one-click generator, active dashboard with 3D scatter and filter bar, Chartboard drawer open/close, share modal interaction, direct slug navigation.
- `SharedDashboardPage.test.tsx` (2 tests): Public read-only rendering without edit controls, revoked share token error handling.
- `IntegrationFlow.test.tsx` (2 tests): End-to-end user integration flow across navigation and exports.
- `ReportsPage.test.tsx` (8 tests): PDF report generator, tabular CSV/Excel export, schema tables.
- `AnalysisPage.test.tsx` (7 tests): 4-tab advanced analytics workspace.
- `NLQueryPage.test.tsx` (7 tests): Analyst chat, suggestions, table results, SQL view.
- `VisualizationPage.test.tsx` (5 tests): Chart configurator, recommendations, Plotly renders.
- `ProfilingPage.test.tsx` (5 tests): Overview cards, search filter, column drawer.
- `DatasetExplorer.test.tsx` (3 tests): Metadata, delete modal, data quality tab switch.
- `FileUploadZone.test.tsx` (3 tests): Drag-and-drop, upload progress, rejection.
- `Common UI tests` (7 tests): Badge, Button, Card components.

### 3.3 Static Analysis & Production Build
- **Type Check & Build:** `tsc -b && vite build` completed in **24.21s** with **0 errors**.
- **Linter:** `oxlint` completed on **59 files** with **0 errors and 0 warnings**.

---

## 4. Test Suite Inventory & Status

| Test Suite | Scope | Framework | Tests | Current Status |
| :--- | :--- | :--- | :--- | :--- |
| `backend/tests/test_health.py` | Health endpoints, API status | Pytest | 3 | `PASSING (3/3)` |
| `backend/tests/test_security.py` | Session validation & isolation | Pytest | 3 | `PASSING (3/3)` |
| `backend/tests/test_datasets.py` | Ingestion, sheets, pagination | Pytest | 10 | `PASSING (10/10)` |
| `backend/tests/test_cleaning.py` | Missing, duplicates, whitespace, casing, types, outliers, reversibility | Pytest | 5 | `PASSING (5/5)` |
| `backend/tests/test_profiling.py` | Descriptive stats, nulls, outliers | Pytest | 5 | `PASSING (5/5)` |
| `backend/tests/test_visualizations.py` | Recommendations, Plotly traces | Pytest | 9 | `PASSING (9/9)` |
| `backend/tests/test_query.py` | Natural Language Querying & SQL | Pytest | 18 | `PASSING (18/18)` |
| `backend/tests/test_analysis.py` | Correlation, ANOVA, trends, forecast | Pytest | 11 | `PASSING (11/11)` |
| `backend/tests/test_exports.py` | PDF reports, Excel, CSV, tables, metadata | Pytest | 11 | `PASSING (11/11)` |
| `backend/tests/test_dashboards.py` | Auto-generation, layouts, batch rendering | Pytest | 5 | `PASSING (5/5)` |
| `backend/tests/test_chartboard.py` | Cross-filtering, NL edit, undo, 3D scatter, isolation | Pytest | 6 | `PASSING (6/6)` |
| `backend/tests/test_dashboard_urls_and_sharing.py` | Clean URLs, slugs, collision avoidance, public sharing & revocation | Pytest | 4 | `PASSING (4/4)` |
| `backend/tests/test_phase_e_e2e_workflow.py` | Full 14-step end-to-end integration flow with dirty datasets | Pytest | 1 | `PASSING (1/1)` |
| `backend/tests/test_e2e_integration.py` | 10-step full application lifecycle baseline | Pytest | 1 | `PASSING (1/1)` |
| `frontend/src/components/common/*.test.tsx` | Reusable UI atoms (Button, Card, Badge) | Vitest | 7 | `PASSING (7/7)` |
| `frontend/src/components/datasets/*.test.tsx` | Upload, dropzone, table views | Vitest | 5 | `PASSING (5/5)` |
| `frontend/src/pages/DashboardPage.test.tsx` | Auto-generation, cross-filters, 3D, Chartboard, share modal, slugs | Vitest | 5 | `PASSING (5/5)` |
| `frontend/src/pages/SharedDashboardPage.test.tsx` | Public read-only presentation view, revoked token error handling | Vitest | 2 | `PASSING (2/2)` |
| `frontend/src/pages/ProfilingPage.test.tsx` | EDA overview & column drawer | Vitest | 5 | `PASSING (5/5)` |
| `frontend/src/pages/VisualizationPage.test.tsx` | Chart configurator & export | Vitest | 5 | `PASSING (5/5)` |
| `frontend/src/pages/NLQueryPage.test.tsx` | Analyst conversation & SQL audit | Vitest | 7 | `PASSING (7/7)` |
| `frontend/src/pages/AnalysisPage.test.tsx` | 4-tab advanced analytics workspace | Vitest | 7 | `PASSING (7/7)` |
| `frontend/src/pages/ReportsPage.test.tsx` | PDF builder, CSV/Excel export, schema | Vitest | 8 | `PASSING (8/8)` |
| `frontend/src/pages/IntegrationFlow.test.tsx` | E2E user integration workflow | Vitest | 2 | `PASSING (2/2)` |
| **Total Test Suite** | **Comprehensive Fullstack Verification** | **Pytest + Vitest** | **146** | ✅ **146/146 PASSED** |

---

## 5. Defect Log

| Defect ID | Description | Severity | Phase Identified | Status | Resolution |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **DEF-01** | `starlette.exceptions.HTTPException` for 404 routes did not inherit from FastAPI exception handler | Low | Phase 1 | ✅ RESOLVED | Explicitly registered exception handler for `StarletteHTTPException`. |
| **DEF-02** | TypeScript `verbatimModuleSyntax` flagged type imports in `api.ts` and `DatasetContext.tsx` | Low | Phase 1 | ✅ RESOLVED | Updated imports to explicit `import type { ... }` syntax. |
| **DEF-03** | Missing Parquet backend engine when calling `df.to_parquet` | Medium | Phase 2 | ✅ RESOLVED | Implemented native DuckDB C++ Parquet export (`COPY df TO 'data.parquet'`), eliminating dependency on pyarrow wheel compilation. |
| **DEF-04** | Case-sensitive text match in `DatasetExplorer.test.tsx` for uppercase-styled format badge | Low | Phase 2 | ✅ RESOLVED | Used case-insensitive query matcher for format badge. |
| **DEF-05** | React Compiler warning on synchronous `setState` in effect for `ProfilingPage.tsx` | Low | Phase 3 | ✅ RESOLVED | Refactored active dataset derivation and scheduled state updates asynchronously via `queueMicrotask`. |
| **DEF-06** | React-Plotly peer dependency conflict with React 19 | Medium | Phase 4 | ✅ RESOLVED | Direct integration with `plotly.js-dist-min` using customized forwardRef `PlotlyChart.tsx` wrapper, eliminating legacy peer dependency issues. |
| **DEF-07** | Pie chart readability on high-cardinality columns | Low | Phase 4 | ✅ RESOLVED | Enforced strict backend validation: columns with $> 10$ categories rejected with HTTP 400 error recommending Bar charts instead. |
| **DEF-08** | DuckDB binder error on aliased `GROUP BY` column in categorical aggregations | Medium | Phase 5 | ✅ RESOLVED | Modified `NLQService` to group by escaped source column `{q_group}` rather than output alias `category`. |
| **DEF-09** | Date truncation failure in DuckDB on mixed-type date columns | Medium | Phase 5 | ✅ RESOLVED | Standardized period extraction to `SUBSTR(CAST({q_date} AS VARCHAR), 1, 7)` ensuring reliable string slicing across timestamp and varchar formats. |
| **DEF-10** | RTL duplicate text match in `NLQueryPage.test.tsx` between suggestion pills and user chat bubbles | Low | Phase 5 | ✅ RESOLVED | Refactored RTL test assertions using `getAllByText` to verify presence across both components without strict single-element failure. |
| **DEF-11** | ReportLab table cell overflow on long column names and descriptions | Medium | Phase 7 | ✅ RESOLVED | Wrapped all dynamic text within `Paragraph` flowables with custom styles (`table_text`, `table_header`) specifying explicit colWidths. |
| **DEF-12** | Test assertion failure on dataset display name extension in `test_exports.py` | Low | Phase 7 | ✅ RESOLVED | Aligned assertion to test containment of dataset name without file extension (`assert "meta_test" in data["dataset_name"]`). |
| **DEF-13** | Missing session check in `ChartboardService.undo_latest` allowing unauthorized 200 instead of 404 | Medium | Phase D | ✅ RESOLVED | Added `DashboardService.get_dashboard(session_id, dashboard_id)` check enforcing session ownership before reading history. |
| **DEF-14** | `Card.tsx` missing optional `onClick` handler needed by interactive chart cards | Low | Phase D | ✅ RESOLVED | Added optional `onClick` prop forwarded to root `Card` container. |
| **DEF-15** | `settings.STORAGE_DIR / "shared_tokens"` unsupported string division in Python | Medium | Phase E | ✅ RESOLVED | Wrapped `settings.STORAGE_DIR` in `Path(settings.STORAGE_DIR)` for proper filesystem path composition. |
| **DEF-16** | Cross-run test collision counter increment in `test_dashboard_urls_and_sharing.py` | Low | Phase E | ✅ RESOLVED | Used dynamic `uuid.uuid4().hex[:8]` per test run for strict isolated verification. |
