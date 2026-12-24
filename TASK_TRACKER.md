# InsightAI — Master Task Tracker

**Version:** 1.9.0  
**Current Phase:** Phase 9 (Completed & Verified)  
**Verification Rule:** Never equate `IMPLEMENTED` with `VERIFIED`. A task only reaches `TESTED` when automated tests pass, and `VERIFIED` only when interactive browser/manual validation confirms proper operation, design fidelity, and error resilience.

### Allowed Status Values
- `NOT STARTED`: Task is defined and scheduled, but no work has begun.
- `IN PROGRESS`: Actively being designed or coded.
- `IMPLEMENTED`: Code is written, but tests or verification gates have not yet been completed.
- `TESTED`: Automated unit/integration tests pass with 100% green status.
- `VERIFIED`: Complete end-to-end verification (automated + manual inspection + documentation) signed off.
- `BLOCKED`: Work cannot proceed due to external dependency or blocking bug.
- `DEFERRED`: Intentionally postponed to a subsequent release.

---

## Task Inventory

### Phase 0: Project Blueprint & Engineering Rules
| Task ID | Task Description | Status | Assignee | Notes / Evidence |
| :--- | :--- | :--- | :--- | :--- |
| **TSK-001** | Inspect workspace and verify installed toolchains (Python, Node, Git) | `VERIFIED` | Architect | Git 2.52, Python 3.13.5, Node v24.22.0 confirmed |
| **TSK-002** | Initialize Git repository and create `.gitignore` (protecting secrets & datasets) | `VERIFIED` | Architect | Git repo initialized; `.gitignore` covers virtualenvs, node_modules, storage |
| **TSK-003** | Create `.env.example` with safe configuration defaults | `VERIFIED` | Architect | Template created without credentials |
| **TSK-004** | Author `docs/PROJECT_REQUIREMENTS.md` (PRD) | `VERIFIED` | Architect | Complete FR-1 through FR-6 & NFRs defined |
| **TSK-005** | Author `docs/ARCHITECTURE.md` (System Architecture) | `VERIFIED` | Architect | Mermaid diagram, folder hierarchy, storage pipeline |
| **TSK-006** | Author `docs/DESIGN_SYSTEM.md` (UI System Specification) | `VERIFIED` | Architect | Slate & indigo palette, typography, component specs |
| **TSK-007** | Author `docs/ACCEPTANCE_CRITERIA.md` | `VERIFIED` | Architect | Measurable pass/fail criteria for Phase 0-8 |
| **TSK-008** | Author `docs/IMPLEMENTATION_PLAN.md` | `VERIFIED` | Architect | Phased milestones, dependencies, and deliverables |
| **TSK-009** | Author `docs/PROGRESS_LOG.md` | `VERIFIED` | Architect | Initial log entry recording architectural decisions |
| **TSK-010** | Author root records (`README.md`, `PROJECT_STATUS.md`, `TASK_TRACKER.md`, `PHASE_CHECKLIST.md`, `TEST_REPORT.md`, `HANDOFF.md`, `CHANGELOG.md`) | `VERIFIED` | Architect | All 7 root records established and aligned |

---

