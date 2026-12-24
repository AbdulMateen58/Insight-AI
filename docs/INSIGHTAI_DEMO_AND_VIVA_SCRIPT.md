# InsightAI — Live Demonstration & Viva Defense Guide

**Purpose:** Complete, step-by-step walkthrough script for live evaluator demonstrations, college project vivas, and technical interview defenses.  
**Demonstration Time:** 5 to 7 Minutes  
**Demonstration Dataset:** A sample messy spreadsheet (e.g., `retail_sales_messy.csv`) containing blanks, currency text (`$`), untrimmed whitespace, duplicate rows, and casing variations.

---

## 1. Pre-Demonstration Setup Checklist (Do This Before the Meeting)

1. **Verify Backend Status:**
   - Open PowerShell Terminal 1:
     ```powershell
     cd "d:\Final Year Project\backend"
     .venv\Scripts\Activate.ps1
     uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
     ```
   - Verify terminal displays: `Application startup complete.`
2. **Verify Frontend Status:**
   - Open PowerShell Terminal 2:
     ```powershell
     cd "d:\Final Year Project\frontend"
     npm run dev
     ```
   - Verify terminal displays: `Local: http://localhost:5173/`
3. **Open Browser Tabs:**
   - Tab 1: `http://localhost:5173/` (Primary InsightAI Workspace)
   - Tab 2: `http://127.0.0.1:8000/docs` (Interactive FastAPI Swagger Documentation — keep minimized for technical questions)
   - Tab 3: Incognito Window (Ready for testing public presentation sharing)

---

## 2. Step-by-Step Live Demonstration Walkthrough

### Phase 1: Problem Introduction & Multi-Format Ingestion (0:00 – 1:00)
- **On Screen:** Navigate to `/datasets`. Show the drag-and-drop file upload zone.
- **What You Do:** Drag and drop `retail_sales_messy.csv` (or an Excel `.xlsx` file).
- **What to Say:**
  > *"Welcome. Today I am demonstrating **InsightAI**, an autonomous, privacy-first data analysis web application. In real-world enterprise environments, business users deal with messy, inconsistent spreadsheets from various legacy systems. Manually cleaning and building dashboards in tools like Power BI takes hours, and uploading private corporate files to public chatbots violates enterprise privacy.*
  > 
  > *Notice that as I drop this file into the dropzone, InsightAI instantly validates the file format, checks that it does not exceed our 50MB boundary, and converts it into compressed Apache Parquet format using an embedded DuckDB columnar engine in under 200 milliseconds. If this were a multi-sheet Excel workbook, we could switch worksheets with a single click."*
- **Expected Visual Result:** Upload progress reaches 100%, and the dataset appears in the table with total rows, columns, and an active badge.

---

### Phase 2: Data Quality Assessment & Non-Destructive Cleaning (1:00 – 2:15)
- **On Screen:** Click the **"Data Quality"** tab.
- **What You Do:** Scroll through the detected issues list and point out the Quality Score card.
- **What to Say:**
  > *"Before any analysis can be trusted, we must assess data health. Clicking 'Data Quality' reveals our automated assessment. Notice our initial Quality Score is 68 out of 100.*
  > 
  > *Our engine evaluates 8 distinct quality dimensions. Here, it has detected 14 missing cells, 2 duplicate rows, untrimmed whitespace in the Region column, casing inconsistencies where 'East' and 'east' are competing, and formatted currency symbols in the Sales column.*
  > 
  > *Now, I will click **'Auto-Clean Dataset'**. In less than one second, our conservative cleaning recipe executes: whitespace is trimmed, categories are normalized to Title Case, currency symbols are stripped to create numeric floats, and missing values are safely imputed with column medians. Notice our Quality Score has jumped from 68 to 96!*
  > 
  > *Crucially, our raw source dataset is 100% immutable and untouched in `data.parquet`. The cleaned version is saved separately in `data_cleaned.parquet`, complete with a full audit log in `cleaning_history.json`. We can toggle back to the raw version or revert at any time."*
- **Expected Visual Result:** Quality score badge turns vibrant green (90+), issues are marked resolved, and audit summary displays total operations applied.

---

