import json
import math
import re
import secrets
import shutil
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import duckdb
import numpy as np
import pandas as pd
from fastapi import HTTPException, status

from app.core.security import get_session_dir
from app.core.logging import logger
from app.models.schemas import (
    ChartConfigRequest,
    ChartDataResponse,
    DashboardChartSpec,
    DashboardConfig,
    DashboardRenderDataResponse,
    DashboardShareResponse,
    FilterDefinition,
    GridPosition,
    KPIComparison,
    KPIDefinition,
    SharedDashboardView,
)
from app.services.file_service import FileService
from app.services.profiling_service import ProfilingService
from app.services.visualization_service import VisualizationService


def format_number_compact(val: float, fmt: str = "number", prefix: Optional[str] = None, suffix: Optional[str] = None) -> str:
    """Formats numeric values into human-readable compact strings like $1.42M, 45.2%, 1,250."""
    if val is None or math.isnan(val) or math.isinf(val):
        return "—"
    
    p = prefix or ""
    s = suffix or ""
    abs_v = abs(val)

    if fmt == "currency" and not p:
        p = "$"
    if fmt == "percentage" and not s:
        s = "%"

    if abs_v >= 1_000_000_000:
        return f"{p}{val / 1_000_000_000:.2f}B{s}"
    elif abs_v >= 1_000_000:
        return f"{p}{val / 1_000_000:.2f}M{s}"
    elif abs_v >= 10_000:
        return f"{p}{val / 1_000:.1f}k{s}"
    elif abs_v >= 1_000:
        return f"{p}{val:,.0f}{s}"
    elif isinstance(val, int) or val.is_integer():
        return f"{p}{int(val)}{s}"
    else:
        return f"{p}{val:.2f}{s}"


