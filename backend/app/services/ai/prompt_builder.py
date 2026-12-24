import re
from typing import Any, Dict, List


class PromptBuilder:
    """
    Constructs privacy-preserving prompts for AI providers.
    Enforces the privacy rule: only table schemas and aggregate summaries are packaged,
    NEVER raw user rows or cells. Sanitizes inputs against prompt injection.
    """

    @staticmethod
    def sanitize_input(text: str, max_length: int = 500) -> str:
        """Sanitizes user query to strip control characters and prevent prompt injection."""
        if not text:
            return ""
        # Truncate
        sanitized = text[:max_length].strip()
        # Remove null bytes or control characters
        sanitized = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", sanitized)
        # Neutralize common prompt injection marker sequences
        sanitized = sanitized.replace("```", "'''")
        return sanitized

    @staticmethod
    def build_interpretation_prompt(question: str, schema_info: Dict[str, Any]) -> Dict[str, str]:
        """
        Builds system and user prompts for interpreting the question into an AnalysisPlan.
        """
        clean_question = PromptBuilder.sanitize_input(question)
        dataset_name = schema_info.get("name", "dataset")
        row_count = schema_info.get("row_count", 0)
        columns: List[Dict[str, Any]] = schema_info.get("columns", [])

        column_descriptions = []
        for col in columns:
            name = col.get("name", "")
            dtype = col.get("inferred_type", "string")
            null_count = col.get("null_count", 0)
            column_descriptions.append(
                f"- \"{name}\" ({dtype}, null_count={null_count})"
            )

        cols_str = "\n".join(column_descriptions)

        system_prompt = (
            "You are an analytical assistant for InsightAI. Your job is to interpret user analytical questions "
            "into a structured JSON plan for DuckDB execution. You DO NOT generate SQL, Python, or shell code.\n"
            "STRICT PRIVACY & ACCURACY RULES:\n"
            "1. You only know the dataset schema provided below. Do not assume or hallucinate columns.\n"
            "2. If the user asks something impossible with this schema, set intent to 'unsupported' or 'ambiguous'.\n"
            "3. If a question is ambiguous, specify 'ambiguous' and provide the ambiguity_reason.\n"
            "4. Return ONLY a valid JSON object matching the requested schema with NO markdown fences."
        )

        user_prompt = f"""Dataset Name: {dataset_name}
Total Rows: {row_count}
Available Columns:
{cols_str}

User Question: "{clean_question}"

Return a JSON object with:
{{
  "intent": "aggregation_by_category" | "temporal_trend" | "correlation" | "summary_stats" | "extremes_ranking" | "chart_request" | "general_overview" | "ambiguous" | "unsupported",
  "target_column": "<name of numeric column to measure or aggregate, or null>",
  "group_column": "<name of categorical/discrete column to group by, or null>",
  "date_column": "<name of datetime column for time series, or null>",
  "aggregation": "sum" | "avg" | "count" | "min" | "max" | "median" | "none",
  "time_granularity": "month" | "year" | "day" | null,
  "sort_order": "desc" | "asc",
  "limit": 10,
  "chart_type": "bar" | "line" | "scatter" | "heatmap" | "pie" | "box" | null,
  "confidence": 0.0 to 1.0,
  "reasoning": "brief explanation of mapping",
  "ambiguity_reason": "if ambiguous or unsupported, explain why"
}}"""

        return {
            "system": system_prompt,
            "user": user_prompt,
        }

    @staticmethod
    def build_explanation_prompt(
        question: str,
        plan: Dict[str, Any],
        results_summary: Dict[str, Any]
    ) -> Dict[str, str]:
        """
        Builds system and user prompts to explain verified calculation findings in plain English.
        """
        clean_question = PromptBuilder.sanitize_input(question)

        system_prompt = (
            "You are an analytical communicator for InsightAI. You explain data findings clearly, accurately, "
            "and concisely to business users. State the main finding first, reference the exact computed numbers, "
            "and note any assumptions or exclusions. Never invent numbers not present in the results summary."
        )

        user_prompt = f"""User Question: "{clean_question}"
Analysis Plan:
- Intent: {plan.get('intent')}
- Target Column: {plan.get('target_column')}
- Group Column: {plan.get('group_column')}
- Aggregation: {plan.get('aggregation')}

Verified Results Summary:
{results_summary}

Please provide a clear, concise 2-3 sentence natural language explanation answering the question directly based ONLY on the verified results above."""

        return {
            "system": system_prompt,
            "user": user_prompt,
        }