### Phase 1: Project Scaffolding, Core Infrastructure & Health Baseline
| Task ID | Task Description | Status | Assignee | Notes / Evidence |
| :--- | :--- | :--- | :--- | :--- |
| **TSK-101** | Setup Python virtual environment & backend `requirements.txt` | `VERIFIED` | Backend | `.venv` created; pinned dependencies installed cleanly on Python 3.13.5 |
| **TSK-102** | Implement FastAPI application factory, CORS, and logging | `VERIFIED` | Backend | CORS middleware set to `localhost:5173`; structured logger operational |
| **TSK-103** | Implement `GET /api/v1/health` endpoint and Pytest test case | `VERIFIED` | Backend | Returns HTTP 200 with runtime diagnostics; Pytest verified |
| **TSK-104** | Initialize React + TypeScript + Vite frontend project | `VERIFIED` | Frontend | React 19, TypeScript strict mode with `verbatimModuleSyntax` |
| **TSK-105** | Configure Tailwind CSS with custom design tokens | `VERIFIED` | Frontend | Indigo accent (`#4F46E5`), slate canvas (`#F8FAFC`), custom cards |
| **TSK-106** | Build core layout components (`AppLayout`, `Sidebar`, `Topbar`) | `VERIFIED` | Frontend | Collapsible sidebar (64px/240px), sticky header with connectivity badge |
| **TSK-107** | Build reusable UI primitives (`Button`, `Card`, `Badge`, `StateEmpty`, `StateLoading`, `StateError`) | `VERIFIED` | Frontend | Standard component library matching `docs/DESIGN_SYSTEM.md` |
| **TSK-108** | Configure Axios API client with session header injection | `VERIFIED` | Frontend | Automatic `X-Session-ID` injection, 10s timeout, error envelope formatting |
| **TSK-109** | End-to-end integration test: Frontend consumes `/health` endpoint | `VERIFIED` | Fullstack | Live health test verified via Starlette TestClient with HTTP 200 & CORS |

---

### Phase 2: Dataset Ingestion, Storage & Session Management
| Task ID | Task Description | Status | Assignee | Notes / Evidence |
| :--- | :--- | :--- | :--- | :--- |
| **TSK-201** | Implement `FileService` for handling multipart uploads with 50MB limit | `VERIFIED` | Backend | Streaming chunked writer (1MB); 50MB limit & 0-byte validation tested |
| **TSK-202** | Implement CSV/TSV and Excel parsers converting to Apache Parquet | `VERIFIED` | Backend | High-speed conversion using native DuckDB C++ Parquet engine |
| **TSK-203** | Implement session directory management & isolation | `VERIFIED` | Backend | `storage/sessions/{session_id}/datasets/{id}/`; cross-session isolation tested |
| **TSK-204** | Implement endpoints: `POST /upload`, `GET /datasets`, `GET /preview`, `POST /select-sheet`, `PATCH /datasets`, `DELETE /datasets` | `VERIFIED` | Backend | Complete REST endpoints tested with Pytest (16 tests green) |
| **TSK-205** | Build `FileUploadZone.tsx` with drag-and-drop & progress bar | `VERIFIED` | Frontend | Client-side 50MB and extension validation, upload progress bar, test verified |
| **TSK-206** | Build `DatasetExplorer.tsx` with virtualized row inspection | `VERIFIED` | Frontend | Paginated preview via DuckDB, column type badges, column search, sheet selector |
| **TSK-207** | Automated tests for upload pipeline, path sanitization, and preview | `VERIFIED` | Fullstack | 16 backend Pytest + 13 frontend Vitest tests pass with 100% green status |

---

### Phase 3: Automated Data Profiling & Exploratory Data Analysis (EDA)
| Task ID | Task Description | Status | Assignee | Notes / Evidence |
| :--- | :--- | :--- | :--- | :--- |
| **TSK-301** | Implement `ProfilingService` for dataset completeness, duplicates, and memory | `VERIFIED` | Backend | Implemented in `profiling_service.py`; verified via test_profiling.py |
| **TSK-302** | Implement numeric column statistics (mean, median, std, IQR, skewness, histogram bins) | `VERIFIED` | Backend | Verified against reference values; five-number summaries and 10 bins generated |
| **TSK-303** | Implement categorical column statistics (unique count, top 10 frequencies) | `VERIFIED` | Backend | Tested with known frequency counts; heuristic date and boolean detection active |
| **TSK-304** | Implement `GET /api/v1/datasets/{id}/profile` endpoint | `VERIFIED` | Backend | Endpoint with caching and force_refresh active under session isolation |
| **TSK-305** | Build `ProfilingPage.tsx` with KPI metric cards and missing values chart | `VERIFIED` | Frontend | Comprehensive overview with health score gauge, dimensions, completeness, duplicates |
| **TSK-306** | Build expandable `ColumnProfileDetail.tsx` with distribution charts | `VERIFIED` | Frontend | Interactive 10-bin CSS/SVG distribution histogram, category frequency bars, and alerts |
| **TSK-307** | Automated tests for profiling accuracy against known datasets | `VERIFIED` | Fullstack | 21 backend Pytest + 18 frontend Vitest tests pass with 100% green status |

