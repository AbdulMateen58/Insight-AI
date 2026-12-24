import math
import uuid
from typing import Any, Dict, List, Optional, Tuple
import duckdb
from fastapi import HTTPException, status
from app.core.logging import logger
from app.models.schemas import (
    ChartDataResponse,
    DatasetMetadata,
    NLQueryResponse,
    TableData,
)
from app.services.ai.factory import get_ai_provider
from app.services.file_service import FileService


def _safe_float(val: Any) -> Any:
    """Sanitizes floats for JSON serialization (handles NaN / Inf)."""
    if val is None:
        return None
    if isinstance(val, (float, int)):
        if math.isnan(val) or math.isinf(val):
            return None
        return round(float(val), 4)
    return str(val)


def _quote(col: str) -> str:
    """Quotes an identifier safely for DuckDB SQL."""
    escaped = col.replace('"', '""')
    return f'"{escaped}"'


class NLQService:
    """
    Core Natural Language Querying (NLQ) & Analytical Engine.
    Orchestrates the 7-phase analytical pipeline:
    1. Question interpretation
    2. Dataset and column resolution
    3. Validated analysis planning
    4. Safe execution of approved operations via DuckDB
    5. Result validation
    6. Natural-language explanation
    7. Optional chart specification and rendering
    """

    @classmethod
    def suggest_questions(cls, session_id: str, dataset_id: str) -> List[str]:
        """
        Dynamically generates 4-6 contextual analytical questions
        grounded strictly in the dataset's actual schema and column types.
        """
        meta = FileService.get_dataset(session_id, dataset_id)
        if meta.row_count == 0 or meta.column_count == 0:
            return []

        numeric_cols = [c.name for c in meta.columns if c.inferred_type in ("integer", "float")]
        categorical_cols = [c.name for c in meta.columns if c.inferred_type in ("string", "boolean")]
        datetime_cols = [c.name for c in meta.columns if c.inferred_type == "datetime"]

        suggestions: List[str] = []

        # 1. Categorical extremes & comparisons
        if categorical_cols and numeric_cols:
            cat = categorical_cols[0]
            num = numeric_cols[0]
            suggestions.append(f"Which {cat} has the highest total {num}?")
            suggestions.append(f"Create a chart comparing {num} by {cat}.")

        # 2. Temporal trends
        if datetime_cols and numeric_cols:
            dt = datetime_cols[0]
            num = numeric_cols[0]
            suggestions.append("What are the main trends in this dataset?")
            suggestions.append(f"Show monthly {num} over time.")
        elif datetime_cols:
            suggestions.append("What are the main trends in this dataset over time?")

        # 3. Correlation
        if len(numeric_cols) >= 2:
            suggestions.append("Are any columns strongly correlated?")

        # 4. Distribution / Overview
        if numeric_cols:
            num = numeric_cols[0]
            suggestions.append(f"What is the average and distribution of {num}?")

        # Fallback if few columns
        if len(suggestions) < 3 and categorical_cols:
            suggestions.append(f"What is the breakdown of records by {categorical_cols[0]}?")

        return suggestions[:6]

    @classmethod
    async def process_query(
        cls,
        session_id: str,
        dataset_id: str,
        question: str,
        conversation_id: Optional[str] = None
    ) -> NLQueryResponse:
        """
        Executes the end-to-end question answering pipeline.
        Guarantees zero unsafe dynamic code execution and complete session sandboxing.
        """
        meta = FileService.get_dataset(session_id, dataset_id)
        parquet_path = FileService.get_dataset_parquet_path(session_id, dataset_id)

        if not parquet_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Parquet table for dataset '{dataset_id}' not found.",
            )

        query_id = f"query-{uuid.uuid4().hex[:8]}"
        clean_question = question.strip()

        # Build schema descriptor for privacy guard (only schema, no raw user rows)
        schema_dict = {
            "name": meta.name,
            "row_count": meta.row_count,
            "column_count": meta.column_count,
            "columns": [
                {
                    "name": c.name,
                    "inferred_type": c.inferred_type,
                    "null_count": c.null_count,
                }
                for c in meta.columns
            ],
        }

        # --- Phase 1: Question Interpretation ---
        provider = get_ai_provider()
        plan = await provider.interpret_question(clean_question, schema_dict)

        intent = plan.get("intent", "general_overview")
        confidence = float(plan.get("confidence", 0.8))
        ambiguity_reason = plan.get("ambiguity_reason")

        # Handle explicit unsupported requests early
        if intent == "unsupported":
            return NLQueryResponse(
                query_id=query_id,
                question=clean_question,
                intent="unsupported",
                status="unsupported",
                answer=(
                    "This request cannot be fulfilled. InsightAI is a read-only analytical query engine "
                    "designed to analyze and visualize existing dataset records. It does not support modifying data, "
                    "deleting rows, or executing arbitrary system scripts."
                ),
                assumptions=[],
                limitations=["Data modification operations are blocked by design."],
                follow_up_suggestions=cls.suggest_questions(session_id, dataset_id)[:3],
            )

        # Handle explicit ambiguity early
        if intent == "ambiguous" and ambiguity_reason:
            return NLQueryResponse(
                query_id=query_id,
                question=clean_question,
                intent="ambiguous",
                status="ambiguous",
                answer=f"Could you please clarify your question? {ambiguity_reason}",
                assumptions=[],
                limitations=["Question was ambiguous or missing required column references."],
                follow_up_suggestions=cls.suggest_questions(session_id, dataset_id)[:3],
            )

        # --- Phase 2: Dataset and Column Resolution ---
        all_col_names = {c.name.lower(): c.name for c in meta.columns}
        col_type_map = {c.name: c.inferred_type for c in meta.columns}
        numeric_cols = [c.name for c in meta.columns if c.inferred_type in ("integer", "float")]
        categorical_cols = [c.name for c in meta.columns if c.inferred_type in ("string", "boolean")]
        datetime_cols = [c.name for c in meta.columns if c.inferred_type == "datetime"]

        def resolve_column(col_hint: Optional[str], candidate_pool: Optional[List[str]] = None) -> Optional[str]:
            if not col_hint:
                return None
            hint_lower = col_hint.lower().strip()
            # Exact match
            if hint_lower in all_col_names:
                resolved = all_col_names[hint_lower]
                if candidate_pool is None or resolved in candidate_pool:
                    return resolved

            # Substring / token matching
            for col_lower, actual_name in all_col_names.items():
                if hint_lower in col_lower or col_lower in hint_lower:
                    if candidate_pool is None or actual_name in candidate_pool:
                        return actual_name
            return None

        raw_target = plan.get("target_column")
        raw_group = plan.get("group_column")
        raw_date = plan.get("date_column")

        if intent == "correlation":
            target_col = resolve_column(raw_target, numeric_cols)
            group_col = resolve_column(raw_group, numeric_cols)
        else:
            target_col = resolve_column(raw_target)
            group_col = resolve_column(raw_group, categorical_cols)
        date_col = resolve_column(raw_date, datetime_cols)

        # Check for column resolution errors
        if raw_target and not target_col:
            return NLQueryResponse(
                query_id=query_id,
                question=clean_question,
                intent="ambiguous",
                status="ambiguous",
                answer=(
                    f"I could not find a column named or related to '{raw_target}' in this dataset. "
                    f"Available columns are: {', '.join([c.name for c in meta.columns])}."
                ),
                assumptions=[],
                limitations=["Referenced column does not exist in dataset schema."],
                follow_up_suggestions=cls.suggest_questions(session_id, dataset_id)[:3],
            )

        if intent != "correlation" and raw_group and not group_col:
            return NLQueryResponse(
                query_id=query_id,
                question=clean_question,
                intent="ambiguous",
                status="ambiguous",
                answer=(
                    f"I could not find a column named or related to '{raw_group}' in this dataset. "
                    f"Available columns are: {', '.join([c.name for c in meta.columns])}."
                ),
                assumptions=[],
                limitations=["Referenced column does not exist in dataset schema."],
                follow_up_suggestions=cls.suggest_questions(session_id, dataset_id)[:3],
            )

        # Fallbacks only if hints were completely unspecified
        if not target_col and numeric_cols and intent in ("aggregation_by_category", "extremes_ranking"):
            target_col = numeric_cols[0]
        if not group_col and categorical_cols and intent in ("aggregation_by_category", "extremes_ranking", "chart_request"):
            group_col = categorical_cols[0]
        if not date_col and datetime_cols and intent == "temporal_trend":
            date_col = datetime_cols[0]

        # --- Phase 3: Validated Analysis Planning ---
        agg = plan.get("aggregation", "sum").lower()
        if agg not in ("sum", "avg", "min", "max", "count", "median"):
            agg = "sum" if target_col else "count"

        sort_order = "asc" if plan.get("sort_order") == "asc" else "desc"
        limit = min(max(int(plan.get("limit", 10)), 1), 50)
        time_granularity = plan.get("time_granularity", "month") or "month"

        # Operator compatibility check
        if agg in ("sum", "avg") and target_col and col_type_map.get(target_col) not in ("integer", "float"):
            return NLQueryResponse(
                query_id=query_id,
                question=clean_question,
                intent="ambiguous",
                status="ambiguous",
                answer=(
                    f"Cannot compute mathematical '{agg}' on column '{target_col}' because it is classified as "
                    f"a non-numeric type ({col_type_map.get(target_col)}). Please select a numeric column."
                ),
                assumptions=[],
                limitations=["Mathematical aggregation requested on non-numeric column."],
                follow_up_suggestions=cls.suggest_questions(session_id, dataset_id)[:3],
            )

        # --- Phase 4: Safe Execution of Approved Operations ---
        con = duckdb.connect(database=":memory:")
        parquet_literal = str(parquet_path).replace("\\", "/")

        sql_query: Optional[str] = None
        columns_used: List[str] = []
        table_columns: List[str] = []
        table_column_types: List[str] = []
        rows: List[List[Any]] = []
        chart_response: Optional[ChartDataResponse] = None
        assumptions: List[str] = []
        limitations: List[str] = []
        results_summary: Dict[str, Any] = {}

        try:
            # 1. Temporal Trend Execution
            if intent == "temporal_trend" and date_col:
                columns_used = [date_col] + ([target_col] if target_col else [])
                q_date = _quote(date_col)

                if target_col and target_col != date_col:
                    q_target = _quote(target_col)
                    sql_query = f"""SELECT 
    SUBSTR(CAST({q_date} AS VARCHAR), 1, 7) AS period, 
    {agg}({q_target}) AS metric_value 
FROM read_parquet('{parquet_literal}') 
WHERE {q_date} IS NOT NULL AND {q_target} IS NOT NULL 
GROUP BY 1 
ORDER BY 1 ASC 
LIMIT {limit}"""
                    table_columns = ["Period", f"{agg.upper()} of {target_col}"]
                    table_column_types = ["string", "float"]
                    assumptions.append(f"Aggregated '{target_col}' ({agg}) grouped chronologically by month using '{date_col}'.")
                else:
                    sql_query = f"""SELECT 
    SUBSTR(CAST({q_date} AS VARCHAR), 1, 7) AS period, 
    COUNT(*) AS metric_value 
FROM read_parquet('{parquet_literal}') 
WHERE {q_date} IS NOT NULL 
GROUP BY 1 
ORDER BY 1 ASC 
LIMIT {limit}"""
                    table_columns = ["Period", "Record Count"]
                    table_column_types = ["string", "integer"]
                    assumptions.append(f"Grouped records chronologically by month using date column '{date_col}'.")

                res_df = con.execute(sql_query).df()
                rows = [[str(r[0]), _safe_float(r[1])] for r in res_df.itertuples(index=False)]
                limitations.append(f"Null date or metric values excluded. Showing {len(rows)} chronological periods.")

                results_summary = {
                    "rows": rows,
                    "total_rows": len(rows),
                    "target_col": target_col,
                    "date_col": date_col,
                    "aggregation": agg,
                }

                # Construct Line Chart
                if rows:
                    chart_response = ChartDataResponse(
                        dataset_id=dataset_id,
                        chart_type="line",
                        title=f"{target_col or 'Records'} Trend Over Time",
                        x_label="Period (Month)",
                        y_label=f"{agg.capitalize()} of {target_col}" if target_col else "Count",
                        series=[
                            {
                                "type": "scatter",
                                "mode": "lines+markers",
                                "name": target_col or "Count",
                                "x": [r[0] for r in rows],
                                "y": [r[1] for r in rows],
                                "line": {"color": "#4F46E5", "width": 2.5},
                                "marker": {"color": "#4F46E5", "size": 6},
                            }
                        ],
                        metadata={"points_returned": len(rows), "aggregation": agg},
                    )

            # 2. Correlation Analysis Execution
            elif intent == "correlation" and len(numeric_cols) >= 2:
                columns_used = numeric_cols
                # Calculate correlation matrix using DuckDB corr()
                corr_pairs: List[Dict[str, Any]] = []
                for i in range(len(numeric_cols)):
                    for j in range(i + 1, len(numeric_cols)):
                        col1 = numeric_cols[i]
                        col2 = numeric_cols[j]
                        q1 = _quote(col1)
                        q2 = _quote(col2)
                        c_sql = f"SELECT corr({q1}, {q2}) FROM read_parquet('{parquet_literal}') WHERE {q1} IS NOT NULL AND {q2} IS NOT NULL"
                        r_val = con.execute(c_sql).fetchone()
                        coef = r_val[0] if r_val and r_val[0] is not None else 0.0
                        corr_pairs.append({
                            "col1": col1,
                            "col2": col2,
                            "coefficient": round(float(coef), 4),
                        })

                # Sort by absolute strength
                corr_pairs.sort(key=lambda x: abs(x["coefficient"]), reverse=True)

                table_columns = ["Variable 1", "Variable 2", "Pearson Correlation (r)"]
                table_column_types = ["string", "string", "float"]
                rows = [[p["col1"], p["col2"], p["coefficient"]] for p in corr_pairs]

                sql_query = f"-- Pairwise Pearson correlation computed across {len(numeric_cols)} numeric columns"
                assumptions.append("Calculated standard Pearson linear correlation coefficient (r) between all numeric pairs.")
                limitations.append("Correlation measures linear relationships only and does not imply causation.")

                results_summary = {
                    "correlations": corr_pairs,
                    "rows": rows,
                    "total_rows": len(rows),
                }

                # Construct Heatmap if >= 2 columns
                if len(numeric_cols) >= 2:
                    sub_cols = numeric_cols[:6]
                    z_matrix: List[List[float]] = []
                    for c1 in sub_cols:
                        row_vals = []
                        for c2 in sub_cols:
                            if c1 == c2:
                                row_vals.append(1.0)
                            else:
                                pair = next((p for p in corr_pairs if (p["col1"] == c1 and p["col2"] == c2) or (p["col1"] == c2 and p["col2"] == c1)), None)
                                row_vals.append(pair["coefficient"] if pair else 0.0)
                        z_matrix.append(row_vals)

                    chart_response = ChartDataResponse(
                        dataset_id=dataset_id,
                        chart_type="heatmap",
                        title="Numeric Correlation Matrix",
                        x_label="Variables",
                        y_label="Variables",
                        series=[
                            {
                                "type": "heatmap",
                                "x": sub_cols,
                                "y": sub_cols,
                                "z": z_matrix,
                                "colorscale": [
                                    [0.0, "#EF4444"],
                                    [0.5, "#F8FAFC"],
                                    [1.0, "#4F46E5"],
                                ],
                                "zmin": -1.0,
                                "zmax": 1.0,
                            }
                        ],
                        metadata={"variables_count": len(sub_cols)},
                    )

            # 3. Summary Stats Execution
            elif intent == "summary_stats" and target_col:
                columns_used = [target_col]
                q_target = _quote(target_col)

                sql_query = f"""SELECT 
    COUNT({q_target}) AS count_val,
    AVG({q_target}) AS avg_val,
    MIN({q_target}) AS min_val,
    MAX({q_target}) AS max_val,
    STDDEV({q_target}) AS std_val 
FROM read_parquet('{parquet_literal}') 
WHERE {q_target} IS NOT NULL"""

                res_df = con.execute(sql_query).df()
                r = res_df.iloc[0]
                stats_dict = {
                    "count": int(r["count_val"]),
                    "avg": _safe_float(r["avg_val"]),
                    "min": _safe_float(r["min_val"]),
                    "max": _safe_float(r["max_val"]),
                    "std": _safe_float(r["std_val"]),
                }

                table_columns = ["Metric", "Value"]
                table_column_types = ["string", "float"]
                rows = [
                    ["Total Non-Null Count", stats_dict["count"]],
                    ["Average (Mean)", stats_dict["avg"]],
                    ["Minimum", stats_dict["min"]],
                    ["Maximum", stats_dict["max"]],
                    ["Standard Deviation", stats_dict["std"]],
                ]

                assumptions.append(f"Descriptive statistics computed directly over column '{target_col}'.")
                limitations.append("Excluded null records from statistical metrics.")

                results_summary = {
                    "stats": stats_dict,
                    "rows": rows,
                    "total_rows": len(rows),
                    "target_column": target_col,
                }

            # 4. Categorical Aggregation / Extremes / Chart Request Execution
            elif (intent in ("aggregation_by_category", "extremes_ranking", "chart_request") or (group_col and target_col)) and group_col and target_col:
                columns_used = [group_col, target_col]
                q_group = _quote(group_col)
                q_target = _quote(target_col)

                sql_query = f"""SELECT 
    {q_group} AS category, 
    {agg}({q_target}) AS metric_val 
FROM read_parquet('{parquet_literal}') 
WHERE {q_group} IS NOT NULL AND {q_target} IS NOT NULL 
GROUP BY {q_group} 
ORDER BY metric_val {sort_order} 
LIMIT {limit}"""

                res_df = con.execute(sql_query).df()
                rows = [[str(r[0]), _safe_float(r[1])] for r in res_df.itertuples(index=False)]

                table_columns = [group_col, f"{agg.upper()} of {target_col}"]
                table_column_types = ["string", "float"]

                assumptions.append(f"Grouped by categorical column '{group_col}' and computed '{agg}' on numeric column '{target_col}'.")
                assumptions.append(f"Ordered results in {sort_order.upper()} sequence (top {limit} displayed).")
                limitations.append("Excluded records containing null category or metric values.")

                results_summary = {
                    "rows": rows,
                    "total_rows": len(rows),
                    "target_column": target_col,
                    "group_column": group_col,
                    "aggregation": agg,
                }

                # Construct Bar Chart
                if rows:
                    chart_response = ChartDataResponse(
                        dataset_id=dataset_id,
                        chart_type="bar",
                        title=f"{agg.capitalize()} of {target_col} by {group_col}",
                        x_label=group_col,
                        y_label=f"{agg.capitalize()} of {target_col}",
                        series=[
                            {
                                "type": "bar",
                                "name": target_col,
                                "x": [r[0] for r in rows],
                                "y": [r[1] for r in rows],
                                "marker": {"color": "#4F46E5"},
                            }
                        ],
                        metadata={"points_returned": len(rows), "aggregation": agg},
                    )

            # 5. General Overview Execution (Fallback)
            else:
                top_col = numeric_cols[0] if numeric_cols else meta.columns[0].name
                columns_used = [top_col]
                q_col = _quote(top_col)

                sql_query = f"""SELECT 
    {q_col} AS sampled_value, 
    COUNT(*) AS frequency 
FROM read_parquet('{parquet_literal}') 
WHERE {q_col} IS NOT NULL 
GROUP BY sampled_value 
ORDER BY frequency DESC 
LIMIT {limit}"""

                res_df = con.execute(sql_query).df()
                rows = [[str(r[0]), int(r[1])] for r in res_df.itertuples(index=False)]

                table_columns = [top_col, "Observation Count"]
                table_column_types = ["string", "integer"]

                assumptions.append(f"Summarized frequency distribution for top column '{top_col}'.")
                results_summary = {"rows": rows, "total_rows": len(rows), "target_column": top_col}

        except Exception as e:
            logger.error(f"DuckDB query execution failure: {e}")
            return NLQueryResponse(
                query_id=query_id,
                question=clean_question,
                intent=intent,
                status="error",
                answer=f"An error occurred while executing the calculation: {str(e)}",
                assumptions=assumptions,
                limitations=["Query execution error encountered."],
                follow_up_suggestions=cls.suggest_questions(session_id, dataset_id)[:3],
            )
        finally:
            con.close()

        # --- Phase 5: Result Validation ---
        if not rows:
            return NLQueryResponse(
                query_id=query_id,
                question=clean_question,
                intent=intent,
                status="success",
                answer="The calculation executed successfully, but no matching non-null rows were found in the dataset.",
                sql_query=sql_query,
                columns_used=columns_used,
                aggregation_used=agg,
                table_data=TableData(
                    columns=table_columns,
                    column_types=table_column_types,
                    rows=[],
                    total_rows=0,
                ),
                chart=None,
                assumptions=assumptions,
                limitations=["No non-null data points found for specified columns."],
                follow_up_suggestions=cls.suggest_questions(session_id, dataset_id)[:3],
            )

        # --- Phase 6: Natural Language Explanation ---
        explanation = await provider.explain_results(clean_question, plan, results_summary)

        # Build final response
        return NLQueryResponse(
            query_id=query_id,
            question=clean_question,
            intent=intent,
            status="success",
            answer=explanation,
            sql_query=sql_query,
            columns_used=columns_used,
            aggregation_used=agg,
            table_data=TableData(
                columns=table_columns,
                column_types=table_column_types,
                rows=rows,
                total_rows=len(rows),
            ),
            chart=chart_response,
            assumptions=assumptions,
            limitations=limitations,
            follow_up_suggestions=cls.suggest_questions(session_id, dataset_id)[:3],
        )
