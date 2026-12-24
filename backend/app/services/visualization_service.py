import math
import uuid
from typing import Any, Dict, List, Optional, Set, Tuple

import duckdb
import numpy as np
import pandas as pd
from fastapi import HTTPException, status

from app.core.logging import logger
from app.models.schemas import (
    ChartConfigRequest,
    ChartDataResponse,
    ChartRecommendation,
    ChartRecommendationsResponse,
)
from app.services.file_service import FileService
from app.services.profiling_service import ProfilingService

# Modern, accessible, color-blind friendly qualitative color sequence
ACCESSIBLE_PALETTE = [
    "#6366f1",  # Indigo
    "#10b981",  # Emerald
    "#f59e0b",  # Amber
    "#f43f5e",  # Rose
    "#06b6d4",  # Cyan
    "#8b5cf6",  # Violet
    "#ec4899",  # Pink
    "#14b8a6",  # Teal
    "#eab308",  # Yellow
    "#64748b",  # Slate
]


def quote_identifier(identifier: str) -> str:
    """Escapes and double-quotes a column identifier for safe DuckDB SQL queries."""
    clean = str(identifier).replace('"', '""')
    return f'"{clean}"'


def safe_json_value(val: Any) -> Any:
    """Safely converts numpy/pandas scalar values to standard JSON primitives."""
    if val is None or pd.isna(val):
        return None
    if isinstance(val, (np.integer, int)):
        return int(val)
    if isinstance(val, (np.floating, float)):
        if math.isnan(val) or math.isinf(val):
            return None
        return round(float(val), 4)
    if isinstance(val, (pd.Timestamp, np.datetime64)):
        return str(val).split("T")[0]
    return str(val)