---

### Phase 4: Interactive Visualizations & Charting Engine
| Task ID | Task Description | Status | Assignee | Notes / Evidence |
| :--- | :--- | :--- | :--- | :--- |
| **TSK-401** | Implement Smart Chart Recommendation algorithm based on column datatypes | `VERIFIED` | Backend | Implemented in `visualization_service.py` with explainable scoring (temporal trends, categorical comparisons, distributions, correlations, pie category limit) |
| **TSK-402** | Integrate Plotly.js with custom light theme and color-blind sequence | `VERIFIED` | Frontend | Built `PlotlyChart.tsx` with accessible 8-color palette (`#4F46E5`, `#06B6D4`, etc.), auto-resizing via ResizeObserver, and custom light styling |
| **TSK-403** | Build `ChartConfigurator.tsx` for custom X/Y axes, chart types, and aggregations | `VERIFIED` | Frontend | Dual-panel builder supporting 7 chart types, dynamic X/Y axis dropdowns, aggregations (count, sum, avg, min, max, median), grouping, and live validation |
| **TSK-404** | Implement chart export utility (download high-res PNG / vector SVG) | `VERIFIED` | Frontend | Built imperatively in `PlotlyChart.tsx` using `Plotly.downloadImage` (PNG: 2x scale, 1200x700; SVG: vector format) |
| **TSK-405** | Component and visual regression tests for charting | `VERIFIED` | Fullstack | 9 new backend Pytest tests (30 total) + 5 new frontend Vitest tests (23 total) with 100% green status |

---

### Phase 5: Natural Language Querying (NLQ) & Analytical Engine
| Task ID | Task Description | Status | Assignee | Notes / Evidence |
| :--- | :--- | :--- | :--- | :--- |
| **TSK-501** | Build `AIProvider` interface with OpenAI, Claude, Ollama, and Mock providers | `VERIFIED` | Backend | Implemented `AIProvider` base ABC, `MockProvider` deterministic fallback rules engine, `OpenAIProvider` with async HTTPX, and factory pattern in `app/services/ai/` |
| **TSK-502** | Implement `PromptBuilder` packaging schema and statistics only (Privacy Guard) | `VERIFIED` | Backend | Privacy guard sanitizes prompt injections, enforces strict schema limits, and guarantees zero raw rows or cell values are ever transmitted to external AI providers |
| **TSK-503** | Build SQL validation sandbox (read-only `SELECT` enforcement) | `VERIFIED` | Backend | Implemented AST-like / regex safety gates prohibiting non-SELECT commands, DDL, mutations, PRAGMAs, file writes, and multi-statement injection |
| **TSK-504** | Implement DuckDB execution engine running queries on Parquet views | `VERIFIED` | Backend | Implemented `NLQService` running safe, type-aware DuckDB queries on session-isolated Parquet files with column quoting and robust date extraction |
| **TSK-505** | Build `NLQueryPage.tsx` with query input, suggested pills, and result table | `VERIFIED` | Frontend | Built full chat workspace with dataset switching, offline/AI provider status pill, message bubbles, result tables with toggle, and Plotly charts |
| **TSK-506** | Build transparent "View SQL Query" audit modal | `VERIFIED` | Frontend | Built in `ChatMessageItem.tsx` with collapsible SQL view, monospace styling, and one-click copy button |
| **TSK-507** | Automated tests for SQL sandbox, privacy boundaries, and mock fallback | `VERIFIED` | Fullstack | 18 new backend tests in `test_query.py` (48 total backend tests) + 7 new frontend tests in `NLQueryPage.test.tsx` (30 total frontend tests) with 100% green status (78 total tests) |

---

