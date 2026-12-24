# InsightAI — Automatic Dashboard Generation Specification

**Document Version:** 1.0.0  
**Status:** Approved Architectural Specification  
**Scope:** Automated KPI Selection, Smart Multi-Card Layouts & Dashboard Persistence  

---

## 1. Overview

The **Automatic Dashboard Generator** allows users to instantly convert any ingested dataset into a curated, executive-grade analytical dashboard with zero manual chart configuration.

Upon dataset selection or after automated cleaning, the engine evaluates column data types, distributions, cardinalities, and statistical correlations to synthesize:
1. **3–4 Top-Level KPI Metric Cards** highlighting primary measures, volume, and period-over-period trends.
2. **4–6 Complementary Visualizations** covering temporal trends, categorical distributions, composition shares, and statistical relationships.
3. **Structured Dashboard Grid Configuration** saved in JSON format, fully editable via the natural-language Chartboard or interactive UI.

---

## 2. Heuristics for Automated Dashboard Synthesis

### 2.1 KPI Metric Selection Heuristics
KPIs are placed in the top banner to give immediate business context.
- **Metric Identification:**
  - Priority 1: High-impact numeric measures identified by keyword scoring (`revenue`, `sales`, `profit`, `margin`, `amount`, `spend`, `cost`, `total`, `balance`).
  - Priority 2: General continuous numeric metrics with high analytical variance ($CV > 0.15$).
  - Priority 3: Entity volume metrics (count of distinct values in ID / categorical columns: `user_id`, `order_id`, `customer`, `transaction`).
- **Aggregation Assignment:**
  - Currency / Revenue / Volume -> `sum`.
  - Rate / Ratio / Score / Percentage / Age -> `avg`.
  - ID / Code / Key -> `count_distinct`.
- **Temporal Context & Growth Delta:**
  - If a datetime column exists, the KPI engine partitions the dataset into the current period vs prior period (e.g., current month vs prior month, or second half vs first half).
  - Automatically calculates:
    $$\Delta = \text{Current Value} - \text{Prior Value}$$
    $$\%\text{ Growth} = \frac{\Delta}{\text{Prior Value}} \times 100$$
  - Emits positive (emerald), negative (rose), or neutral badge indicators.

### 2.2 Chart Selection & Complementary Pairing Heuristics
The engine guarantees diversity in chart types and analytical perspectives:

| Role | Detection Criteria | Selected Chart Type | Configuration |
| :--- | :--- | :--- | :--- |
| **Primary Trend** | $\ge 1$ Datetime column + $\ge 1$ Primary Metric | **Line Chart (Time Series)** | X: Date (aggregated by Day, Month, or Year), Y: Metric (Sum or Avg) |
| **Category Breakdown** | Low/Med cardinality Category ($4 \le k \le 15$) + Metric | **Bar Chart (Ranked)** | X: Category, Y: Metric, Sorted descending, Top 10 limit |
| **Proportional Share** | Very low cardinality Category ($2 \le k \le 6$) | **Donut / Pie Chart** | Category: Dimension, Value: Metric or Count |
| **Bivariate Relationship** | 2 Numeric columns with Pearson $|r| \ge 0.5$ | **Scatter Plot** | X: Metric 1, Y: Metric 2, Trendline: OLS |
| **Distribution / Spread** | Continuous metric with outliers or skewness | **Box Plot or Histogram** | Box plot grouped by high-level category, or 20-bin histogram |
| **Multivariate Exploration (Optional 3D)** | 3 continuous numeric metrics with low collinearity ($|r| < 0.75$) | **3D Scatter Plot** | X: Metric 1, Y: Metric 2, Z: Metric 3, Color: Category |

---

## 3. Structured Dashboard Configuration Schema

A dashboard is completely represented as a declarative JSON document adhering to the Pydantic v2 `DashboardConfig` schema:

