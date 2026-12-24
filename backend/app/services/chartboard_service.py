import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import duckdb
from fastapi import HTTPException, status

from app.core.logging import logger
from app.core.security import get_session_dir
from app.models.schemas import (
    CategoricalFilterOption,
    ChartboardEditOperation,
    ChartboardInstructionRequest,
    ChartboardInstructionResponse,
    DashboardConfig,
    DashboardFilterOptionsResponse,
    DashboardUndoResponse,
    DateFilterOption,
    FilterDefinition,
    GridPosition,
    NumericFilterOption,
)
from app.services.dashboard_service import DashboardService
from app.services.file_service import FileService


class ChartboardService:
    @classmethod
    def get_history_path(cls, session_id: str, dashboard_id: str) -> Path:
        """Returns the history stack JSON path for a dashboard."""
        dash_dir = DashboardService.get_dashboard_dir(session_id, dashboard_id)
        return dash_dir / "history.json"

    @classmethod
    def _read_history(cls, session_id: str, dashboard_id: str) -> List[Dict[str, Any]]:
        history_path = cls.get_history_path(session_id, dashboard_id)
        if not history_path.exists():
            return []
        try:
            with open(history_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, list) else []
        except Exception:
            return []

    @classmethod
    def _write_history(cls, session_id: str, dashboard_id: str, history: List[Dict[str, Any]]) -> None:
        history_path = cls.get_history_path(session_id, dashboard_id)
        # Cap history at 10 snapshots to bound disk usage
        capped = history[-10:]
        with open(history_path, "w", encoding="utf-8") as f:
            json.dump(capped, f, indent=2)

    @classmethod
    def get_filter_options(cls, session_id: str, dashboard_id: str) -> DashboardFilterOptionsResponse:
        """
        Inspects the underlying dataset schema and statistics to return valid candidate filters:
        - Date filters with min/max range
        - Categorical filters (k <= 50) with distinct sample options
        - Numeric filters with min/max bounds
        """
        dashboard = DashboardService.get_dashboard(session_id, dashboard_id)
        dataset = FileService.get_dataset(session_id, dashboard.dataset_id)
        parquet_path = FileService.get_dataset_parquet_path(session_id, dashboard.dataset_id, use_cleaned=dashboard.use_cleaned_data)

        if not parquet_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Dataset parquet store not found.",
            )

        con = duckdb.connect(":memory:")
        escaped_path = str(parquet_path).replace("\\", "/")
        source_table = f"read_parquet('{escaped_path}')"

        date_filters: List[DateFilterOption] = []
        category_filters: List[CategoricalFilterOption] = []
        numeric_filters: List[NumericFilterOption] = []

        for col in dataset.columns:
            clean_col = col.name.replace('"', '""')
            t = col.inferred_type.lower()

            try:
                if t in ("datetime", "date"):
                    q = f'SELECT MIN("{clean_col}"), MAX("{clean_col}") FROM {source_table} WHERE "{clean_col}" IS NOT NULL'
                    res = con.execute(q).fetchone()
                    if res and res[0] is not None:
                        date_filters.append(
                            DateFilterOption(
                                column=col.name,
                                min_date=str(res[0]).split(" ")[0].split("T")[0],
                                max_date=str(res[1]).split(" ")[0].split("T")[0],
                            )
                        )
                elif t in ("integer", "float"):
                    q = f'SELECT MIN("{clean_col}"), MAX("{clean_col}") FROM {source_table} WHERE "{clean_col}" IS NOT NULL'
                    res = con.execute(q).fetchone()
                    if res and res[0] is not None and res[1] is not None:
                        numeric_filters.append(
                            NumericFilterOption(
                                column=col.name,
                                min_value=float(res[0]),
                                max_value=float(res[1]),
                            )
                        )
                elif t in ("string", "category", "boolean"):
                    # Check cardinality
                    q_card = f'SELECT COUNT(DISTINCT "{clean_col}") FROM {source_table} WHERE "{clean_col}" IS NOT NULL'
                    card = int(con.execute(q_card).fetchone()[0] or 0)
                    if 1 <= card <= 50:
                        q_vals = f'SELECT DISTINCT "{clean_col}" FROM {source_table} WHERE "{clean_col}" IS NOT NULL ORDER BY 1 LIMIT 50'
                        raw_vals = [str(r[0]) for r in con.execute(q_vals).fetchall() if r[0] is not None]
                        category_filters.append(
                            CategoricalFilterOption(
                                column=col.name,
                                cardinality=card,
                                sample_values=raw_vals,
                            )
                        )
            except Exception as e:
                logger.debug(f"Could not compute filter option for column {col.name}: {e}")

        con.close()

        return DashboardFilterOptionsResponse(
            dashboard_id=dashboard.id,
            dataset_id=dashboard.dataset_id,
            date_filters=date_filters,
            category_filters=category_filters,
            numeric_filters=numeric_filters,
        )

    @classmethod
    def interpret_instruction(
        cls,
        session_id: str,
        dashboard_id: str,
        req: ChartboardInstructionRequest,
    ) -> ChartboardInstructionResponse:
        """
        Parses a natural-language editing request against the dashboard and dataset metadata.
        Returns a validated, structured ChartboardEditOperation.
        """
        dashboard = DashboardService.get_dashboard(session_id, dashboard_id)
        dataset = FileService.get_dataset(session_id, dashboard.dataset_id)

        existing_cols = {c.name.lower(): c for c in dataset.columns}
        numeric_cols = [c.name for c in dataset.columns if c.inferred_type.lower() in ("integer", "float")]
        date_cols = [c.name for c in dataset.columns if c.inferred_type.lower() in ("datetime", "date")]
        cat_cols = [c.name for c in dataset.columns if c.inferred_type.lower() in ("string", "category", "boolean")]

        text = req.instruction.strip().lower()

        # 1. Resolve Target Chart
        target_chart = None
        if req.target_chart_id:
            target_chart = next((c for c in dashboard.charts if c.id == req.target_chart_id), None)

        # Heuristic resolution from text
        if not target_chart and dashboard.charts:
            # Check for chart type mentioned
            for c in dashboard.charts:
                if c.chart_type.lower() in text or (c.title and c.title.lower() in text):
                    target_chart = c
                    break
            # Fallback to first visualization chart (non-table) or first chart
            if not target_chart:
                target_chart = next((c for c in dashboard.charts if c.chart_type != "table"), dashboard.charts[0])

        target_id = target_chart.id if target_chart else None
        target_title = target_chart.title if target_chart else None

        # 2. Check 3D Scatter Request
        is_3d_request = any(kw in text for kw in ["3d", "3-d", "three-dimensional", "three dimensional", "scatter3d"])
        if is_3d_request:
            if len(numeric_cols) < 3:
                return ChartboardInstructionResponse(
                    instruction=req.instruction,
                    operation=ChartboardEditOperation(
                        target_chart_id=target_id,
                        target_chart_title=target_title,
                        operation_type="enable_3d",
                        is_valid=False,
                        explanation=f"Cannot generate a 3D scatter plot because this dataset only contains {len(numeric_cols)} numeric column(s) ({', '.join(numeric_cols) if numeric_cols else 'none'}).",
                        validation_error=f"3D visualization requires at least 3 numeric dimensions (X, Y, Z). Found {len(numeric_cols)}.",
                        alternative_suggestion=f"Consider using a 2D scatter plot with '{numeric_cols[0]}' and '{numeric_cols[1]}' instead." if len(numeric_cols) >= 2 else "Consider a bar or line chart instead.",
                    ),
                    can_undo=len(cls._read_history(session_id, dashboard_id)) > 0,
                )

            # Pick 3 numeric columns
            x_col = numeric_cols[0]
            y_col = numeric_cols[1]
            z_col = numeric_cols[2]

            # Check if user mentioned specific columns
            mentioned_num = [c for c in numeric_cols if c.lower() in text]
            if len(mentioned_num) >= 3:
                x_col, y_col, z_col = mentioned_num[0], mentioned_num[1], mentioned_num[2]

            return ChartboardInstructionResponse(
                instruction=req.instruction,
                operation=ChartboardEditOperation(
                    target_chart_id=target_id,
                    target_chart_title=target_title,
                    operation_type="enable_3d",
                    is_valid=True,
                    proposed_changes={
                        "chart_type": "scatter3d",
                        "x_column": x_col,
                        "y_column": y_col,
                        "z_column": z_col,
                        "title": f"3D Analysis: {x_col.title()} vs {y_col.title()} vs {z_col.title()}",
                    },
                    explanation=f"Convert chart '{target_title}' into an interactive 3D scatter plot visualising '{x_col}' (X), '{y_col}' (Y), and '{z_col}' (Z) with full rotation and zoom controls.",
                ),
                can_undo=len(cls._read_history(session_id, dashboard_id)) > 0,
            )

        # 3. Check Chart Type Change
        type_mappings = {
            "line": ["line", "trend", "over time", "timeline"],
            "bar": ["bar", "column", "breakdown", "category breakdown"],
            "pie": ["pie", "donut", "share", "proportion"],
            "scatter": ["scatter", "relationship", "correlation plot"],
            "histogram": ["histogram", "distribution", "frequency"],
            "table": ["table", "records", "grid", "spreadsheet view"],
        }

        requested_type = None
        for ctype, kws in type_mappings.items():
            if any(kw in text for kw in kws):
                requested_type = ctype
                break

        if requested_type and target_chart and requested_type != target_chart.chart_type:
            # Validate compatibility
            if requested_type == "line" and not date_cols and not (target_chart.x_column and target_chart.x_column in date_cols):
                return ChartboardInstructionResponse(
                    instruction=req.instruction,
                    operation=ChartboardEditOperation(
                        target_chart_id=target_id,
                        target_chart_title=target_title,
                        operation_type="change_chart_type",
                        is_valid=False,
                        explanation=f"Cannot change '{target_title}' to a line chart because the dataset does not have a verified date/time dimension.",
                        validation_error="Line charts require a chronological time dimension for accurate time series representation.",
                        alternative_suggestion="Keep the current bar chart for categorical comparison.",
                    ),
                    can_undo=len(cls._read_history(session_id, dashboard_id)) > 0,
                )

            if requested_type == "pie":
                # Check cardinality of x_column
                pie_col = target_chart.x_column or (cat_cols[0] if cat_cols else None)
                if not pie_col:
                    return ChartboardInstructionResponse(
                        instruction=req.instruction,
                        operation=ChartboardEditOperation(
                            target_chart_id=target_id,
                            target_chart_title=target_title,
                            operation_type="change_chart_type",
                            is_valid=False,
                            explanation="Pie chart requires a categorical dimension, but none was found.",
                            validation_error="No categorical column available for slices.",
                            alternative_suggestion="Use a bar chart instead.",
                        ),
                        can_undo=len(cls._read_history(session_id, dashboard_id)) > 0,
                    )

            if requested_type == "scatter" and len(numeric_cols) < 2:
                return ChartboardInstructionResponse(
                    instruction=req.instruction,
                    operation=ChartboardEditOperation(
                        target_chart_id=target_id,
                        target_chart_title=target_title,
                        operation_type="change_chart_type",
                        is_valid=False,
                        explanation="Scatter plots require at least 2 numeric columns for X and Y coordinates.",
                        validation_error=f"Found {len(numeric_cols)} numeric columns.",
                        alternative_suggestion="Use a bar or histogram chart instead.",
                    ),
                    can_undo=len(cls._read_history(session_id, dashboard_id)) > 0,
                )

            return ChartboardInstructionResponse(
                instruction=req.instruction,
                operation=ChartboardEditOperation(
                    target_chart_id=target_id,
                    target_chart_title=target_title,
                    operation_type="change_chart_type",
                    is_valid=True,
                    proposed_changes={
                        "chart_type": requested_type,
                        "title": f"{requested_type.title()} View: {target_chart.x_column or ''}",
                    },
                    explanation=f"Switch chart '{target_title}' from {target_chart.chart_type} to a {requested_type} visualization.",
                ),
                can_undo=len(cls._read_history(session_id, dashboard_id)) > 0,
            )

        # 4. Check Title Change
        title_match = re.search(r'(?:change\s+(?:the\s+)?title\s+to|rename\s+(?:to\s+)?|title:)\s*["\']?([^"\'\n\.]+)["\']?', text)
        if title_match:
            new_title = title_match.group(1).strip().title()
            return ChartboardInstructionResponse(
                instruction=req.instruction,
                operation=ChartboardEditOperation(
                    target_chart_id=target_id,
                    target_chart_title=target_title,
                    operation_type="change_title",
                    is_valid=True,
                    proposed_changes={"title": new_title},
                    explanation=f"Change the title of chart '{target_title}' to '{new_title}'.",
                ),
                can_undo=len(cls._read_history(session_id, dashboard_id)) > 0,
            )

        # 5. Check Sorting
        if any(kw in text for kw in ["sort", "highest to lowest", "lowest to highest", "descending", "ascending", "rank"]):
            sort_order = "desc" if any(kw in text for kw in ["highest", "desc", "top", "greatest"]) else "asc"
            order_name = "highest to lowest (descending)" if sort_order == "desc" else "lowest to highest (ascending)"
            return ChartboardInstructionResponse(
                instruction=req.instruction,
                operation=ChartboardEditOperation(
                    target_chart_id=target_id,
                    target_chart_title=target_title,
                    operation_type="sort",
                    is_valid=True,
                    proposed_changes={"sort_order": sort_order},
                    explanation=f"Sort categories in chart '{target_title}' from {order_name}.",
                ),
                can_undo=len(cls._read_history(session_id, dashboard_id)) > 0,
            )

        # 6. Check Grouping / Dimension
        group_match = re.search(r'(?:group\s+(?:the\s+results\s+)?by|break\s+down\s+by|color\s+by)\s+([a-zA-Z0-9_\s]+)', text)
        if group_match:
            cand_group = group_match.group(1).strip().replace(" ", "_").lower()
            matched_col = next((c.name for c in dataset.columns if c.name.lower() == cand_group), None)
            if not matched_col:
                matched_col = next((c.name for c in dataset.columns if cand_group in c.name.lower()), None)

            if matched_col:
                return ChartboardInstructionResponse(
                    instruction=req.instruction,
                    operation=ChartboardEditOperation(
                        target_chart_id=target_id,
                        target_chart_title=target_title,
                        operation_type="group_by",
                        is_valid=True,
                        proposed_changes={"color_column": matched_col},
                        explanation=f"Group and color data in chart '{target_title}' by dimension '{matched_col}'.",
                    ),
                    can_undo=len(cls._read_history(session_id, dashboard_id)) > 0,
                )
            else:
                return ChartboardInstructionResponse(
                    instruction=req.instruction,
                    operation=ChartboardEditOperation(
                        target_chart_id=target_id,
                        target_chart_title=target_title,
                        operation_type="group_by",
                        is_valid=False,
                        explanation=f"Column '{group_match.group(1).strip()}' was not found in this dataset.",
                        validation_error=f"Available categorical columns for grouping: {', '.join(cat_cols) if cat_cols else 'none'}.",
                        alternative_suggestion=f"Try grouping by '{cat_cols[0]}' instead." if cat_cols else None,
                    ),
                    can_undo=len(cls._read_history(session_id, dashboard_id)) > 0,
                )

        # 7. Check Aggregation
        agg_map = {
            "avg": ["average", "avg", "mean"],
            "sum": ["sum", "total"],
            "count": ["count", "number of"],
            "median": ["median"],
            "min": ["min", "minimum"],
            "max": ["max", "maximum"],
        }
        for agg_val, kws in agg_map.items():
            if any(kw in text for kw in kws):
                return ChartboardInstructionResponse(
                    instruction=req.instruction,
                    operation=ChartboardEditOperation(
                        target_chart_id=target_id,
                        target_chart_title=target_title,
                        operation_type="change_aggregation",
                        is_valid=True,
                        proposed_changes={"aggregation": agg_val},
                        explanation=f"Update chart '{target_title}' to compute the {agg_val.upper()} of metric '{target_chart.y_column or 'values'}'.",
                    ),
                    can_undo=len(cls._read_history(session_id, dashboard_id)) > 0,
                )

        # 8. Check Filter Request
        filter_match = re.search(r'(?:add\s+(?:a\s+)?filter\s+(?:for|on|by)|filter\s+(?:by|for))\s+([a-zA-Z0-9_\s]+)', text)
        if filter_match:
            f_cand = filter_match.group(1).strip().replace(" ", "_").lower()
            matched_f = next((c.name for c in dataset.columns if c.name.lower() == f_cand or f_cand in c.name.lower()), None)
            if matched_f:
                return ChartboardInstructionResponse(
                    instruction=req.instruction,
                    operation=ChartboardEditOperation(
                        target_chart_id=None,
                        operation_type="add_filter",
                        is_valid=True,
                        proposed_changes={"filter_column": matched_f},
                        explanation=f"Enable an interactive dashboard filter selector for column '{matched_f}'.",
                    ),
                    can_undo=len(cls._read_history(session_id, dashboard_id)) > 0,
                )

        # 9. Fallback Unknown
        return ChartboardInstructionResponse(
            instruction=req.instruction,
            operation=ChartboardEditOperation(
                target_chart_id=target_id,
                target_chart_title=target_title,
                operation_type="unknown",
                is_valid=False,
                explanation="I could not identify a supported chart edit instruction from your request.",
                validation_error="Supported actions: change chart type (line, bar, pie, scatter, 3d scatter, table), change aggregation (sum, avg, count, median), group by dimension, sort ascending/descending, or change title.",
                alternative_suggestion="Try: 'Change to line chart', 'Sort highest to lowest', or 'Use 3D scatter plot'.",
            ),
            can_undo=len(cls._read_history(session_id, dashboard_id)) > 0,
        )

    @classmethod
    def apply_operation(
        cls,
        session_id: str,
        dashboard_id: str,
        operation: ChartboardEditOperation,
    ) -> DashboardConfig:
        """
        Applies a validated edit operation to the dashboard config, saves a snapshot
        to history.json for undo support, and saves the updated configuration.
        """
        if not operation.is_valid:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=operation.validation_error or "Cannot apply invalid chart operation.",
            )

        dashboard = DashboardService.get_dashboard(session_id, dashboard_id)

        # Snapshot current state to history
        current_snapshot = dashboard.model_dump()
        history = cls._read_history(session_id, dashboard_id)
        history.append(current_snapshot)
        cls._write_history(session_id, dashboard_id, history)

        changes = operation.proposed_changes

        # Apply to target chart
        if operation.target_chart_id:
            for idx, c in enumerate(dashboard.charts):
                if c.id == operation.target_chart_id:
                    updated_dict = c.model_dump()
                    for k, v in changes.items():
                        updated_dict[k] = v
                    # When switching away from 3D to 2D
                    if updated_dict.get("chart_type") != "scatter3d":
                        updated_dict["z_column"] = None
                    dashboard.charts[idx] = DashboardService.render_single_chart_spec(
                        session_id=session_id,
                        dataset_id=dashboard.dataset_id,
                        use_cleaned=dashboard.use_cleaned_data,
                        chart_spec=updated_dict,
                    )
                    break
        elif operation.operation_type == "add_filter":
            col = changes.get("filter_column")
            if col and not any(f.column == col for f in dashboard.global_filters):
                # Add default placeholder filter
                dashboard.global_filters.append(
                    FilterDefinition(column=col, operator="equals", value=None)
                )

        dashboard.updated_at = datetime.utcnow().isoformat()
        DashboardService.save_dashboard(session_id, dashboard)
        logger.info(f"Applied chartboard operation '{operation.operation_type}' to dashboard '{dashboard_id}'.")
        return dashboard

    @classmethod
    def undo_latest(cls, session_id: str, dashboard_id: str) -> DashboardUndoResponse:
        """
        Reverts the dashboard to its previous configuration snapshot from history.json.
        """
        # Enforce session ownership and dashboard existence
        dashboard = DashboardService.get_dashboard(session_id, dashboard_id)

        history = cls._read_history(session_id, dashboard_id)
        if not history:
            return DashboardUndoResponse(
                success=False,
                message="No previous actions to undo.",
                restored_dashboard=dashboard,
                history_depth=0,
            )

        # Pop last snapshot
        previous_snapshot = history.pop()
        cls._write_history(session_id, dashboard_id, history)

        # Re-save previous dashboard
        restored_dash = DashboardConfig(**previous_snapshot)
        DashboardService.save_dashboard(session_id, restored_dash)
        logger.info(f"Reverted dashboard '{dashboard_id}' to previous snapshot. Remaining history depth: {len(history)}.")

        return DashboardUndoResponse(
            success=True,
            message="Successfully undone latest chartboard modification.",
            restored_dashboard=restored_dash,
            history_depth=len(history),
        )