### Phase 6: Statistical Analysis & Trend Forecasting
| Task ID | Task Description | Status | Assignee | Notes / Evidence |
| :--- | :--- | :--- | :--- | :--- |
| **TSK-601** | Implement Pearson & Spearman correlation calculation in `AnalysisService` | `VERIFIED` | Backend | Implemented in `AnalysisService.compute_correlation`, exact two-tailed t-test p-values, zero-variance filtering. |
| **TSK-602** | Implement OLS trend slope, direction, and moving average calculations | `VERIFIED` | Backend | Implemented in `AnalysisService.compute_trends`, OLS polyfit, $R^2$, slope p-value, rolling MA. |
| **TSK-603** | Implement time-series forecasting with out-of-time evaluation & confidence intervals | `VERIFIED` | Backend | Implemented in `AnalysisService.compute_forecast`, strict temporal holdout backtesting (MAE/RMSE/MAPE), 80%/95% CIs. |
| **TSK-604** | Implement grouped summaries & between-group hypothesis tests | `VERIFIED` | Backend | Implemented in `AnalysisService.compute_group_summary`, Student's t-test ($k=2$) & One-Way ANOVA F-test ($k \ge 3$). |
| **TSK-605** | Build `AnalysisPage.tsx` with 4-tab interactive statistical workspace | `VERIFIED` | Frontend | Built with Correlation Matrix, Group Comparisons, Chronological Trends, and Forecasting with Plotly charts. |
| **TSK-606** | Automated tests for correlation, group tests, trends, and forecasting | `VERIFIED` | Fullstack | 11 Pytest backend tests and 7 Vitest frontend tests passing 100%. |

---

### Phase 7: Reports, Exports & Workspace Polish
| Task ID | Task Description | Status | Assignee | Notes / Evidence |
| :--- | :--- | :--- | :--- | :--- |
| **TSK-701** | Build `ExportService` for publication PDF reports, multi-sheet Excel (.xlsx), and filtered CSV downloads | `VERIFIED` | Backend | Implemented `export_service.py` with ReportLab `NumberedCanvas`, openpyxl, DuckDB CSV stream, and table export; 11 Pytest tests passing. |
| **TSK-702** | Build `ReportsPage.tsx` with print-ready executive summary view, metadata preview, and export options | `VERIFIED` | Frontend | Full `ReportsPage.tsx` implemented with PDF generator, CSV/Excel tabular exporter, and schema table downloads; 8 Vitest tests passing. |
| **TSK-703** | Integrate direct export actions into DatasetExplorer and AnalysisPage tables | `VERIFIED` | Frontend | Added "Export CSV" and "Export Excel" to `DatasetExplorer.tsx` and custom table export actions to correlation, group summary, and forecast cards. |
| **TSK-704** | Complete accessibility, MIME type, and download filename testing | `VERIFIED` | Fullstack | Verified Content-Disposition headers, MIME types, RFC 4180 quotes, and accessible form controls across pages. |
| **TSK-705** | Production build and verification check for export engine | `VERIFIED` | Fullstack | Zero lint errors; 70/70 backend Pytest tests pass; 45/45 frontend Vitest tests pass; production bundle built in 2.03s. |

---

### Phase 8: End-to-End Verification, Performance Optimization & Final Delivery
| Task ID | Task Description | Status | Assignee | Notes / Evidence |
| :--- | :--- | :--- | :--- | :--- |
| **TSK-801** | Run full backend Pytest suite with coverage check | `VERIFIED` | Fullstack | 71/71 backend tests pass in 3.86s, including comprehensive `test_e2e_integration.py` 10-step lifecycle test. |
| **TSK-802** | Run full frontend Vitest suite with component and integration coverage | `VERIFIED` | Fullstack | 47/47 frontend tests pass in 3.38s across 12 test suites, including `IntegrationFlow.test.tsx`. |
| **TSK-803** | End-to-end integration and workflow verification (Ingestion to Export to Delete) | `VERIFIED` | Fullstack | Complete multi-step flow verified: upload CSV/XLSX, sheet switch, preview, profile, charts, NLQ, statistical analysis, PDF/Excel/CSV exports, deletion revocation. |
| **TSK-804** | Execute security audit: secret protection, sandboxing, path safety, error leak prevention | `VERIFIED` | Security | Confirmed zero exposed secrets, strict session validation, path traversal defense, and sanitized user-facing error envelopes. |
| **TSK-805** | Finalize `TEST_REPORT.md`, `PROJECT_STATUS.md`, `CHANGELOG.md`, and `HANDOFF.md` | `VERIFIED` | Architect | All project documentation fully updated and synchronized for final delivery. |