```json
{
  "id": "dash_9f8a2b3c",
  "session_id": "session_default_123",
  "dataset_id": "30e100c5-d7ed-4f20-994b-a7790351c4b4",
  "title": "Executive Sales & Operations Overview",
  "description": "Auto-generated analytical dashboard based on ground truth column distributions.",
  "use_cleaned_data": true,
  "created_at": "2026-10-28T12:00:00Z",
  "updated_at": "2026-10-28T12:00:00Z",
  "kpis": [
    {
      "id": "kpi_1",
      "label": "Total Revenue",
      "metric_column": "sales",
      "aggregation": "sum",
      "format": "currency",
      "prefix": "$",
      "precision": 0,
      "comparison": {
        "period_column": "date",
        "current_value": 1420000.0,
        "previous_value": 1280000.0,
        "percentage_change": 10.94,
        "is_positive": true
      }
    },
    {
      "id": "kpi_2",
      "label": "Average Profit Margin",
      "metric_column": "profit",
      "aggregation": "avg",
      "format": "currency",
      "prefix": "$",
      "precision": 2
    },
    {
      "id": "kpi_3",
      "label": "Active Customers",
      "metric_column": "customer_id",
      "aggregation": "count_distinct",
      "format": "number",
      "precision": 0
    }
  ],
  "charts": [
    {
      "id": "chart_trend_1",
      "title": "Monthly Revenue Trend",
      "chart_type": "line",
      "x_column": "date",
      "y_column": "sales",
      "aggregation": "sum",
      "time_granularity": "month",
      "color_column": null,
      "grid_position": { "x": 0, "y": 0, "w": 8, "h": 5 }
    },
    {
      "id": "chart_breakdown_1",
      "title": "Sales by Product Category",
      "chart_type": "bar",
      "x_column": "category",
      "y_column": "sales",
      "aggregation": "sum",
      "sort_order": "desc",
      "grid_position": { "x": 8, "y": 0, "w": 4, "h": 5 }
    },
    {
      "id": "chart_region_share",
      "title": "Regional Volume Distribution",
      "chart_type": "pie",
      "x_column": "region",
      "y_column": "sales",
      "aggregation": "sum",
      "grid_position": { "x": 0, "y": 5, "w": 4, "h": 5 }
    },
    {
      "id": "chart_profit_scatter",
      "title": "Sales vs Profit Relationship",
      "chart_type": "scatter",
      "x_column": "sales",
      "y_column": "profit",
      "color_column": "region",
      "grid_position": { "x": 4, "y": 5, "w": 8, "h": 5 }
    }
  ],
  "global_filters": [
    {
      "column": "region",
      "operator": "equals",
      "value": "West",
      "source_chart_id": "chart_region_share"
    }
  ],
  "layout_version": 1
}
```

---

## 4. Layout & Grid Architecture

InsightAI uses a standard responsive 12-column grid system (`w: 1-12`, `h: 1-10` units):
- **KPI Row (`y: -1` or top container):** Automatically occupies full width, evenly apportioning 1 to 4 KPI cards (`w: 3` each on desktop, collapsing to `w: 6` on tablet and `w: 12` on mobile).
- **Primary Visuals (Row 1, `y: 0`):**
  - Left main chart: `w: 8` (e.g. Time Series Line chart).
  - Right secondary chart: `w: 4` (e.g. Category Breakdown Bar chart).
- **Secondary Visuals (Row 2, `y: 5`):**
  - Left chart: `w: 4` (e.g. Donut/Pie composition).
  - Right chart: `w: 8` (e.g. Correlation Scatter plot or 3D view).
- **Breakpoint Flow:**
  - `lg` ($\ge 1024\text{px}$): Full 12-column coordinate grid.
  - `md` ($768\text{px} - 1023\text{px}$): 2-column stacked layout (`w: 6` each).
  - `sm` ($< 768\text{px}$): Single-column vertical scroll (`w: 12` full width).

---

## 5. Storage Layout & Persistence

Dashboards persist under the session workspace on disk:
```
backend/storage/sessions/{session_id}/dashboards/{dashboard_id}/
├── dashboard.json          # Complete dashboard configuration document
└── snapshot.png            # Optional cached thumbnail preview for dashboard catalog
```

---

## 6. REST API Endpoints for Dashboard Management

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/v1/datasets/{id}/dashboards/auto-generate` | Synthesizes a new dashboard from dataset schema and profiling heuristics. |
| `GET` | `/api/v1/dashboards` | Lists all saved dashboards belonging to the active session. |
| `GET` | `/api/v1/dashboards/{id}` | Retrieves full dashboard configuration document. |
| `PUT` | `/api/v1/dashboards/{id}` | Updates dashboard configuration (title, cards, layout, filters). |
| `POST` | `/api/v1/dashboards/{id}/render-data` | High-throughput batch query returning filtered chart data for all cards on the dashboard in a single round-trip. |
| `DELETE` | `/api/v1/dashboards/{id}` | Deletes the dashboard document. |