### Phase 3: Autonomous Dashboard Synthesis & KPIs (2:15 – 3:30)
- **On Screen:** Navigate to **"Dashboards"** in the sidebar. Click **"Generate Dashboard"**.
- **What You Do:** Hover over the generated KPI cards and the different charts.
- **What to Say:**
  > *"Now that our data is clean, we click 'Generate Dashboard'. InsightAI's heuristic layout engine inspects column data types and cardinalities to automatically synthesize this responsive 12-column dashboard.*
  > 
  > *At the top, notice our Key Performance Indicator cards: Total Sales and Average Profit. Because our dataset has a date column, InsightAI automatically computes period-over-period comparison deltas, showing a +12.4% increase with a green indicator.*
  > 
  > *Below the KPIs, notice how the engine selects complementary visualization types: a time-series line chart showing the monthly revenue trend, a sorted bar chart breaking down sales by region, a donut chart showing category market share, and a distribution histogram."*
- **Expected Visual Result:** Dashboard loads with 2–4 KPI cards and 3–5 diverse charts rendered smoothly in Plotly.

---

### Phase 4: Power BI-Style Coordinated Cross-Filtering (3:30 – 4:30)
- **On Screen:** Focus on the regional bar chart.
- **What You Do:** Click the **"Technology"** bar or pie slice.
- **What to Say:**
  > *"Now let's examine interactivity. Just like in Microsoft Power BI, clicking any visual element coordinates filtering across the entire canvas.*
  > 
  > *Watch what happens when I click the 'Technology' bar: immediately, all KPI cards, the monthly trendline, and the table update simultaneously to reflect Technology only. Our filter impact counter displays 'Showing 42 of 150 rows', and a removable filter chip appears in our sticky filter bar.*
  > 
  > *Crucially, we enforce a **Single Calculation Model**. All widgets are updated via a single atomic DuckDB SQL batch query on the server (`POST /dashboards/{id}/render-data`). This completely eliminates metric divergence where different charts calculate conflicting totals.*
  > 
  > *Furthermore, notice the browser address bar: the active filter is safely serialized into the URL query parameters (`?cat_Category=Technology`). If I refresh the browser, the exact filtered view is hydrated and restored."*
- **Expected Visual Result:** All charts smoothly transition to filtered values; filter chip appears; address bar updates.

---

### Phase 5: Natural-Language Chartboard Editor & Undo (4:30 – 5:30)
- **On Screen:** Click the **"Chartboard AI"** button in the header.
- **What You Do:** Open the slide-out drawer. Type: `"Change this bar chart to a line chart"` and click **"Apply Edit"**. Then click **"Undo Last Edit"**.
- **What to Say:**
  > *"Next, let's explore our Chartboard editor. Users often want to adjust visualizations without navigating complex settings panels.*
  > 
  > *I open the Chartboard drawer and type: 'Change this bar chart to a line chart'. Our deterministic rule-based semantic parser analyzes the request, verifies that our dataset has a valid time dimension, applies the mutation, and updates the layout.*
  > 
  > *Notice that we also have a full 10-step rollback history stack. If I click **'Undo Last Edit'**, our backend pops the previous snapshot from `history.json` and immediately restores our original bar chart.*
  > 
  > *If our dataset contains 3 or more continuous numeric columns, Chartboard can also generate interactive 3D scatter plots with orbital camera rotation and depth shading, complete with an accessible one-click 2D view toggle."*
- **Expected Visual Result:** Chart changes to a line chart; clicking undo immediately restores the bar chart.

---