---

### Phase 9: Final Acceptance and Handover
| Task ID | Task Description | Status | Assignee | Notes / Evidence |
| :--- | :--- | :--- | :--- | :--- |
| **TSK-901** | Audit actual project against all 38 criteria in `docs/ACCEPTANCE_CRITERIA.md` | `VERIFIED` | QA Engineer | 38/38 criteria verified (100% PASS rate across Phases 0 through 8). |
| **TSK-902** | Execute complete automated test suites (Pytest + Vitest + build + lint) | `VERIFIED` | QA Engineer | 71 backend tests pass, 47 frontend tests pass (118/118 total), production build clean, 0 lint warnings. |
| **TSK-903** | Execute live server verification of application on Windows | `VERIFIED` | QA Engineer | Live backend on port 8000 and frontend on port 5173 verified; complete 13-step live E2E check passed. |
| **TSK-904** | Security and deployment review | `VERIFIED` | QA Engineer | Confirmed zero committed `.env` secrets, path traversal defenses (`is_relative_to`), session isolation, and sanitized error messages. |
| **TSK-905** | Final documentation, README overhaul, and project handover report | `VERIFIED` | QA Engineer | `README.md` updated with complete Windows startup, testing, troubleshooting, and limitations; verdict signed off. |

---

## Enhancement Roadmap (Phases A through H)

### Phase A: Codebase Audit & Implementation Plan (Current Phase)
| Task ID | Task Description | Status | Assignee | Notes / Evidence |
| :--- | :--- | :--- | :--- | :--- |
| **TSK-ENH-A01** | Inspect repository, frontend, backend, routes, charting, storage, and tests | `VERIFIED` | Architect | Plotly.js, DuckDB Parquet storage, 118 passing tests confirmed. |
| **TSK-ENH-A02** | Author comprehensive Feature Matrix covering all requested capabilities | `VERIFIED` | Architect | Feature matrix created evaluating existing code, gaps, risks, and tests. |
| **TSK-ENH-A03** | Author 6 architectural specification documents in `docs/` | `VERIFIED` | Architect | `AUTO_DASHBOARD_PLAN`, `DATA_CLEANING_POLICY`, `CHARTBOARD_DESIGN`, `DASHBOARD_INTERACTIONS`, `DASHBOARD_URLS`, `ENHANCEMENT_ACCEPTANCE_CRITERIA`. |
| **TSK-ENH-A04** | Update project control documents (`TASK_TRACKER.md`, `HANDOFF.md`, `PROJECT_STATUS.md`) | `VERIFIED` | Architect | Enhancements structured in dependency order with exact next task. |

---

### Phase B: Automatic Data Cleaning Engine & Storage Layer
| Task ID | Task Description | Status | Assignee | Notes / Evidence |
| :--- | :--- | :--- | :--- | :--- |
| **TSK-ENH-B01** | Implement `CleaningService` with deduplication, median/mode imputation, and outlier Winsorizing | `VERIFIED` | Backend | Implemented in `backend/app/services/cleaning_service.py`. Safe non-destructive rules. |
| **TSK-ENH-B02** | Implement non-destructive storage (`data_cleaned.parquet`) and audit log (`cleaning_history.json`) | `VERIFIED` | Backend | Guaranteed raw data immutability checked via bitwise SHA256 hashes. |
| **TSK-ENH-B03** | Implement clean REST API endpoints (`/clean/assess`, `/clean/auto`, `/clean/history`, `/clean/toggle`, `/clean/revert`) | `VERIFIED` | Backend | Endpoints exposed in `backend/app/api/v1/endpoints/datasets.py`. |
| **TSK-ENH-B04** | Build UI Data Cleaning Hub in `DatasetExplorer.tsx` and `DataQualityReview.tsx` | `VERIFIED` | Frontend | Quality score badge, formula drawer, issues cards, options, before/after summary. |
| **TSK-ENH-B05** | Pytest and Vitest test suites for cleaning engine | `VERIFIED` | Fullstack | 5 deterministic backend pytest tests + Vitest tests passing. |