class DashboardService:
    @classmethod
    def get_dashboards_dir(cls, session_id: str) -> Path:
        """Returns the isolated dashboards directory for a session."""
        session_dir = get_session_dir(session_id)
        dash_dir = session_dir / "dashboards"
        dash_dir.mkdir(parents=True, exist_ok=True)
        return dash_dir

    @classmethod
    def get_dashboard_dir(cls, session_id: str, dashboard_id: str) -> Path:
        """Resolves and validates a specific dashboard directory within session sandbox."""
        base_dir = cls.get_dashboards_dir(session_id)
        dashboard_dir = (base_dir / dashboard_id).resolve()
        if not dashboard_dir.is_relative_to(base_dir):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Path traversal violation: dashboard directory escapes session sandbox.",
            )
        dashboard_dir.mkdir(parents=True, exist_ok=True)
        return dashboard_dir

    @classmethod
    def list_dashboards(cls, session_id: str) -> List[DashboardConfig]:
        """Lists all dashboards belonging to the active transient session."""
        base_dir = cls.get_dashboards_dir(session_id)
        dashboards: List[DashboardConfig] = []
        if not base_dir.exists():
            return dashboards

        for child in base_dir.iterdir():
            if child.is_dir():
                conf_file = child / "dashboard.json"
                if conf_file.exists():
                    try:
                        with open(conf_file, "r", encoding="utf-8") as f:
                            data = json.load(f)
                            dashboards.append(DashboardConfig(**data))
                    except Exception as e:
                        logger.warning(f"Failed to read dashboard config from {conf_file}: {e}")

        # Sort newest first
        dashboards.sort(key=lambda d: d.created_at, reverse=True)
        return dashboards

    @classmethod
    def generate_slug(cls, session_id: str, title: str, exclude_dashboard_id: Optional[str] = None) -> str:
        """
        Generates a clean, readable, collision-free slug from dashboard title.
        Example: 'Sales Performance' -> 'sales-performance'
        Handles duplicates safely by appending numeric suffix (-2, -3, etc.).
        """
        slug_base = re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')
        if not slug_base:
            slug_base = "dashboard"

        dashboards = cls.list_dashboards(session_id)
        existing_slugs = {
            d.slug for d in dashboards
            if d.slug and (exclude_dashboard_id is None or d.id != exclude_dashboard_id)
        }

        candidate = slug_base
        counter = 2
        while candidate in existing_slugs:
            candidate = f"{slug_base}-{counter}"
            counter += 1
        return candidate

    @classmethod
    def get_dashboard(cls, session_id: str, dashboard_id: str) -> DashboardConfig:
        """Retrieves a specific dashboard configuration by ID or slug."""
        base_dir = cls.get_dashboards_dir(session_id)
        # 1. Direct folder lookup by ID
        dash_dir = base_dir / dashboard_id
        conf_file = dash_dir / "dashboard.json"
        if conf_file.exists():
            try:
                with open(conf_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    return DashboardConfig(**data)
            except Exception as e:
                logger.error(f"Failed to parse dashboard JSON for {dashboard_id}: {e}")
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=f"Failed to load dashboard configuration: {str(e)}",
                )

        # 2. Slug-based lookup across session dashboards
        for d in cls.list_dashboards(session_id):
            if d.slug == dashboard_id or d.id == dashboard_id:
                return d

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dashboard '{dashboard_id}' not found.",
        )

    @classmethod
    def save_dashboard(cls, session_id: str, config: DashboardConfig) -> DashboardConfig:
        """Persists dashboard configuration to session storage."""
        if not config.slug:
            config.slug = cls.generate_slug(session_id, config.title, exclude_dashboard_id=config.id)
        dash_dir = cls.get_dashboard_dir(session_id, config.id)
        conf_file = dash_dir / "dashboard.json"
        with open(conf_file, "w", encoding="utf-8") as f:
            f.write(config.model_dump_json(indent=2))
        return config

    @classmethod
    def delete_dashboard(cls, session_id: str, dashboard_id: str) -> bool:
        """Deletes a dashboard directory from session storage and revokes any active public share token."""
        try:
            target = cls.get_dashboard(session_id, dashboard_id)
            if target.share_token:
                token_file = cls.get_shared_tokens_dir() / f"{target.share_token}.json"
                if token_file.exists():
                    try:
                        token_file.unlink()
                    except Exception:
                        pass
            real_id = target.id
        except HTTPException:
            real_id = dashboard_id

        dash_dir = cls.get_dashboard_dir(session_id, real_id)
        if dash_dir.exists():
            shutil.rmtree(dash_dir, ignore_errors=True)
            return True
        return False

    @classmethod
    def get_shared_tokens_dir(cls) -> Path:
        """Directory for persistent public share token records."""
        from app.core.config import settings
        p = Path(settings.STORAGE_DIR) / "shared_tokens"
        p.mkdir(parents=True, exist_ok=True)
        return p

    @classmethod
    def create_or_get_share_token(cls, session_id: str, dashboard_id: str) -> DashboardShareResponse:
        """Generates or retrieves an active cryptographic share token for public viewing."""
        dashboard = cls.get_dashboard(session_id, dashboard_id)
        tokens_dir = cls.get_shared_tokens_dir()

        if dashboard.is_shared and dashboard.share_token:
            token_path = tokens_dir / f"{dashboard.share_token}.json"
            if token_path.exists():
                try:
                    with open(token_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    if data.get("is_active"):
                        return DashboardShareResponse(
                            share_token=dashboard.share_token,
                            share_url=f"/d/shared/{dashboard.share_token}",
                            is_active=True,
                            created_at=data.get("created_at", dashboard.created_at),
                            dashboard_id=dashboard.id,
                            dashboard_title=dashboard.title,
                        )
                except Exception:
                    pass

        # Generate new 32-char cryptographic token
        token = secrets.token_hex(16)
        now_iso = datetime.utcnow().isoformat()
        token_data = {
            "share_token": token,
            "session_id": session_id,
            "dashboard_id": dashboard.id,
            "created_at": now_iso,
            "is_active": True,
        }
        with open(tokens_dir / f"{token}.json", "w", encoding="utf-8") as f:
            json.dump(token_data, f, indent=2)

        dashboard.is_shared = True
        dashboard.share_token = token
        dashboard.updated_at = now_iso
        cls.save_dashboard(session_id, dashboard)

        return DashboardShareResponse(
            share_token=token,
            share_url=f"/d/shared/{token}",
            is_active=True,
            created_at=now_iso,
            dashboard_id=dashboard.id,
            dashboard_title=dashboard.title,
        )

    @classmethod
    def revoke_share_token(cls, session_id: str, dashboard_id: str) -> bool:
        """Revokes public sharing permissions immediately."""
        dashboard = cls.get_dashboard(session_id, dashboard_id)
        if dashboard.share_token:
            token_path = cls.get_shared_tokens_dir() / f"{dashboard.share_token}.json"
            if token_path.exists():
                try:
                    with open(token_path, "w", encoding="utf-8") as f:
                        json.dump({"share_token": dashboard.share_token, "is_active": False}, f)
                except Exception:
                    pass
        dashboard.is_shared = False
        dashboard.share_token = None
        dashboard.updated_at = datetime.utcnow().isoformat()
        cls.save_dashboard(session_id, dashboard)
        return True

    @classmethod
    def get_shared_dashboard(cls, share_token: str) -> SharedDashboardView:
        """Public read-only inspection of shared dashboard without requiring session credentials."""
        token_path = cls.get_shared_tokens_dir() / f"{share_token}.json"
        if not token_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Shared dashboard not found or access revoked.",
            )
        try:
            with open(token_path, "r", encoding="utf-8") as f:
                token_data = json.load(f)
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Invalid share token record.",
            )

        if not token_data.get("is_active"):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Shared dashboard access has been revoked.",
            )

        dashboard = cls.get_dashboard(token_data["session_id"], token_data["dashboard_id"])
        if not dashboard.is_shared or dashboard.share_token != share_token:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Shared dashboard access has been revoked.",
            )

        parquet_path = FileService.get_dataset_parquet_path(token_data["session_id"], dashboard.dataset_id, use_cleaned=dashboard.use_cleaned_data)
        total_rows = 0
        if parquet_path.exists():
            con = duckdb.connect(":memory:")
            escaped = str(parquet_path).replace("\\", "/")
            total_rows = con.execute(f"SELECT COUNT(*) FROM read_parquet('{escaped}')").fetchone()[0]
            con.close()

        return SharedDashboardView(
            dashboard_id=dashboard.id,
            title=dashboard.title,
            description=dashboard.description,
            created_at=dashboard.created_at,
            updated_at=dashboard.updated_at,
            kpis=dashboard.kpis,
            charts=dashboard.charts,
            is_shared=True,
            total_rows=total_rows,
        )

    @classmethod
    def render_shared_dashboard_data(cls, share_token: str, filters: Optional[List[FilterDefinition]] = None) -> DashboardRenderDataResponse:
        """Public execution of batch rendering for cross-filtering on shared dashboard."""
        token_path = cls.get_shared_tokens_dir() / f"{share_token}.json"
        if not token_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Shared dashboard not found or access revoked.",
            )
        try:
            with open(token_path, "r", encoding="utf-8") as f:
                token_data = json.load(f)
        except Exception:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invalid share token.")

        if not token_data.get("is_active"):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shared dashboard access has been revoked.")

        return cls.render_dashboard_data(
            session_id=token_data["session_id"],
            dashboard_id=token_data["dashboard_id"],
            filters=filters,
        )

    @classmethod
    def get_shared_filter_options(cls, share_token: str):
        """Public retrieval of filter options for shared dashboard."""
        from app.services.chartboard_service import ChartboardService
        token_path = cls.get_shared_tokens_dir() / f"{share_token}.json"
        if not token_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Shared dashboard not found or access revoked.",
            )
        try:
            with open(token_path, "r", encoding="utf-8") as f:
                token_data = json.load(f)
        except Exception:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invalid share token.")

        if not token_data.get("is_active"):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shared dashboard access has been revoked.")

        return ChartboardService.get_filter_options(
            session_id=token_data["session_id"],
            dashboard_id=token_data["dashboard_id"],
        )

    @classmethod
    def generate_dashboard(
        cls,
        session_id: str,
        dataset_id: str,
        title: Optional[str] = None,
        use_cleaned: Optional[bool] = None,
    ) -> DashboardConfig:
        """
        Synthesizes an executive-grade, dataset-driven dashboard by inspecting actual column
        types, distributions, cardinalities, and statistical relationships.
        Never guesses business metrics without data grounding.
        """
        meta = FileService.get_dataset(session_id, dataset_id)
        parquet_path = FileService.get_dataset_parquet_path(session_id, dataset_id, use_cleaned=use_cleaned)
        active_version = "cleaned" if parquet_path.name == "data_cleaned.parquet" else "raw"

        # Load profiling summary for cardinality & distribution insights
        profile = ProfilingService.get_profile(session_id, dataset_id)

        # Connect to DuckDB
        con = duckdb.connect(":memory:")
        escaped_parquet = str(parquet_path).replace("\\", "/")
        source_table = f"read_parquet('{escaped_parquet}')"

        # Categorize columns based on grounded data types and cardinalities
        numeric_cols: List[str] = []
        datetime_cols: List[str] = []
        categorical_cols: List[str] = []
        id_cols: List[str] = []

        for col in meta.columns:
            c_name = col.name
            c_type = col.inferred_type.lower()

            if c_type in ("integer", "float"):
                # Check if it might be an ID column (pure integers with unique count == total rows or 'id' in name)
                c_lower = c_name.lower()
                if ("id" in c_lower or "code" in c_lower or "key" in c_lower) and col.null_count == 0:
                    id_cols.append(c_name)
                else:
                    numeric_cols.append(c_name)
            elif c_type == "datetime":
                datetime_cols.append(c_name)
            elif c_type in ("string", "boolean"):
                c_lower = c_name.lower()
                if "id" in c_lower or "uuid" in c_lower or "key" in c_lower:
                    id_cols.append(c_name)
                else:
                    # Check if it looks like a date column stored as string
                    if any(term in c_lower for term in ("date", "time", "timestamp", "year", "month", "day", "created", "joined")):
                        try:
                            sample_check = con.execute(f"SELECT try_cast(\"{c_name}\" AS DATE) FROM {source_table} WHERE \"{c_name}\" IS NOT NULL LIMIT 5").fetchall()
                            if sample_check and all(r[0] is not None for r in sample_check):
                                datetime_cols.append(c_name)
                                continue
                        except Exception:
                            pass
                    categorical_cols.append(c_name)

        # -------------------------------------------------------------
        # 1. Candidate KPI Metric Selection & Computation
        # -------------------------------------------------------------
        kpis: List[KPIDefinition] = []
        used_kpi_cols: Set[str] = set()

        def compute_aggregation(agg: str, col_name: str) -> float:
            clean_col = f'"{col_name}"'
            if agg == "sum":
                query = f"SELECT COALESCE(SUM({clean_col}), 0) FROM {source_table}"
            elif agg == "avg":
                query = f"SELECT COALESCE(AVG({clean_col}), 0) FROM {source_table}"
            elif agg == "count_distinct":
                query = f"SELECT COUNT(DISTINCT {clean_col}) FROM {source_table}"
            elif agg == "median":
                query = f"SELECT COALESCE(MEDIAN({clean_col}), 0) FROM {source_table}"
            elif agg == "max":
                query = f"SELECT COALESCE(MAX({clean_col}), 0) FROM {source_table}"
            else:
                query = f"SELECT COUNT(*) FROM {source_table}"
            res = con.execute(query).fetchone()
            return float(res[0]) if res and res[0] is not None else 0.0

        def compute_period_comparison(agg: str, metric_col: str, date_col: str) -> Optional[KPIComparison]:
            try:
                # Find min and max dates
                min_max_q = f"SELECT MIN(try_cast(\"{date_col}\" AS TIMESTAMP)), MAX(try_cast(\"{date_col}\" AS TIMESTAMP)) FROM {source_table} WHERE \"{date_col}\" IS NOT NULL"
                min_date, max_date = con.execute(min_max_q).fetchone()
                if not min_date or not max_date or min_date == max_date:
                    return None
                
                # Split at midpoint
                midpoint = min_date + (max_date - min_date) / 2
                mid_str = str(midpoint).split(".")[0]

                clean_metric = f'"{metric_col}"'
                agg_func = "SUM" if agg == "sum" else "AVG" if agg == "avg" else "COUNT"

                q_prev = f"SELECT COALESCE({agg_func}({clean_metric}), 0) FROM {source_table} WHERE try_cast(\"{date_col}\" AS TIMESTAMP) < '{mid_str}'"
                q_curr = f"SELECT COALESCE({agg_func}({clean_metric}), 0) FROM {source_table} WHERE try_cast(\"{date_col}\" AS TIMESTAMP) >= '{mid_str}'"

                prev_val = float(con.execute(q_prev).fetchone()[0] or 0.0)
                curr_val = float(con.execute(q_curr).fetchone()[0] or 0.0)

                if prev_val > 0:
                    pct_change = round(((curr_val - prev_val) / prev_val) * 100.0, 1)
                    is_pos = pct_change >= 0
                else:
                    pct_change = None
                    is_pos = None

                return KPIComparison(
                    period_column=date_col,
                    current_value=curr_val,
                    previous_value=prev_val,
                    percentage_change=pct_change,
                    is_positive=is_pos,
                )
            except Exception as e:
                logger.debug(f"Could not compute period comparison for {metric_col}: {e}")
                return None

        # A. Priority: Currency / Volume keywords in numeric columns
        currency_keywords = ("sales", "revenue", "profit", "margin", "amount", "spend", "cost", "total", "budget", "price", "val", "balance")
        rate_keywords = ("rate", "score", "ratio", "pct", "percent", "percentage", "discount", "rating")

        for col_name in numeric_cols:
            if len(kpis) >= 4:
                break
            c_low = col_name.lower()
            if any(k in c_low for k in currency_keywords):
                val = compute_aggregation("sum", col_name)
                comp = compute_period_comparison("sum", col_name, datetime_cols[0]) if datetime_cols else None
                label = f"Total {col_name.replace('_', ' ').title()}"
                kpis.append(
                    KPIDefinition(
                        id=f"kpi_{len(kpis)+1}",
                        label=label,
                        metric_column=col_name,
                        aggregation="sum",
                        format="currency",
                        prefix="$",
                        value=val,
                        formatted_value=format_number_compact(val, "currency", prefix="$"),
                        comparison=comp,
                    )
                )
                used_kpi_cols.add(col_name)

        # B. Priority: Rates / Averages
        for col_name in numeric_cols:
            if len(kpis) >= 4:
                break
            if col_name in used_kpi_cols:
                continue
            c_low = col_name.lower()
            if any(k in c_low for k in rate_keywords):
                val = compute_aggregation("avg", col_name)
                comp = compute_period_comparison("avg", col_name, datetime_cols[0]) if datetime_cols else None
                label = f"Avg {col_name.replace('_', ' ').title()}"
                kpis.append(
                    KPIDefinition(
                        id=f"kpi_{len(kpis)+1}",
                        label=label,
                        metric_column=col_name,
                        aggregation="avg",
                        format="number",
                        precision=2,
                        value=val,
                        formatted_value=format_number_compact(val, "number"),
                        comparison=comp,
                    )
                )
                used_kpi_cols.add(col_name)

        # C. Priority: Entity Volume (distinct counts)
        for col_name in (id_cols + categorical_cols):
            if len(kpis) >= 4:
                break
            c_low = col_name.lower()
            if any(term in c_low for term in ("id", "user", "customer", "client", "order", "product", "account", "transaction", "item")):
                val = compute_aggregation("count_distinct", col_name)
                label = f"Unique {col_name.replace('_', ' ').replace('id', '').strip().title() or 'Entities'}"
                kpis.append(
                    KPIDefinition(
                        id=f"kpi_{len(kpis)+1}",
                        label=label,
                        metric_column=col_name,
                        aggregation="count_distinct",
                        format="number",
                        value=val,
                        formatted_value=format_number_compact(val, "number"),
                    )
                )
                used_kpi_cols.add(col_name)
                break

        # D. General numeric fallback if still < 3 KPIs
        for col_name in numeric_cols:
            if len(kpis) >= 4:
                break
            if col_name in used_kpi_cols:
                continue
            val = compute_aggregation("sum", col_name)
            label = f"Total {col_name.replace('_', ' ').title()}"
            kpis.append(
                KPIDefinition(
                    id=f"kpi_{len(kpis)+1}",
                    label=label,
                    metric_column=col_name,
                    aggregation="sum",
                    format="number",
                    value=val,
                    formatted_value=format_number_compact(val, "number"),
                )
            )
            used_kpi_cols.add(col_name)

        # E. Baseline fallback if no numeric columns (e.g. Total Records)
        if len(kpis) == 0:
            total_r = meta.row_count
            kpis.append(
                KPIDefinition(
                    id="kpi_1",
                    label="Total Records",
                    metric_column=meta.columns[0].name if meta.columns else "id",
                    aggregation="count",
                    format="number",
                    value=float(total_r),
                    formatted_value=format_number_compact(float(total_r), "number"),
                )
            )

        # -------------------------------------------------------------
        # 2. Curated Visualization Cards Selection & Layout
        # -------------------------------------------------------------
        charts: List[DashboardChartSpec] = []
        current_y = 0

        primary_metric = numeric_cols[0] if numeric_cols else None
        secondary_metric = numeric_cols[1] if len(numeric_cols) > 1 else None

        # Card 1: Time Series Trend (Line Chart)
        # Only when a datetime column exists!
        if datetime_cols and primary_metric:
            dt_col = datetime_cols[0]
            chart_req = ChartConfigRequest(
                chart_type="line",
                x_column=dt_col,
                y_column=primary_metric,
                aggregation="sum",
                time_granularity="month",
                title=f"{primary_metric.replace('_', ' ').title()} Over Time",
            )
            try:
                chart_data = VisualizationService.generate_chart_data(session_id, dataset_id, chart_req)
                charts.append(
                    DashboardChartSpec(
                        id="chart_trend",
                        title=chart_req.title or "Time Series Trend",
                        chart_type="line",
                        x_column=dt_col,
                        y_column=primary_metric,
                        aggregation="sum",
                        time_granularity="month",
                        grid_position=GridPosition(x=0, y=current_y, w=8, h=5),
                        chart_data=chart_data.model_dump(),
                    )
                )
            except Exception as e:
                logger.warning(f"Could not build time-series chart: {e}")

        # Card 2: Categorical Breakdown (Bar Chart)
        # Moderate cardinality category (<= 25 unique values)
        best_cat_col: Optional[str] = None
        for cat in categorical_cols:
            card_q = f"SELECT COUNT(DISTINCT \"{cat}\") FROM {source_table}"
            card_count = con.execute(card_q).fetchone()[0]
            if 2 <= card_count <= 25:
                best_cat_col = cat
                break

        if best_cat_col:
            metric_for_bar = primary_metric or meta.columns[0].name
            agg_for_bar = "sum" if primary_metric else "count"
            chart_req = ChartConfigRequest(
                chart_type="bar",
                x_column=best_cat_col,
                y_column=metric_for_bar if primary_metric else None,
                aggregation=agg_for_bar,
                sort_order="desc",
                title=f"Breakdown by {best_cat_col.replace('_', ' ').title()}",
            )
            try:
                chart_data = VisualizationService.generate_chart_data(session_id, dataset_id, chart_req)
                # Position beside line chart if line chart exists, or on top row
                has_line = any(c.chart_type == "line" for c in charts)
                pos = GridPosition(x=8, y=current_y, w=4, h=5) if has_line else GridPosition(x=0, y=current_y, w=6, h=5)
                charts.append(
                    DashboardChartSpec(
                        id="chart_breakdown",
                        title=chart_req.title or "Category Breakdown",
                        chart_type="bar",
                        x_column=best_cat_col,
                        y_column=metric_for_bar if primary_metric else None,
                        aggregation=agg_for_bar,
                        sort_order="desc",
                        grid_position=pos,
                        chart_data=chart_data.model_dump(),
                    )
                )
            except Exception as e:
                logger.warning(f"Could not build bar chart: {e}")

        # Advance row
        if charts:
            current_y += 5

        # Card 3: Proportional Share (Pie / Donut Chart)
        # STRICT RULE: only when category counts are small enough to interpret (2 to 6 values)
        pie_cat_col: Optional[str] = None
        for cat in categorical_cols:
            if cat == best_cat_col:
                continue
            card_q = f"SELECT COUNT(DISTINCT \"{cat}\") FROM {source_table}"
            card_count = con.execute(card_q).fetchone()[0]
            if 2 <= card_count <= 6:
                pie_cat_col = cat
                break

        if pie_cat_col:
            chart_req = ChartConfigRequest(
                chart_type="pie",
                x_column=pie_cat_col,
                y_column=primary_metric if primary_metric else None,
                aggregation="sum" if primary_metric else "count",
                title=f"Distribution by {pie_cat_col.replace('_', ' ').title()}",
            )
            try:
                chart_data = VisualizationService.generate_chart_data(session_id, dataset_id, chart_req)
                charts.append(
                    DashboardChartSpec(
                        id="chart_share",
                        title=chart_req.title or "Proportional Share",
                        chart_type="pie",
                        x_column=pie_cat_col,
                        y_column=primary_metric if primary_metric else None,
                        aggregation="sum" if primary_metric else "count",
                        grid_position=GridPosition(x=0, y=current_y, w=4, h=5),
                        chart_data=chart_data.model_dump(),
                    )
                )
            except Exception as e:
                logger.warning(f"Could not build pie chart: {e}")

        # Card 4: Bivariate Relationship (Scatter Plot)
        # Needs at least 2 numeric columns
        if primary_metric and secondary_metric:
            chart_req = ChartConfigRequest(
                chart_type="scatter",
                x_column=primary_metric,
                y_column=secondary_metric,
                color_column=pie_cat_col or best_cat_col,
                title=f"{primary_metric.replace('_', ' ').title()} vs {secondary_metric.replace('_', ' ').title()}",
            )
            try:
                chart_data = VisualizationService.generate_chart_data(session_id, dataset_id, chart_req)
                has_pie = any(c.id == "chart_share" for c in charts)
                pos = GridPosition(x=4, y=current_y, w=8, h=5) if has_pie else GridPosition(x=0, y=current_y, w=8, h=5)
                charts.append(
                    DashboardChartSpec(
                        id="chart_scatter",
                        title=chart_req.title or "Relationship Scatter",
                        chart_type="scatter",
                        x_column=primary_metric,
                        y_column=secondary_metric,
                        color_column=pie_cat_col or best_cat_col,
                        grid_position=pos,
                        chart_data=chart_data.model_dump(),
                    )
                )
            except Exception as e:
                logger.warning(f"Could not build scatter plot: {e}")

        # Advance row
        if any(c.grid_position.y == current_y for c in charts):
            current_y += 5

        # Card 5: Numeric Distribution (Histogram)
        # Continuous metric distribution
        if primary_metric and not any(c.chart_type == "histogram" for c in charts):
            chart_req = ChartConfigRequest(
                chart_type="histogram",
                x_column=primary_metric,
                bins=20,
                title=f"{primary_metric.replace('_', ' ').title()} Distribution",
            )
            try:
                chart_data = VisualizationService.generate_chart_data(session_id, dataset_id, chart_req)
                charts.append(
                    DashboardChartSpec(
                        id="chart_histogram",
                        title=chart_req.title or "Metric Distribution",
                        chart_type="histogram",
                        x_column=primary_metric,
                        grid_position=GridPosition(x=0, y=current_y, w=6, h=5),
                        chart_data=chart_data.model_dump(),
                    )
                )
            except Exception as e:
                logger.warning(f"Could not build histogram: {e}")

        # Card 6: Ranked Data Table Preview
        table_cols = [c.name for c in meta.columns[:5]]
        try:
            escaped_cols = ", ".join(f'"{c}"' for c in table_cols)
            q_table = f"SELECT {escaped_cols} FROM {source_table} LIMIT 10"
            df_table = con.execute(q_table).df()
            clean_table_rows = df_table.replace({np.nan: None}).to_dict(orient="records")
            charts.append(
                DashboardChartSpec(
                    id="chart_table",
                    title="Key Records Table",
                    chart_type="table",
                    table_columns=table_cols,
                    grid_position=GridPosition(x=6 if any(c.id == "chart_histogram" for c in charts) else 0, y=current_y, w=6 if any(c.id == "chart_histogram" for c in charts) else 12, h=5),
                    chart_data={"rows": clean_table_rows, "columns": table_cols, "total_rows": meta.row_count},
                )
            )
        except Exception as e:
            logger.warning(f"Could not build table card: {e}")

        con.close()

        # Build Title
        clean_name = meta.name.replace("_", " ").title()
        dash_title = title or f"{clean_name} Dashboard"

        dash_id = f"dash_{uuid.uuid4().hex[:8]}"
        now_iso = datetime.utcnow().isoformat()
        slug = cls.generate_slug(session_id, dash_title)

        config = DashboardConfig(
            id=dash_id,
            slug=slug,
            session_id=session_id,
            dataset_id=dataset_id,
            title=dash_title,
            description=f"Auto-generated executive dashboard for {meta.name} with {len(kpis)} key metrics and {len(charts)} complementary visual cards.",
            use_cleaned_data=(active_version == "cleaned"),
            active_version=active_version,
            created_at=now_iso,
            updated_at=now_iso,
            kpis=kpis,
            charts=charts,
            global_filters=[],
            layout_version=1,
            is_shared=False,
            share_token=None,
        )

        # Persist to disk
        cls.save_dashboard(session_id, config)
        logger.info(f"Successfully auto-generated dashboard '{dash_id}' for dataset '{dataset_id}' ({active_version}).")
        return config

    @classmethod
    def render_dashboard_data(
        cls,
        session_id: str,
        dashboard_id: str,
        filters: Optional[List[FilterDefinition]] = None,
    ) -> DashboardRenderDataResponse:
        """
        Executes a high-throughput atomic batch query against DuckDB returning
        rendered data for all KPIs and charts using an identical unified WHERE clause.
        """
        dashboard = cls.get_dashboard(session_id, dashboard_id)
        parquet_path = FileService.get_dataset_parquet_path(session_id, dashboard.dataset_id, use_cleaned=dashboard.use_cleaned_data)
        
        if not parquet_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Underlying dataset parquet storage file not found.",
            )

        active_filters = filters if filters is not None else dashboard.global_filters

        # Compile filter clauses safely
        where_clauses = ["1=1"]
        params = []
        for f in active_filters:
            if f.value is None or f.value == "" or f.value == []:
                continue
            col = f.column.replace('"', '""')
            if f.operator in ("equals", "="):
                where_clauses.append(f'"{col}" = ?')
                params.append(f.value)
            elif f.operator == "in" and isinstance(f.value, list):
                if f.value:
                    placeholders = ", ".join("?" for _ in f.value)
                    where_clauses.append(f'"{col}" IN ({placeholders})')
                    params.extend(f.value)
            elif f.operator == "between" and isinstance(f.value, (list, tuple)) and len(f.value) == 2:
                where_clauses.append(f'"{col}" BETWEEN ? AND ?')
                params.extend([f.value[0], f.value[1]])
            elif f.operator in ("greater_than", ">", ">="):
                where_clauses.append(f'"{col}" >= ?')
                params.append(f.value)
            elif f.operator in ("less_than", "<", "<="):
                where_clauses.append(f'"{col}" <= ?')
                params.append(f.value)

        where_sql = " AND ".join(where_clauses)

        con = duckdb.connect(":memory:")
        escaped_parquet = str(parquet_path).replace("\\", "/")
        source_table = f"read_parquet('{escaped_parquet}')"

        # Count total & filtered rows
        total_rows = int(con.execute(f"SELECT COUNT(*) FROM {source_table}").fetchone()[0])
        filtered_rows = int(con.execute(f"SELECT COUNT(*) FROM {source_table} WHERE {where_sql}", params).fetchone()[0])

        # Render fresh KPI values
        rendered_kpis: List[KPIDefinition] = []
        for k in dashboard.kpis:
            k_copy = k.model_copy()
            clean_col = f'"{k.metric_column}"'
            if k.aggregation == "sum":
                q = f"SELECT COALESCE(SUM({clean_col}), 0) FROM {source_table} WHERE {where_sql}"
            elif k.aggregation == "avg":
                q = f"SELECT COALESCE(AVG({clean_col}), 0) FROM {source_table} WHERE {where_sql}"
            elif k.aggregation == "count_distinct":
                q = f"SELECT COUNT(DISTINCT {clean_col}) FROM {source_table} WHERE {where_sql}"
            elif k.aggregation == "median":
                q = f"SELECT COALESCE(MEDIAN({clean_col}), 0) FROM {source_table} WHERE {where_sql}"
            else:
                q = f"SELECT COUNT(*) FROM {source_table} WHERE {where_sql}"
            
            raw_v = float(con.execute(q, params).fetchone()[0] or 0.0)
            k_copy.value = raw_v
            k_copy.formatted_value = format_number_compact(raw_v, k.format, prefix=k.prefix, suffix=k.suffix)
            rendered_kpis.append(k_copy)

        # Render fresh chart payloads
        rendered_charts: Dict[str, Any] = {}
        for c in dashboard.charts:
            if filtered_rows == 0:
                if c.chart_type == "table":
                    t_cols = c.table_columns or [col.name for col in FileService.get_dataset(session_id, dashboard.dataset_id).columns[:5]]
                    rendered_charts[c.id] = {
                        "rows": [],
                        "columns": t_cols,
                        "total_rows": 0,
                    }
                else:
                    rendered_charts[c.id] = {
                        "dataset_id": dashboard.dataset_id,
                        "chart_type": c.chart_type,
                        "title": c.title,
                        "series": [],
                        "metadata": {"total_points": 0, "message": "No matching rows found for active filters"},
                    }
                continue

            if c.chart_type == "table":
                t_cols = c.table_columns or [col.name for col in FileService.get_dataset(session_id, dashboard.dataset_id).columns[:5]]
                escaped_cols = ", ".join(f'"{col}"' for col in t_cols)
                q_t = f"SELECT {escaped_cols} FROM {source_table} WHERE {where_sql} LIMIT 10"
                df_t = con.execute(q_t, params).df()
                clean_t_rows = df_t.replace({np.nan: None}).to_dict(orient="records")
                rendered_charts[c.id] = {
                    "rows": clean_t_rows,
                    "columns": t_cols,
                    "total_rows": filtered_rows,
                }
            elif c.chart_type == "scatter3d":
                x_c = f'"{c.x_column}"'
                y_c = f'"{c.y_column}"'
                z_c = f'"{c.z_column}"' if c.z_column else y_c
                q_3d = f"SELECT {x_c}, {y_c}, {z_c} FROM {source_table} WHERE {where_sql} AND {x_c} IS NOT NULL AND {y_c} IS NOT NULL AND {z_c} IS NOT NULL LIMIT 1000"
                df_3d = con.execute(q_3d, params).df()
                rendered_charts[c.id] = {
                    "dataset_id": dashboard.dataset_id,
                    "chart_type": "scatter3d",
                    "title": c.title,
                    "x_label": c.x_column,
                    "y_label": c.y_column,
                    "z_label": c.z_column or c.y_column,
                    "series": [
                        {
                            "type": "scatter3d",
                            "mode": "markers",
                            "name": f"{c.x_column} vs {c.y_column} vs {c.z_column or c.y_column}",
                            "x": [round(float(v), 4) for v in df_3d[c.x_column]],
                            "y": [round(float(v), 4) for v in df_3d[c.y_column]],
                            "z": [round(float(v), 4) for v in df_3d[c.z_column or c.y_column]],
                            "marker": {"size": 4, "opacity": 0.8, "color": "#6366f1"},
                        }
                    ],
                    "metadata": {"total_points": len(df_3d)},
                }
            elif c.chart_type == "bar" and c.x_column and c.y_column:
                agg_fn = c.aggregation.upper() if c.aggregation in ("sum", "avg", "min", "max", "count") else "SUM"
                order = "DESC" if c.sort_order == "desc" else ("ASC" if c.sort_order == "asc" else "DESC")
                q_bar = f'SELECT "{c.x_column}", {agg_fn}("{c.y_column}") as val FROM {source_table} WHERE {where_sql} AND "{c.x_column}" IS NOT NULL GROUP BY "{c.x_column}" ORDER BY val {order} LIMIT 20'
                df_bar = con.execute(q_bar, params).df()
                rendered_charts[c.id] = {
                    "dataset_id": dashboard.dataset_id,
                    "chart_type": "bar",
                    "title": c.title,
                    "x_label": c.x_column,
                    "y_label": c.y_column,
                    "series": [
                        {
                            "type": "bar",
                            "name": c.y_column,
                            "x": [str(v) for v in df_bar[c.x_column]],
                            "y": [round(float(v), 4) if v is not None else 0.0 for v in df_bar["val"]],
                        }
                    ],
                    "metadata": {"total_points": len(df_bar)},
                }
            elif c.chart_type == "line" and c.x_column and c.y_column:
                agg_fn = c.aggregation.upper() if c.aggregation in ("sum", "avg", "min", "max", "count") else "SUM"
                q_line = f'SELECT "{c.x_column}", {agg_fn}("{c.y_column}") as val FROM {source_table} WHERE {where_sql} AND "{c.x_column}" IS NOT NULL GROUP BY "{c.x_column}" ORDER BY 1 ASC'
                df_line = con.execute(q_line, params).df()
                rendered_charts[c.id] = {
                    "dataset_id": dashboard.dataset_id,
                    "chart_type": "line",
                    "title": c.title,
                    "x_label": c.x_column,
                    "y_label": c.y_column,
                    "series": [
                        {
                            "type": "scatter",
                            "mode": "lines+markers",
                            "name": c.y_column,
                            "x": [str(v) for v in df_line[c.x_column]],
                            "y": [round(float(v), 4) if v is not None else 0.0 for v in df_line["val"]],
                        }
                    ],
                    "metadata": {"total_points": len(df_line)},
                }
            elif c.chart_type == "pie" and c.x_column:
                if c.y_column:
                    agg_fn = c.aggregation.upper() if c.aggregation in ("sum", "avg", "min", "max", "count") else "SUM"
                    q_pie = f'SELECT "{c.x_column}", {agg_fn}("{c.y_column}") as val FROM {source_table} WHERE {where_sql} AND "{c.x_column}" IS NOT NULL GROUP BY "{c.x_column}" ORDER BY val DESC LIMIT 10'
                else:
                    q_pie = f'SELECT "{c.x_column}", COUNT(*) as val FROM {source_table} WHERE {where_sql} AND "{c.x_column}" IS NOT NULL GROUP BY "{c.x_column}" ORDER BY val DESC LIMIT 10'
                df_pie = con.execute(q_pie, params).df()
                rendered_charts[c.id] = {
                    "dataset_id": dashboard.dataset_id,
                    "chart_type": "pie",
                    "title": c.title,
                    "series": [
                        {
                            "type": "pie",
                            "labels": [str(v) for v in df_pie[c.x_column]],
                            "values": [round(float(v), 4) if v is not None else 0.0 for v in df_pie["val"]],
                            "hole": 0.4,
                        }
                    ],
                    "metadata": {"total_points": len(df_pie)},
                }
            elif c.chart_type == "scatter" and c.x_column and c.y_column:
                q_scat = f'SELECT "{c.x_column}", "{c.y_column}" FROM {source_table} WHERE {where_sql} AND "{c.x_column}" IS NOT NULL AND "{c.y_column}" IS NOT NULL LIMIT 1000'
                df_scat = con.execute(q_scat, params).df()
                rendered_charts[c.id] = {
                    "dataset_id": dashboard.dataset_id,
                    "chart_type": "scatter",
                    "title": c.title,
                    "x_label": c.x_column,
                    "y_label": c.y_column,
                    "series": [
                        {
                            "type": "scatter",
                            "mode": "markers",
                            "name": f"{c.x_column} vs {c.y_column}",
                            "x": [round(float(v), 4) if isinstance(v, (int, float)) else str(v) for v in df_scat[c.x_column]],
                            "y": [round(float(v), 4) if isinstance(v, (int, float)) else str(v) for v in df_scat[c.y_column]],
                        }
                    ],
                    "metadata": {"total_points": len(df_scat)},
                }
            elif c.chart_type == "histogram" and c.x_column:
                q_hist = f'SELECT "{c.x_column}" FROM {source_table} WHERE {where_sql} AND "{c.x_column}" IS NOT NULL LIMIT 2000'
                df_hist = con.execute(q_hist, params).df()
                rendered_charts[c.id] = {
                    "dataset_id": dashboard.dataset_id,
                    "chart_type": "histogram",
                    "title": c.title,
                    "x_label": c.x_column,
                    "series": [
                        {
                            "type": "histogram",
                            "name": c.x_column,
                            "x": [round(float(v), 4) if isinstance(v, (int, float)) else str(v) for v in df_hist[c.x_column]],
                        }
                    ],
                    "metadata": {"total_points": len(df_hist)},
                }
            else:
                # Fallback to VisualizationService
                chart_req = ChartConfigRequest(
                    chart_type=c.chart_type,
                    x_column=c.x_column,
                    y_column=c.y_column,
                    aggregation=c.aggregation or "none",
                    group_column=c.color_column,
                    color_column=c.color_column,
                    title=c.title,
                )
                try:
                    c_data = VisualizationService.generate_chart_data(session_id, dashboard.dataset_id, chart_req)
                    rendered_charts[c.id] = c_data.model_dump()
                except Exception as e:
                    logger.warning(f"Batch render failed for chart {c.id}: {e}")
                    rendered_charts[c.id] = {"error": str(e), "series": []}

        con.close()

        return DashboardRenderDataResponse(
            dashboard_id=dashboard.id,
            dataset_id=dashboard.dataset_id,
            active_version=dashboard.active_version,
            total_rows=total_rows,
            filtered_rows=filtered_rows,
            kpis=rendered_kpis,
            charts=rendered_charts,
            active_filters=active_filters,
        )

    @classmethod
    def render_single_chart_spec(
        cls,
        session_id: str,
        dataset_id: str,
        use_cleaned: bool,
        chart_spec: Dict[str, Any],
    ) -> DashboardChartSpec:
        """
        Takes raw chart spec attributes, queries DuckDB for data payload (including 3D scatter3d),
        and returns a complete DashboardChartSpec.
        """
        parquet_path = FileService.get_dataset_parquet_path(session_id, dataset_id, use_cleaned=use_cleaned)
        con = duckdb.connect(":memory:")
        escaped_parquet = str(parquet_path).replace("\\", "/")
        source_table = f"read_parquet('{escaped_parquet}')"

        chart_type = chart_spec.get("chart_type", "bar")
        title = chart_spec.get("title", f"{chart_type.title()} Chart")
        x_col = chart_spec.get("x_column")
        y_col = chart_spec.get("y_column")
        z_col = chart_spec.get("z_column")
        agg = chart_spec.get("aggregation") or "sum"
        sort_order = chart_spec.get("sort_order") or "none"

        chart_data: Dict[str, Any] = {}

        try:
            if chart_type == "scatter3d" and x_col and y_col and z_col:
                q = f'SELECT "{x_col}", "{y_col}", "{z_col}" FROM {source_table} WHERE "{x_col}" IS NOT NULL AND "{y_col}" IS NOT NULL AND "{z_col}" IS NOT NULL LIMIT 1000'
                df = con.execute(q).df()
                chart_data = {
                    "dataset_id": dataset_id,
                    "chart_type": "scatter3d",
                    "title": title,
                    "x_label": x_col,
                    "y_label": y_col,
                    "z_label": z_col,
                    "series": [
                        {
                            "type": "scatter3d",
                            "mode": "markers",
                            "name": f"{x_col} vs {y_col} vs {z_col}",
                            "x": [round(float(v), 4) for v in df[x_col]],
                            "y": [round(float(v), 4) for v in df[y_col]],
                            "z": [round(float(v), 4) for v in df[z_col]],
                            "marker": {"size": 4, "opacity": 0.8, "color": "#6366f1"},
                        }
                    ],
                    "metadata": {"total_points": len(df)},
                }
            elif chart_type == "table":
                t_cols = chart_spec.get("table_columns") or [col.name for col in FileService.get_dataset(session_id, dataset_id).columns[:5]]
                escaped_cols = ", ".join(f'"{c}"' for c in t_cols)
                q = f"SELECT {escaped_cols} FROM {source_table} LIMIT 10"
                df = con.execute(q).df()
                clean_rows = df.replace({np.nan: None}).to_dict(orient="records")
                chart_data = {"rows": clean_rows, "columns": t_cols, "total_rows": len(df)}
            elif chart_type == "bar" and x_col and y_col:
                agg_fn = agg.upper() if agg in ("sum", "avg", "min", "max", "count") else "SUM"
                order = "DESC" if sort_order == "desc" else ("ASC" if sort_order == "asc" else "DESC")
                q = f'SELECT "{x_col}", {agg_fn}("{y_col}") as val FROM {source_table} WHERE "{x_col}" IS NOT NULL GROUP BY "{x_col}" ORDER BY val {order} LIMIT 20'
                df = con.execute(q).df()
                chart_data = {
                    "dataset_id": dataset_id,
                    "chart_type": "bar",
                    "title": title,
                    "x_label": x_col,
                    "y_label": y_col,
                    "series": [
                        {
                            "type": "bar",
                            "name": y_col,
                            "x": [str(v) for v in df[x_col]],
                            "y": [round(float(v), 4) if v is not None else 0.0 for v in df["val"]],
                        }
                    ],
                    "metadata": {"total_points": len(df)},
                }
            elif chart_type == "line" and x_col and y_col:
                agg_fn = agg.upper() if agg in ("sum", "avg", "min", "max", "count") else "SUM"
                q = f'SELECT "{x_col}", {agg_fn}("{y_col}") as val FROM {source_table} WHERE "{x_col}" IS NOT NULL GROUP BY "{x_col}" ORDER BY 1 ASC'
                df = con.execute(q).df()
                chart_data = {
                    "dataset_id": dataset_id,
                    "chart_type": "line",
                    "title": title,
                    "x_label": x_col,
                    "y_label": y_col,
                    "series": [
                        {
                            "type": "scatter",
                            "mode": "lines+markers",
                            "name": y_col,
                            "x": [str(v) for v in df[x_col]],
                            "y": [round(float(v), 4) if v is not None else 0.0 for v in df["val"]],
                        }
                    ],
                    "metadata": {"total_points": len(df)},
                }
            elif chart_type == "pie" and x_col:
                if y_col:
                    agg_fn = agg.upper() if agg in ("sum", "avg", "min", "max", "count") else "SUM"
                    q = f'SELECT "{x_col}", {agg_fn}("{y_col}") as val FROM {source_table} WHERE "{x_col}" IS NOT NULL GROUP BY "{x_col}" ORDER BY val DESC LIMIT 10'
                else:
                    q = f'SELECT "{x_col}", COUNT(*) as val FROM {source_table} WHERE "{x_col}" IS NOT NULL GROUP BY "{x_col}" ORDER BY val DESC LIMIT 10'
                df = con.execute(q).df()
                chart_data = {
                    "dataset_id": dataset_id,
                    "chart_type": "pie",
                    "title": title,
                    "series": [
                        {
                            "type": "pie",
                            "labels": [str(v) for v in df[x_col]],
                            "values": [round(float(v), 4) if v is not None else 0.0 for v in df["val"]],
                            "hole": 0.4,
                        }
                    ],
                    "metadata": {"total_points": len(df)},
                }
            elif chart_type == "scatter" and x_col and y_col:
                q = f'SELECT "{x_col}", "{y_col}" FROM {source_table} WHERE "{x_col}" IS NOT NULL AND "{y_col}" IS NOT NULL LIMIT 1000'
                df = con.execute(q).df()
                chart_data = {
                    "dataset_id": dataset_id,
                    "chart_type": "scatter",
                    "title": title,
                    "x_label": x_col,
                    "y_label": y_col,
                    "series": [
                        {
                            "type": "scatter",
                            "mode": "markers",
                            "name": f"{x_col} vs {y_col}",
                            "x": [round(float(v), 4) if isinstance(v, (int, float)) else str(v) for v in df[x_col]],
                            "y": [round(float(v), 4) if isinstance(v, (int, float)) else str(v) for v in df[y_col]],
                        }
                    ],
                    "metadata": {"total_points": len(df)},
                }
            else:
                chart_req = ChartConfigRequest(
                    chart_type=chart_type,
                    x_column=x_col,
                    y_column=y_col,
                    aggregation=agg or "none",
                    group_column=chart_spec.get("color_column"),
                    color_column=chart_spec.get("color_column"),
                    title=title,
                )
                c_data = VisualizationService.generate_chart_data(session_id, dataset_id, chart_req)
                chart_data = c_data.model_dump()
        except Exception as e:
            logger.warning(f"Failed to render updated chart: {e}")
            chart_data = {"error": str(e), "series": []}
        finally:
            con.close()

        chart_spec["chart_data"] = chart_data
        return DashboardChartSpec(**chart_spec)