### Phase 6: Clean URLs, Public Sharing & PDF Reporting (5:30 – 6:30)
- **On Screen:** Click the title pencil icon, rename to `"Executive Q3 Overview"`, click **"Share Presentation"**, copy the link, and paste it into the Incognito window.
- **What You Do:** Interact with filters in the incognito window, return to the main tab, click **"Revoke Access"**, and refresh the incognito tab.
- **What to Say:**
  > *"Finally, let's look at sharing and reporting. Notice the clean URL: `/dashboards/executive-q3-overview`. Renaming the dashboard dynamically updates the slug and browser history with collision handling.*
  > 
  > *When presenting to stakeholders, I click **'Share Presentation'**. InsightAI generates a 32-character cryptographic token. Opening this in an incognito window displays an unbranded, distraction-free presentation canvas.*
  > 
  > *Notice that interactive cross-filtering is fully preserved, but all editing controls, delete buttons, Chartboard AI, and raw CSV downloads are completely stripped, enforcing strict read-only security.*
  > 
  > *If I return to my dashboard and click **'Revoke Access'**, refreshing the incognito window immediately returns a clean 404 'Link expired or revoked' card.*
  > 
  > *For offline board meetings, clicking **'Export PDF'** generates a publication-ready executive summary compiled using ReportLab's two-pass NumberedCanvas with running headers and page numbers.*
  > 
  > *The entire application is verified by 146 automated tests with zero linter warnings. That concludes the demonstration. I am happy to answer your questions."*
- **Expected Visual Result:** Clean unbranded presentation view in incognito; instant revocation; PDF download initiates.

---

## 3. Top 10 Most Likely Viva Questions & Instant Answers

#### 1. "Where is the data stored? Are you using MongoDB or PostgreSQL?"
> *"Neither. We use embedded in-process **DuckDB** reading directly from local **Apache Parquet** files in session-isolated directories. Parquet gives us columnar compression and preserves data types, while DuckDB executes analytical queries 10 to 50 times faster than relational databases without requiring a separate database server."*

#### 2. "How do you ensure user privacy when using AI?"
> *"We enforce a strict privacy boundary: our `PromptBuilder` sends **only column names and data types** to the LLM. Not a single row of raw user data ever leaves the server. The LLM only generates a structured JSON query plan, and DuckDB executes the math locally."*

#### 3. "What happens if the internet goes down? Will the application crash?"
> *"No. InsightAI is offline-first. All data cleaning, Parquet storage, DuckDB SQL execution, and statistical modeling run 100% locally. If there is no internet, our built-in `MockProvider` handles natural language queries deterministically without any external network calls."*

#### 4. "How do you prevent SQL injection?"
> *"We never concatenate raw strings into SQL. All column identifiers are escaped using our `_quote` helper, and all analytical queries use parameterized bindings in DuckDB."*

#### 5. "Why not just delete outlier rows during data cleaning?"
> *"Deleting outlier rows can destroy legitimate high-value transactions (like an enterprise client purchase) and introduces statistical bias. Instead, InsightAI labels outliers for review using Tukey's IQR fences and provides Winsorization—capping values at the fence rather than deleting the record."*

#### 6. "How does cross-filtering prevent different charts from showing conflicting numbers?"
> *"We use a Single Calculation Model. When a filter changes, our backend executes an atomic batch query in DuckDB, applying a single parameterized WHERE clause across all KPI cards, tables, and charts simultaneously. All visuals share the exact same source of truth."*

#### 7. "Why did you use React 19 instead of Next.js?"
> *"InsightAI is an interactive client-side analytics canvas where server-side rendering (SSR) provides zero SEO benefit and would add unnecessary Node.js server overhead. React 19 with Vite gives us instant Hot Module Replacement, lean static bundles, and full concurrent transitions."*

#### 8. "How do you handle statistical significance for correlation and ANOVA without SciPy?"
> *"We implemented the Regularized Incomplete Beta Function directly in Python using a 100-iteration continued fraction expansion (`_betacf`). This calculates mathematically exact two-tailed p-values for Student's t-test and Fisher's F-test without installing a 50MB C-binary SciPy dependency."*

#### 9. "What is your test coverage?"
> *"We have 146 automated tests passing with a 100% pass rate: 92 backend tests in Pytest and 54 frontend tests in Vitest. We test everything from file upload boundaries to our 14-step end-to-end integration flow, and our static linter oxlint reports zero warnings across all 60 files."*

#### 10. "What is the biggest limitation of your project today?"
> *"Our primary limitation is that storage is currently ephemeral and session-based (`storage/sessions/`) rather than backed by an enterprise multi-tenant database like PostgreSQL with OAuth2. For enterprise production, our next step would be connecting DuckDB to AWS S3 using its `httpfs` extension and adding OAuth2 user authentication."*