---

### Phase C: Automatic Dashboard Generation & Layout Engine
| Task ID | Task Description | Status | Assignee | Notes / Evidence |
| :--- | :--- | :--- | :--- | :--- |
| **TSK-ENH-C01** | Implement automatic KPI selection heuristic (keyword priority, aggregation, period delta) | `VERIFIED` | Backend | Implemented in `DashboardService._generate_kpis` with candidate metrics and period-over-period comparison. |
| **TSK-ENH-C02** | Implement automatic chart selection heuristic (temporal, breakdown, share, distribution) | `VERIFIED` | Backend | Implemented in `DashboardService._generate_charts` with card slot layout generation and cardinality guards. |
| **TSK-ENH-C03** | Implement `DashboardConfig` schema, persistence, and CRUD endpoints | `VERIFIED` | Backend | Persists in `storage/sessions/{session_id}/dashboards/{id}/dashboard.json`. Full CRUD in `dashboards.py`. |
| **TSK-ENH-C04** | Build interactive 12-column responsive dashboard grid canvas in frontend | `VERIFIED` | Frontend | Built in `DashboardGrid.tsx` and `DashboardPage.tsx` with responsive layout and empty state. |
| **TSK-ENH-C05** | Pytest and Vitest test suites for auto-dashboard generation | `VERIFIED` | Fullstack | 5 backend tests in `test_dashboards.py` + 4 frontend tests in `DashboardPage.test.tsx` passing. |

---

### Phase D: Interactive Cross-Filtering, Chartboard & 3D Charts
| Task ID | Task Description | Status | Assignee | Notes / Evidence |
| :--- | :--- | :--- | :--- | :--- |
| **TSK-ENH-D01** | Enhance `PlotlyChart.tsx` with `plotly_click` and `plotly_selected` event hooks | `VERIFIED` | Frontend | Normalizes click payloads to filter objects; captures point clicks across bar, pie, and scatter charts. |
| **TSK-ENH-D02** | Implement backend atomic batch query endpoint (`POST /dashboards/{id}/render-data`) | `VERIFIED` | Backend | Single parameterized SQL WHERE clause across all cards; handles 0 matched rows gracefully. |
| **TSK-ENH-D03** | Build central dashboard filter reducer with toggle and multi-select support | `VERIFIED` | Frontend | Built in `DashboardFilterBar.tsx` and `DashboardPage.tsx`; zero metric divergence across cards. |
| **TSK-ENH-D04** | Build Active Filter Ribbon with filter chips, row match counter, and reset button | `VERIFIED` | Frontend | Shows active removable filter chips, row impact metric (`Showing X of Y rows`), and reset action. |
| **TSK-ENH-D05** | Pytest and Vitest test suites for cross-filtering and batch rendering | `VERIFIED` | Fullstack | Verified in `test_chartboard.py` and `DashboardPage.test.tsx`. |

---

### Phase E: Natural-Language Chartboard Editor
| Task ID | Task Description | Status | Assignee | Notes / Evidence |
| :--- | :--- | :--- | :--- | :--- |
| **TSK-ENH-E01** | Implement `ChartboardService` mapping natural-language prompts to declarative `DashboardAction`s | `VERIFIED` | Backend | Implemented in `ChartboardService.interpret_instruction` with regex/rule-based intent parser. |
| **TSK-ENH-E02** | Implement schema and action validator enforcing column existence and type compatibility | `VERIFIED` | Backend | Semantic validation with clear error messages and alternative column recommendations. |
| **TSK-ENH-E03** | Implement offline deterministic fallback resolver (`MockChartboardResolver`) | `VERIFIED` | Backend | Operates deterministically without external AI API keys or network access. |
| **TSK-ENH-E04** | Build conversational slide-over drawer UI with action preview and undo/redo history | `VERIFIED` | Frontend | Built in `ChartboardDrawer.tsx` with proposed changes diff preview, GUI controls, and undo button. |
| **TSK-ENH-E05** | Pytest and Vitest test suites for Chartboard prompt resolution and patch application | `VERIFIED` | Fullstack | Comprehensive tests in `test_chartboard.py` and `DashboardPage.test.tsx`. |