class VisualizationService:
    @classmethod
    def get_recommendations(
        cls, session_id: str, dataset_id: str
    ) -> ChartRecommendationsResponse:
        """
        Analyzes column types, cardinality, and statistical distributions
        to generate explainable, prioritized chart recommendations.
        """
        meta = FileService.get_dataset(session_id, dataset_id)
        if meta.row_count == 0 or meta.column_count == 0:
            return ChartRecommendationsResponse(dataset_id=dataset_id, recommendations=[])

        # Segregate columns by type
        numeric_cols: List[str] = []
        categorical_cols: List[str] = []
        datetime_cols: List[str] = []
        low_cardinality_cats: List[Tuple[str, int]] = []

        for col in meta.columns:
            c_name = col.name
            t = col.inferred_type.lower()
            if t in ["integer", "float"]:
                numeric_cols.append(c_name)
            elif t == "datetime":
                datetime_cols.append(c_name)
            else:
                categorical_cols.append(c_name)

        # Profile sample to inspect distinct counts if available
        try:
            profile = ProfilingService.get_profile(session_id, dataset_id)
            for c_prof in profile.columns:
                s_type = c_prof.semantic_type.lower()
                if s_type == "datetime" and c_prof.name not in datetime_cols:
                    datetime_cols.append(c_prof.name)
                    if c_prof.name in categorical_cols:
                        categorical_cols.remove(c_prof.name)
                elif s_type == "numeric" and c_prof.name not in numeric_cols:
                    numeric_cols.append(c_prof.name)
                    if c_prof.name in categorical_cols:
                        categorical_cols.remove(c_prof.name)

                if c_prof.distinct_count <= 8 and c_prof.non_null_count > 0:
                    low_cardinality_cats.append((c_prof.name, c_prof.distinct_count))
        except Exception:
            pass

        recs: List[ChartRecommendation] = []

        # 1. Temporal Line Chart (Date + Metric)
        if datetime_cols and numeric_cols:
            dt_col = datetime_cols[0]
            num_col = numeric_cols[0]
            recs.append(
                ChartRecommendation(
                    id=str(uuid.uuid4())[:8],
                    chart_type="line",
                    title=f"{num_col} Trend Over Time",
                    rationale=f"Visualizes chronological progression and temporal patterns of '{num_col}' across '{dt_col}'.",
                    x_column=dt_col,
                    y_column=num_col,
                    aggregation="avg",
                    badge_label="Temporal Trend",
                    score=0.96,
                )
            )

        # 2. Aggregated Bar Chart (Category + Metric)
        if (categorical_cols or low_cardinality_cats) and numeric_cols:
            cat_col = low_cardinality_cats[0][0] if low_cardinality_cats else categorical_cols[0]
            num_col = numeric_cols[0]
            recs.append(
                ChartRecommendation(
                    id=str(uuid.uuid4())[:8],
                    chart_type="bar",
                    title=f"Total {num_col} by {cat_col}",
                    rationale=f"Compares aggregated metric '{num_col}' across discrete segments of '{cat_col}'.",
                    x_column=cat_col,
                    y_column=num_col,
                    aggregation="sum",
                    badge_label="Categorical Breakdown",
                    score=0.93,
                )
            )

        # 3. Continuous Scatter Plot (Metric vs Metric)
        if len(numeric_cols) >= 2:
            recs.append(
                ChartRecommendation(
                    id=str(uuid.uuid4())[:8],
                    chart_type="scatter",
                    title=f"{numeric_cols[1]} vs. {numeric_cols[0]}",
                    rationale=f"Explores correlation, dispersion, and potential clusters between continuous metrics '{numeric_cols[0]}' and '{numeric_cols[1]}'.",
                    x_column=numeric_cols[0],
                    y_column=numeric_cols[1],
                    aggregation="none",
                    badge_label="Correlation",
                    score=0.90,
                )
            )

        # 4. Correlation Heatmap (Multi-Metric)
        if len(numeric_cols) >= 3:
            recs.append(
                ChartRecommendation(
                    id=str(uuid.uuid4())[:8],
                    chart_type="heatmap",
                    title="Multi-Variable Correlation Matrix",
                    rationale=f"Evaluates pairwise Pearson correlation coefficients across {len(numeric_cols)} continuous variables to detect co-movements.",
                    x_column=None,
                    y_column=None,
                    aggregation="none",
                    badge_label="Multi-Variable Matrix",
                    score=0.88,
                )
            )

        # 5. Numeric Distribution Histogram
        if numeric_cols:
            num_col = numeric_cols[0]
            recs.append(
                ChartRecommendation(
                    id=str(uuid.uuid4())[:8],
                    chart_type="histogram",
                    title=f"Distribution of {num_col}",
                    rationale=f"Displays data distribution, skewness, and frequency density for '{num_col}'.",
                    x_column=num_col,
                    y_column=None,
                    aggregation="none",
                    badge_label="Distribution",
                    score=0.85,
                )
            )

        # 6. Box Plot (Spread & Outlier Analysis)
        if numeric_cols:
            num_col = numeric_cols[0]
            cat_group = low_cardinality_cats[0][0] if low_cardinality_cats else (categorical_cols[0] if categorical_cols else None)
            recs.append(
                ChartRecommendation(
                    id=str(uuid.uuid4())[:8],
                    chart_type="box",
                    title=f"Spread & Outliers in {num_col}" + (f" by {cat_group}" if cat_group else ""),
                    rationale=f"Identifies median, interquartile range (IQR), and statistical outliers in '{num_col}'" + (f" segmented by '{cat_group}'." if cat_group else "."),
                    x_column=cat_group,
                    y_column=num_col,
                    aggregation="none",
                    badge_label="Outlier Detection",
                    score=0.83,
                )
            )

        # 7. Proportional Pie Chart (only when categories <= 6)
        if low_cardinality_cats:
            cat_col, count_k = low_cardinality_cats[0]
            if count_k <= 6:
                recs.append(
                    ChartRecommendation(
                        id=str(uuid.uuid4())[:8],
                        chart_type="pie",
                        title=f"{cat_col} Composition",
                        rationale=f"Illustrates proportional share across a small set of {count_k} distinct categories in '{cat_col}'.",
                        x_column=cat_col,
                        y_column=numeric_cols[0] if numeric_cols else None,
                        aggregation="sum" if numeric_cols else "count",
                        badge_label="Proportional Share",
                        score=0.80,
                    )
                )

        # Sort recommendations by score descending
        recs.sort(key=lambda r: r.score, reverse=True)
        return ChartRecommendationsResponse(dataset_id=dataset_id, recommendations=recs[:6])

    @classmethod
    def generate_chart_data(
        cls, session_id: str, dataset_id: str, config: ChartConfigRequest
    ) -> ChartDataResponse:
        """
        Executes safe, validated DuckDB queries against Parquet tables to generate
        ready-to-render Plotly series data with strict bounds on point counts.
        """
        meta = FileService.get_dataset(session_id, dataset_id)
        parquet_path = FileService.get_dataset_parquet_path(session_id, dataset_id)

        if not parquet_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Parquet data store for dataset '{dataset_id}' not found.",
            )

        if meta.row_count == 0:
            return ChartDataResponse(
                dataset_id=dataset_id,
                chart_type=config.chart_type,
                title=config.title or f"{config.chart_type.capitalize()} Chart",
                series=[],
                metadata={"total_points": 0, "message": "Dataset contains 0 rows."},
            )

        # Validate column names
        existing_cols = {c.name: c.inferred_type.lower() for c in meta.columns}

        def validate_column_exists(col_name: Optional[str], role: str):
            if col_name and col_name not in existing_cols:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Selected {role} column '{col_name}' does not exist in dataset.",
                )

        def is_numeric_type(col_name: Optional[str]) -> bool:
            if not col_name or col_name not in existing_cols:
                return False
            return existing_cols[col_name] in ["integer", "float"]

        validate_column_exists(config.x_column, "X-axis")
        validate_column_exists(config.y_column, "Y-axis")
        validate_column_exists(config.group_column, "Group")

        con = duckdb.connect(":memory:")
        escaped_parquet = str(parquet_path).replace("\\", "/")
        source_table = f"read_parquet('{escaped_parquet}')"

        chart_type = config.chart_type.lower()
        title = config.title or f"{chart_type.capitalize()} Chart"

        try:
            if chart_type == "bar":
                return cls._build_bar_chart(con, source_table, config, existing_cols, title, dataset_id)
            elif chart_type == "line":
                return cls._build_line_chart(con, source_table, config, existing_cols, title, dataset_id)
            elif chart_type == "scatter":
                return cls._build_scatter_chart(con, source_table, config, existing_cols, title, dataset_id)
            elif chart_type == "histogram":
                return cls._build_histogram_chart(con, source_table, config, existing_cols, title, dataset_id)
            elif chart_type == "box":
                return cls._build_box_chart(con, source_table, config, existing_cols, title, dataset_id)
            elif chart_type == "heatmap":
                return cls._build_heatmap_chart(con, source_table, config, existing_cols, title, dataset_id)
            elif chart_type == "pie":
                return cls._build_pie_chart(con, source_table, config, existing_cols, title, dataset_id)
            else:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Unsupported chart type '{config.chart_type}'. Supported types: bar, line, scatter, histogram, box, heatmap, pie.",
                )
        finally:
            con.close()

    @classmethod
    def _build_bar_chart(
        cls, con: duckdb.DuckDBPyConnection, table: str, config: ChartConfigRequest,
        col_types: Dict[str, str], title: str, dataset_id: str
    ) -> ChartDataResponse:
        if not config.x_column:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Bar chart requires an X-axis column.",
            )

        x_quoted = quote_identifier(config.x_column)
        agg = (config.aggregation or "none").lower()
        limit = min(config.limit or 50, 100)

        if agg == "none":
            if not config.y_column:
                # Default to frequency count if no Y column supplied
                agg = "count"
            else:
                y_quoted = quote_identifier(config.y_column)
                query = f"""
                    SELECT {x_quoted} AS x, {y_quoted} AS y
                    FROM {table}
                    WHERE {x_quoted} IS NOT NULL AND {y_quoted} IS NOT NULL
                    LIMIT {limit}
                """
                df = con.execute(query).df()
                x_vals = [safe_json_value(v) for v in df["x"]]
                y_vals = [safe_json_value(v) for v in df["y"]]
                return ChartDataResponse(
                    dataset_id=dataset_id,
                    chart_type="bar",
                    title=title,
                    x_label=config.x_column,
                    y_label=config.y_column,
                    series=[{
                        "type": "bar",
                        "name": config.y_column,
                        "x": x_vals,
                        "y": y_vals,
                        "marker": {"color": ACCESSIBLE_PALETTE[0]},
                    }],
                    metadata={"points_returned": len(x_vals), "aggregation": "none"},
                )

        # Aggregated Bar Chart
        if agg == "count" and not config.y_column:
            agg_expr = "COUNT(*)"
            y_label = "Count"
        else:
            if not config.y_column:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Y-axis column is required when using '{agg}' aggregation.",
                )
            if col_types.get(config.y_column) not in ["integer", "float"]:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Y-axis column '{config.y_column}' must be numeric for '{agg}' aggregation.",
                )
            y_quoted = quote_identifier(config.y_column)
            agg_map = {
                "sum": f"SUM({y_quoted})",
                "avg": f"AVG({y_quoted})",
                "min": f"MIN({y_quoted})",
                "max": f"MAX({y_quoted})",
                "count": f"COUNT({y_quoted})",
                "median": f"MEDIAN({y_quoted})",
            }
            agg_expr = agg_map.get(agg, f"SUM({y_quoted})")
            y_label = f"{agg.capitalize()} of {config.y_column}"

        order_dir = "ASC" if config.sort_order == "asc" else "DESC"
        query = f"""
            SELECT {x_quoted} AS x, {agg_expr} AS y
            FROM {table}
            WHERE {x_quoted} IS NOT NULL
            GROUP BY {x_quoted}
            ORDER BY y {order_dir}
            LIMIT {limit}
        """
        df = con.execute(query).df()
        x_vals = [safe_json_value(v) for v in df["x"]]
        y_vals = [safe_json_value(v) for v in df["y"]]

        return ChartDataResponse(
            dataset_id=dataset_id,
            chart_type="bar",
            title=title,
            x_label=config.x_column,
            y_label=y_label,
            series=[{
                "type": "bar",
                "name": y_label,
                "x": x_vals,
                "y": y_vals,
                "marker": {"color": ACCESSIBLE_PALETTE[0]},
            }],
            metadata={"points_returned": len(x_vals), "aggregation": agg, "limit": limit},
        )

    @classmethod
    def _build_line_chart(
        cls, con: duckdb.DuckDBPyConnection, table: str, config: ChartConfigRequest,
        col_types: Dict[str, str], title: str, dataset_id: str
    ) -> ChartDataResponse:
        if not config.x_column or not config.y_column:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Line chart requires both X-axis and Y-axis columns.",
            )

        if col_types.get(config.y_column) not in ["integer", "float"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Line chart Y-axis column '{config.y_column}' must be numeric.",
            )

        x_quoted = quote_identifier(config.x_column)
        y_quoted = quote_identifier(config.y_column)
        limit = min(config.limit or 2000, 5000)
        agg = (config.aggregation or "none").lower()

        # Multi-series line chart grouped by category
        if config.group_column:
            grp_quoted = quote_identifier(config.group_column)
            # Find top 8 groups
            top_groups_query = f"""
                SELECT {grp_quoted} AS grp, COUNT(*) AS cnt
                FROM {table}
                WHERE {grp_quoted} IS NOT NULL
                GROUP BY {grp_quoted}
                ORDER BY cnt DESC
                LIMIT 8
            """
            top_groups = [r[0] for r in con.execute(top_groups_query).fetchall()]

            series_list = []
            for idx, grp in enumerate(top_groups):
                escaped_grp = str(grp).replace("'", "''")
                if agg in ["sum", "avg", "min", "max", "count"]:
                    agg_expr = f"{agg.upper()}({y_quoted})"
                    query = f"""
                        SELECT {x_quoted} AS x, {agg_expr} AS y
                        FROM {table}
                        WHERE {grp_quoted} = '{escaped_grp}' AND {x_quoted} IS NOT NULL
                        GROUP BY {x_quoted}
                        ORDER BY x ASC
                        LIMIT {limit}
                    """
                else:
                    query = f"""
                        SELECT {x_quoted} AS x, {y_quoted} AS y
                        FROM {table}
                        WHERE {grp_quoted} = '{escaped_grp}' AND {x_quoted} IS NOT NULL AND {y_quoted} IS NOT NULL
                        ORDER BY x ASC
                        LIMIT {limit}
                    """
                df = con.execute(query).df()
                x_vals = [safe_json_value(v) for v in df["x"]]
                y_vals = [safe_json_value(v) for v in df["y"]]
                color = ACCESSIBLE_PALETTE[idx % len(ACCESSIBLE_PALETTE)]
                series_list.append({
                    "type": "scatter",
                    "mode": "lines+markers",
                    "name": str(grp),
                    "x": x_vals,
                    "y": y_vals,
                    "line": {"color": color, "width": 2},
                    "marker": {"size": 4},
                })

            return ChartDataResponse(
                dataset_id=dataset_id,
                chart_type="line",
                title=title,
                x_label=config.x_column,
                y_label=config.y_column,
                series=series_list,
                metadata={"groups_count": len(series_list)},
            )

        # Single series line chart
        if agg in ["sum", "avg", "min", "max", "count"]:
            agg_expr = f"{agg.upper()}({y_quoted})"
            query = f"""
                SELECT {x_quoted} AS x, {agg_expr} AS y
                FROM {table}
                WHERE {x_quoted} IS NOT NULL
                GROUP BY {x_quoted}
                ORDER BY x ASC
                LIMIT {limit}
            """
        else:
            query = f"""
                SELECT {x_quoted} AS x, {y_quoted} AS y
                FROM {table}
                WHERE {x_quoted} IS NOT NULL AND {y_quoted} IS NOT NULL
                ORDER BY x ASC
                LIMIT {limit}
            """

        df = con.execute(query).df()
        x_vals = [safe_json_value(v) for v in df["x"]]
        y_vals = [safe_json_value(v) for v in df["y"]]

        return ChartDataResponse(
            dataset_id=dataset_id,
            chart_type="line",
            title=title,
            x_label=config.x_column,
            y_label=config.y_column,
            series=[{
                "type": "scatter",
                "mode": "lines+markers",
                "name": config.y_column,
                "x": x_vals,
                "y": y_vals,
                "line": {"color": ACCESSIBLE_PALETTE[0], "width": 2.5},
                "marker": {"size": 5},
            }],
            metadata={"points_returned": len(x_vals), "aggregation": agg},
        )

    @classmethod
    def _build_scatter_chart(
        cls, con: duckdb.DuckDBPyConnection, table: str, config: ChartConfigRequest,
        col_types: Dict[str, str], title: str, dataset_id: str
    ) -> ChartDataResponse:
        if not config.x_column or not config.y_column:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Scatter plot requires both X-axis and Y-axis columns.",
            )

        if col_types.get(config.x_column) not in ["integer", "float"] or col_types.get(config.y_column) not in ["integer", "float"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Scatter plot requires numeric columns for both X-axis and Y-axis.",
            )

        x_quoted = quote_identifier(config.x_column)
        y_quoted = quote_identifier(config.y_column)
        limit = min(config.limit or 5000, 10000)

        query = f"""
            SELECT {x_quoted} AS x, {y_quoted} AS y
            FROM {table}
            WHERE {x_quoted} IS NOT NULL AND {y_quoted} IS NOT NULL
            LIMIT {limit}
        """
        df = con.execute(query).df()
        x_vals = [safe_json_value(v) for v in df["x"]]
        y_vals = [safe_json_value(v) for v in df["y"]]

        return ChartDataResponse(
            dataset_id=dataset_id,
            chart_type="scatter",
            title=title,
            x_label=config.x_column,
            y_label=config.y_column,
            series=[{
                "type": "scatter",
                "mode": "markers",
                "name": f"{config.y_column} vs {config.x_column}",
                "x": x_vals,
                "y": y_vals,
                "marker": {
                    "size": 7,
                    "color": ACCESSIBLE_PALETTE[0],
                    "opacity": 0.7,
                    "line": {"width": 1, "color": "#4f46e5"},
                },
            }],
            metadata={"points_returned": len(x_vals), "limit": limit},
        )

    @classmethod
    def _build_histogram_chart(
        cls, con: duckdb.DuckDBPyConnection, table: str, config: ChartConfigRequest,
        col_types: Dict[str, str], title: str, dataset_id: str
    ) -> ChartDataResponse:
        if not config.x_column:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Histogram requires an X-axis column.",
            )

        if col_types.get(config.x_column) not in ["integer", "float"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Histogram X-axis column '{config.x_column}' must be numeric.",
            )

        x_quoted = quote_identifier(config.x_column)
        limit = min(config.limit or 10000, 50000)
        bins_count = config.bins or 20

        query = f"""
            SELECT {x_quoted} AS x
            FROM {table}
            WHERE {x_quoted} IS NOT NULL
            LIMIT {limit}
        """
        df = con.execute(query).df()
        x_vals = [safe_json_value(v) for v in df["x"]]

        return ChartDataResponse(
            dataset_id=dataset_id,
            chart_type="histogram",
            title=title,
            x_label=config.x_column,
            y_label="Frequency Count",
            series=[{
                "type": "histogram",
                "name": config.x_column,
                "x": x_vals,
                "nbinsx": bins_count,
                "marker": {
                    "color": ACCESSIBLE_PALETTE[0],
                    "line": {"color": "#ffffff", "width": 1},
                },
            }],
            metadata={"points_returned": len(x_vals), "bins": bins_count},
        )

    @classmethod
    def _build_box_chart(
        cls, con: duckdb.DuckDBPyConnection, table: str, config: ChartConfigRequest,
        col_types: Dict[str, str], title: str, dataset_id: str
    ) -> ChartDataResponse:
        if not config.y_column:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Box plot requires a numeric Y-axis column.",
            )

        if col_types.get(config.y_column) not in ["integer", "float"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Box plot Y-axis column '{config.y_column}' must be numeric.",
            )

        y_quoted = quote_identifier(config.y_column)
        limit = min(config.limit or 5000, 10000)

        # If segmented by X-axis category
        if config.x_column:
            x_quoted = quote_identifier(config.x_column)
            # Find top 12 groups
            top_groups_query = f"""
                SELECT {x_quoted} AS grp, COUNT(*) AS cnt
                FROM {table}
                WHERE {x_quoted} IS NOT NULL
                GROUP BY {x_quoted}
                ORDER BY cnt DESC
                LIMIT 12
            """
            top_groups = [r[0] for r in con.execute(top_groups_query).fetchall()]

            series_list = []
            for idx, grp in enumerate(top_groups):
                escaped_grp = str(grp).replace("'", "''")
                query = f"""
                    SELECT {y_quoted} AS y
                    FROM {table}
                    WHERE {x_quoted} = '{escaped_grp}' AND {y_quoted} IS NOT NULL
                    LIMIT {limit}
                """
                df = con.execute(query).df()
                y_vals = [safe_json_value(v) for v in df["y"]]
                color = ACCESSIBLE_PALETTE[idx % len(ACCESSIBLE_PALETTE)]
                series_list.append({
                    "type": "box",
                    "name": str(grp),
                    "y": y_vals,
                    "marker": {"color": color},
                    "boxpoints": "outliers",
                })

            return ChartDataResponse(
                dataset_id=dataset_id,
                chart_type="box",
                title=title,
                x_label=config.x_column,
                y_label=config.y_column,
                series=series_list,
                metadata={"groups_count": len(series_list)},
            )

        # Single box plot
        query = f"""
            SELECT {y_quoted} AS y
            FROM {table}
            WHERE {y_quoted} IS NOT NULL
            LIMIT {limit}
        """
        df = con.execute(query).df()
        y_vals = [safe_json_value(v) for v in df["y"]]

        return ChartDataResponse(
            dataset_id=dataset_id,
            chart_type="box",
            title=title,
            x_label=None,
            y_label=config.y_column,
            series=[{
                "type": "box",
                "name": config.y_column,
                "y": y_vals,
                "marker": {"color": ACCESSIBLE_PALETTE[0]},
                "boxpoints": "outliers",
            }],
            metadata={"points_returned": len(y_vals)},
        )

    @classmethod
    def _build_heatmap_chart(
        cls, con: duckdb.DuckDBPyConnection, table: str, config: ChartConfigRequest,
        col_types: Dict[str, str], title: str, dataset_id: str
    ) -> ChartDataResponse:
        # Determine numeric columns for correlation matrix
        if config.selected_columns:
            target_cols = [c for c in config.selected_columns if col_types.get(c) in ["integer", "float"]]
        else:
            target_cols = [c for c, t in col_types.items() if t in ["integer", "float"]]

        if len(target_cols) < 2:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Correlation heatmap requires at least 2 numeric columns in the dataset.",
            )

        # Cap at top 20 numeric columns
        target_cols = target_cols[:20]
        select_clause = ", ".join([f"{quote_identifier(c)} AS {quote_identifier(c)}" for c in target_cols])
        query = f"SELECT {select_clause} FROM {table} LIMIT 10000"
        df = con.execute(query).df()

        corr_matrix = df.corr(method="pearson")
        z_vals: List[List[Optional[float]]] = []
        for row in corr_matrix.values:
            row_vals = []
            for v in row:
                if pd.isna(v) or math.isnan(v) or math.isinf(v):
                    row_vals.append(0.0)
                else:
                    row_vals.append(round(float(v), 4))
            z_vals.append(row_vals)

        return ChartDataResponse(
            dataset_id=dataset_id,
            chart_type="heatmap",
            title=title,
            x_label=None,
            y_label=None,
            series=[{
                "type": "heatmap",
                "z": z_vals,
                "x": target_cols,
                "y": target_cols,
                "colorscale": "RdBu",
                "zmin": -1.0,
                "zmax": 1.0,
                "colorbar": {"title": "Correlation (r)"},
                "hoverongaps": False,
            }],
            metadata={"matrix_size": f"{len(target_cols)}x{len(target_cols)}", "columns": target_cols},
        )

    @classmethod
    def _build_pie_chart(
        cls, con: duckdb.DuckDBPyConnection, table: str, config: ChartConfigRequest,
        col_types: Dict[str, str], title: str, dataset_id: str
    ) -> ChartDataResponse:
        if not config.x_column:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Pie chart requires a category column on the X-axis.",
            )

        x_quoted = quote_identifier(config.x_column)

        # Check distinct count for readability rule
        distinct_check = con.execute(
            f"SELECT COUNT(DISTINCT {x_quoted}) FROM {table} WHERE {x_quoted} IS NOT NULL"
        ).fetchone()
        distinct_count = distinct_check[0] if distinct_check else 0

        # CRITICAL ACCEPTANCE REQUIREMENT: Pie chart only when readable (<= 10 categories)
        if distinct_count > 10:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Pie charts are not recommended for columns with more than 10 categories "
                    f"(found {distinct_count} categories in '{config.x_column}') as they become cluttered and unreadable. "
                    f"Please select a Bar chart instead for clear visual comparison."
                ),
            )

        agg = (config.aggregation or "count").lower()

        if agg == "count" or not config.y_column:
            agg_expr = "COUNT(*)"
            y_label = "Count"
        else:
            if col_types.get(config.y_column) not in ["integer", "float"]:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Pie chart value column '{config.y_column}' must be numeric for '{agg}' aggregation.",
                )
            y_quoted = quote_identifier(config.y_column)
            agg_map = {
                "sum": f"SUM({y_quoted})",
                "avg": f"AVG({y_quoted})",
                "min": f"MIN({y_quoted})",
                "max": f"MAX({y_quoted})",
            }
            agg_expr = agg_map.get(agg, f"SUM({y_quoted})")
            y_label = f"{agg.capitalize()} of {config.y_column}"

        query = f"""
            SELECT {x_quoted} AS label, {agg_expr} AS val
            FROM {table}
            WHERE {x_quoted} IS NOT NULL
            GROUP BY {x_quoted}
            ORDER BY val DESC
            LIMIT 10
        """
        df = con.execute(query).df()
        labels = [str(safe_json_value(v)) for v in df["label"]]
        values = [safe_json_value(v) for v in df["val"]]

        return ChartDataResponse(
            dataset_id=dataset_id,
            chart_type="pie",
            title=title,
            x_label=config.x_column,
            y_label=y_label,
            series=[{
                "type": "pie",
                "labels": labels,
                "values": values,
                "hole": 0.4,  # Donut style for modern aesthetics
                "marker": {"colors": ACCESSIBLE_PALETTE[:len(labels)]},
                "textinfo": "label+percent",
                "hoverinfo": "label+value+percent",
            }],
            metadata={"categories_count": len(labels), "aggregation": agg},
        )
