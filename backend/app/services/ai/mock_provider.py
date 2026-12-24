import re
from typing import Any, Dict, List, Optional
from app.services.ai.base import AIProvider
from app.services.ai.prompt_builder import PromptBuilder


class MockProvider(AIProvider):
    """
    Deterministic offline analytical interpreter and natural language explainer.
    Executes rule-based NLP extraction and template-driven explanations.
    Guarantees 100% offline functionality without external API keys.
    """

    async def interpret_question(self, question: str, schema_info: Dict[str, Any]) -> Dict[str, Any]:
        clean_q = PromptBuilder.sanitize_input(question).lower()
        columns: List[Dict[str, Any]] = schema_info.get("columns", [])

        numeric_cols = [c["name"] for c in columns if c.get("inferred_type") in ("integer", "float")]
        categorical_cols = [c["name"] for c in columns if c.get("inferred_type") in ("string", "boolean")]
        datetime_cols = [c["name"] for c in columns if c.get("inferred_type") == "datetime"]

        # Helper to find best matching column in question
        def find_column(candidates: List[str]) -> Optional[str]:
            # Exact or word boundary match first
            for col in candidates:
                col_clean = col.lower().replace("_", " ")
                # Check direct or token match
                if col.lower() in clean_q or col_clean in clean_q:
                    return col
            # Synonyms matching
            synonyms = {
                "sales": ["revenue", "turnover", "income", "amount", "spend", "sales"],
                "profit": ["margin", "gain", "earnings", "net", "profit"],
                "cost": ["expense", "price", "spending", "cost"],
                "region": ["area", "location", "territory", "geography", "country", "zone", "region"],
                "category": ["segment", "type", "class", "department", "group", "category"],
                "date": ["time", "period", "month", "year", "day", "order date", "date"],
            }
            for col in candidates:
                col_lower = col.lower()
                for key, syns in synonyms.items():
                    if key in col_lower:
                        for syn in syns:
                            if syn in clean_q:
                                return col
            return None

        # Check for unsupported command requests (e.g. modify, delete, code execution)
        destructive_terms = ["delete", "drop", "truncate", "remove", "update", "insert", "alter", "write a python", "write script", "hack"]
        if any(term in clean_q for term in destructive_terms):
            return {
                "intent": "unsupported",
                "target_column": None,
                "group_column": None,
                "date_column": None,
                "aggregation": "none",
                "time_granularity": None,
                "sort_order": "desc",
                "limit": 10,
                "chart_type": None,
                "confidence": 0.95,
                "reasoning": "Data modification or code execution is not permitted.",
                "ambiguity_reason": "InsightAI provides read-only analytical queries over your dataset and cannot alter or delete rows.",
            }

        # 1. Correlation Analysis Intent
        if any(kw in clean_q for kw in ["correlat", "relation", "relationship", "associated"]):
            if len(numeric_cols) < 2:
                return {
                    "intent": "ambiguous",
                    "target_column": None,
                    "group_column": None,
                    "date_column": None,
                    "aggregation": "none",
                    "time_granularity": None,
                    "sort_order": "desc",
                    "limit": 10,
                    "chart_type": None,
                    "confidence": 0.85,
                    "reasoning": "Correlation requires at least two numeric columns.",
                    "ambiguity_reason": f"This dataset only contains {len(numeric_cols)} numeric column(s). At least two numeric columns are required to calculate correlation.",
                }
            return {
                "intent": "correlation",
                "target_column": numeric_cols[0],
                "group_column": numeric_cols[1] if len(numeric_cols) > 1 else None,
                "date_column": None,
                "aggregation": "none",
                "time_granularity": None,
                "sort_order": "desc",
                "limit": 10,
                "chart_type": "heatmap",
                "confidence": 0.95,
                "reasoning": "Detected request for statistical correlation across numeric variables.",
                "ambiguity_reason": None,
            }

        # 2. Temporal Trend / Time Series Intent
        temporal_kws = ["trend", "trends", "monthly", "yearly", "annual", "daily", "over time", "by month", "by year", "history"]
        is_temporal = any(kw in clean_q for kw in temporal_kws) or ("month" in clean_q) or ("revenue" in clean_q and datetime_cols)

        if is_temporal or (datetime_cols and any(col.lower() in clean_q for col in datetime_cols)):
            date_col = find_column(datetime_cols) or (datetime_cols[0] if datetime_cols else None)
            target_col = find_column(numeric_cols) or (numeric_cols[0] if numeric_cols else None)

            if not date_col:
                # If user asked for trends but no datetime column exists
                if numeric_cols and categorical_cols:
                    # Fallback to category breakdown with trends context
                    return {
                        "intent": "aggregation_by_category",
                        "target_column": numeric_cols[0],
                        "group_column": categorical_cols[0],
                        "date_column": None,
                        "aggregation": "sum",
                        "time_granularity": None,
                        "sort_order": "desc",
                        "limit": 10,
                        "chart_type": "bar",
                        "confidence": 0.80,
                        "reasoning": "No datetime column found for temporal trends; falling back to top category breakdown.",
                        "ambiguity_reason": None,
                    }
                return {
                    "intent": "general_overview",
                    "target_column": numeric_cols[0] if numeric_cols else None,
                    "group_column": categorical_cols[0] if categorical_cols else None,
                    "date_column": None,
                    "aggregation": "count",
                    "time_granularity": None,
                    "sort_order": "desc",
                    "limit": 10,
                    "chart_type": None,
                    "confidence": 0.75,
                    "reasoning": "No datetime column detected for time-series trend.",
                    "ambiguity_reason": None,
                }

            if not target_col:
                # Count over time
                return {
                    "intent": "temporal_trend",
                    "target_column": date_col,
                    "group_column": None,
                    "date_column": date_col,
                    "aggregation": "count",
                    "time_granularity": "month",
                    "sort_order": "asc",
                    "limit": 50,
                    "chart_type": "line",
                    "confidence": 0.90,
                    "reasoning": f"Tracking record count over time along '{date_col}'.",
                    "ambiguity_reason": None,
                }

            granularity = "year" if "yearly" in clean_q or "annual" in clean_q else "month"
            return {
                "intent": "temporal_trend",
                "target_column": target_col,
                "group_column": None,
                "date_column": date_col,
                "aggregation": "sum",
                "time_granularity": granularity,
                "sort_order": "asc",
                "limit": 50,
                "chart_type": "line",
                "confidence": 0.95,
                "reasoning": f"Tracking progression of '{target_col}' over '{date_col}' by {granularity}.",
                "ambiguity_reason": None,
            }

        # 3. Categorical Aggregation & Extremes (Highest, Lowest, Average by Category, Compare)
        ranking_kws = ["highest", "top", "max", "maximum", "best", "leading", "lowest", "bottom", "min", "minimum", "worst"]
        aggregation_kws = ["total", "sum", "average", "avg", "mean", "compare", "breakdown", "per", "by", "distribution", "chart"]

        has_ranking = any(kw in clean_q for kw in ranking_kws)
        has_aggregation = any(kw in clean_q for kw in aggregation_kws)

        target_col = find_column(numeric_cols)
        # Check if user specifically requested an aggregation on a specific column (even non-numeric or exact column)
        target_match = re.search(r'\b(?:sum of|total of|average of|avg of|mean of)\s+([a-zA-Z0-9_]+)', clean_q)
        if target_match:
            term = target_match.group(1).strip()
            all_cols = [c["name"] for c in columns]
            for col in all_cols:
                if term == col.lower() or term in col.lower() or col.lower() in term:
                    target_col = col
                    break
            else:
                if term not in ("all", "rows", "the", "records"):
                    target_col = term

        group_col = find_column(categorical_cols)

        # Detect explicit "by <term>" or "which <term>"
        by_match = re.search(r'\b(?:by|per|across|which|for each|group by)\s+([a-zA-Z0-9_]+)', clean_q)
        if by_match:
            term = by_match.group(1).strip()
            # If term matches candidate
            for col in categorical_cols:
                if term in col.lower() or col.lower() in term:
                    group_col = col
                    break
            else:
                # User asked to group by a term that is not in categorical_cols
                if term not in ("total", "sum", "average", "sales", "revenue", "profit", "cost", "quantity"):
                    group_col = term

        # Only apply default fallback if the question explicitly asks for ranking or comparison
        if not group_col and (has_ranking or "compare" in clean_q or "chart" in clean_q) and categorical_cols:
            group_col = categorical_cols[0]

        if not target_col and (has_ranking or has_aggregation) and numeric_cols:
            target_col = numeric_cols[0]

        # Determine aggregation operator
        agg = "sum"
        if "average" in clean_q or "avg" in clean_q or "mean" in clean_q:
            agg = "avg"
        elif "count" in clean_q or "how many" in clean_q or "number of" in clean_q:
            agg = "count"
        elif "min" in clean_q or "minimum" in clean_q or "lowest" in clean_q:
            agg = "min" if not has_ranking else "sum"
        elif "max" in clean_q or "maximum" in clean_q or "highest" in clean_q:
            agg = "sum"  # "highest total sales" -> sum(sales) ordered desc

        sort_order = "asc" if any(w in clean_q for w in ["lowest", "bottom", "min", "worst"]) else "desc"

        # Determine chart type
        chart_type = "bar"
        if "pie" in clean_q:
            chart_type = "pie"
        elif "line" in clean_q:
            chart_type = "line"
        elif "scatter" in clean_q:
            chart_type = "scatter"

        # Check if question is purely about overall summary stats
        if ("average" in clean_q or "avg" in clean_q or "mean" in clean_q or "stats" in clean_q or "distribution" in clean_q) and not by_match and target_col:
            return {
                "intent": "summary_stats",
                "target_column": target_col,
                "group_column": None,
                "date_column": None,
                "aggregation": agg,
                "time_granularity": None,
                "sort_order": "desc",
                "limit": 10,
                "chart_type": "box",
                "confidence": 0.90,
                "reasoning": f"Summary statistics requested for numeric column '{target_col}'.",
                "ambiguity_reason": None,
            }

        # If both target and group column are identified
        if target_col and group_col:
            intent = "extremes_ranking" if has_ranking else "aggregation_by_category"
            return {
                "intent": intent,
                "target_column": target_col,
                "group_column": group_col,
                "date_column": None,
                "aggregation": agg,
                "time_granularity": None,
                "sort_order": sort_order,
                "limit": 10,
                "chart_type": chart_type,
                "confidence": 0.92,
                "reasoning": f"Aggregating '{target_col}' ({agg}) grouped by categorical dimension '{group_col}'.",
                "ambiguity_reason": None,
            }

        # Explicit Overview
        if any(w in clean_q for w in ["overview", "summary of dataset", "describe dataset", "summarize dataset", "what are the main trends in this dataset"]):
            return {
                "intent": "general_overview",
                "target_column": target_col,
                "group_column": group_col,
                "date_column": datetime_cols[0] if datetime_cols else None,
                "aggregation": "sum" if target_col else "count",
                "time_granularity": None,
                "sort_order": "desc",
                "limit": 10,
                "chart_type": "bar" if target_col and group_col else None,
                "confidence": 0.85,
                "reasoning": "General dataset overview requested.",
                "ambiguity_reason": None,
            }

        # Ambiguous Question
        return {
            "intent": "ambiguous",
            "target_column": None,
            "group_column": None,
            "date_column": None,
            "aggregation": "none",
            "time_granularity": None,
            "sort_order": "desc",
            "limit": 10,
            "chart_type": None,
            "confidence": 0.50,
            "reasoning": "Could not map question to specific columns or supported analytical operations.",
            "ambiguity_reason": f"I couldn't identify specific columns to analyze from your question. Available columns are: {', '.join([c['name'] for c in columns])}. Please specify what metric or category you would like to inspect.",
        }

    async def explain_results(
        self,
        question: str,
        plan: Dict[str, Any],
        results_summary: Dict[str, Any]
    ) -> str:
        intent = plan.get("intent", "")
        target_col = plan.get("target_column")
        group_col = plan.get("group_column")
        date_col = plan.get("date_column")
        agg = plan.get("aggregation", "sum")
        rows = results_summary.get("rows", [])
        total_rows = results_summary.get("total_rows", 0)

        if not rows:
            return "The analysis executed successfully, but no matching records were found with non-null values."

        def fmt_val(v: Any) -> str:
            if isinstance(v, (int, float)):
                if abs(v) >= 1_000_000:
                    return f"{v:,.2f}"
                elif isinstance(v, float):
                    return f"{v:,.2f}"
                return f"{v:,}"
            return str(v)

        if intent in ("extremes_ranking", "aggregation_by_category"):
            top_category = rows[0][0]
            top_value = fmt_val(rows[0][1])
            second_info = f", followed by '{rows[1][0]}' ({fmt_val(rows[1][1])})" if len(rows) > 1 else ""

            if plan.get("sort_order") == "asc":
                return (
                    f"Based on the analysis, the lowest {agg} {target_col} across {group_col} is "
                    f"'{top_category}' with {top_value}{second_info}. "
                    f"A total of {total_rows} categories were analyzed."
                )
            return (
                f"The category with the highest total {target_col} is '{top_category}' "
                f"with a {agg} of {top_value}{second_info}. "
                f"Overall, {total_rows} distinct categories were evaluated."
            )

        elif intent == "temporal_trend":
            first_period = rows[0][0]
            last_period = rows[-1][0]
            first_val = rows[0][1]
            last_val = rows[-1][1]

            trend_dir = "an upward" if last_val > first_val else ("a downward" if last_val < first_val else "a steady")
            pct_change = ""
            if first_val and first_val != 0:
                diff_pct = ((last_val - first_val) / abs(first_val)) * 100
                pct_change = f" ({diff_pct:+.1f}% change)"

            return (
                f"Tracking {target_col} over time from {first_period} to {last_period} reveals "
                f"{trend_dir} trajectory{pct_change}, starting at {fmt_val(first_val)} and concluding at {fmt_val(last_val)}. "
                f"Evaluated across {len(rows)} chronological periods."
            )

        elif intent == "correlation":
            corrs = results_summary.get("correlations", [])
            if corrs:
                strongest = corrs[0]
                pair = f"'{strongest['col1']}' and '{strongest['col2']}'"
                coef = strongest["coefficient"]
                direction = "strong positive" if coef >= 0.7 else ("strong negative" if coef <= -0.7 else ("moderate" if abs(coef) >= 0.4 else "weak"))
                return (
                    f"Correlation analysis reveals a {direction} correlation of {coef:.3f} between {pair}. "
                    f"In total, {len(corrs)} numeric relationship pairs were evaluated."
                )
            return "Correlation analysis calculated pairwise relationships across all numeric variables in the dataset."

        elif intent == "summary_stats":
            stats = results_summary.get("stats", {})
            avg_str = fmt_val(stats.get("avg", 0))
            min_str = fmt_val(stats.get("min", 0))
            max_str = fmt_val(stats.get("max", 0))
            return (
                f"Descriptive analysis for '{target_col}' indicates an average of {avg_str}, "
                f"with values spanning from a minimum of {min_str} to a maximum of {max_str} "
                f"across {stats.get('count', 0):,} records."
            )

        elif intent == "general_overview":
            return (
                f"Dataset overview computed across {total_rows:,} records. "
                f"Key categorical and numerical relationships have been summarized in the table and chart below."
            )

        return f"Analysis complete for question: '{question}'. Found {total_rows} matching records."