---

### Phase F: Optional Meaningful 3D Visualizations
| Task ID | Task Description | Status | Assignee | Notes / Evidence |
| :--- | :--- | :--- | :--- | :--- |
| **TSK-ENH-F01** | Add 3D scatter (`scatter3d`) support to `VisualizationService` and `PlotlyChart.tsx` | `VERIFIED` | Fullstack | Implemented with 3 numeric axes (X, Y, Z), orbital rotation, zoom, depth shading. |
| **TSK-ENH-F02** | Implement recommendation heuristic proposing 3D view only when 3 non-collinear metrics exist | `VERIFIED` | Backend | Requires >= 3 continuous numeric columns before permitting 3D scatter generation. |
| **TSK-ENH-F03** | Add 3D Scatter selector and Z-axis mapping to `ChartConfigurator.tsx` | `VERIFIED` | Frontend | 2D/3D toggle button on card headers and Z-axis selector in ChartboardDrawer. |
| **TSK-ENH-F04** | Pytest and Vitest test suites for 3D chart generation | `VERIFIED` | Fullstack | Incompatible dataset rejection and 3D rendering verified in `test_chartboard.py`. |

---

### Phase G: Clean Dashboard URLs & Sharing Access Control
| Task ID | Task Description | Status | Assignee | Notes / Evidence |
| :--- | :--- | :--- | :--- | :--- |
| **TSK-ENH-G01** | Implement clean routing `/dashboards/:id` and optional alphanumeric slug | `VERIFIED` | Fullstack | Implemented `generate_slug` and slug resolution in `DashboardService`, frontend routing `/dashboards/:idOrSlug`. |
| **TSK-ENH-G02** | Implement URL search parameter filter serialization and hydration | `VERIFIED` | Frontend | Built bidirectional URL sync with candidate column validation in `DashboardPage.tsx`. |
| **TSK-ENH-G03** | Implement cryptographic share token generation and read-only share route (`/d/shared/:token`) | `VERIFIED` | Fullstack | 32-char crypto token generated via `secrets.token_hex(16)`, public read-only view in `SharedDashboardPage.tsx`. |
| **TSK-ENH-G04** | Pytest and Vitest test suites for share token security and URL serialization | `VERIFIED` | Fullstack | 4 tests in `test_dashboard_urls_and_sharing.py` and 2 tests in `SharedDashboardPage.test.tsx` green. |

---

### Phase H: Enhancement E2E Integration & Final Delivery
| Task ID | Task Description | Status | Assignee | Notes / Evidence |
| :--- | :--- | :--- | :--- | :--- |
| **TSK-ENH-H01** | Implement full end-to-end integration test covering all enhancement features | `VERIFIED` | Fullstack | Complete 14-step user journey verified in `test_phase_e_e2e_workflow.py`. |
| **TSK-ENH-H02** | Execute regression test suite verifying 100% pass rate across baseline and enhancement tests | `VERIFIED` | Fullstack | 146 total automated tests green (92 backend + 54 frontend). |
| **TSK-ENH-H03** | Execute production build, typecheck, and linter check | `VERIFIED` | Fullstack | `tsc -b && vite build` and `oxlint` pass with zero errors and zero warnings. |
| **TSK-ENH-H04** | Finalize enhancement documentation and handoff guide | `VERIFIED` | Architect | `PROJECT_STATUS.md`, `PHASE_CHECKLIST.md`, `TEST_REPORT.md`, `CHANGELOG.md`, `HANDOFF.md`, `README.md` updated. |
