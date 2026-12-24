import json
import math
import re
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import duckdb
import numpy as np
import pandas as pd
from fastapi import HTTPException, status

from app.core.logging import logger
from app.models.schemas import (
    ApplyCleaningRequest,
    CleaningHistoryResponse,
    CleaningOperationRecord,
    CleanStepRequest,
    CleanToggleResponse,
    QualityAssessmentResponse,
    QualityIssue,
    QualityScoreBreakdown,
)
from app.services.file_service import FileService, save_df_to_parquet


BLANK_EQUIVALENTS = {
    "",
    " ",
    "  ",
    "   ",
    "none",
    "nan",
    "null",
    "n/a",
    "na",
    "undefined",
    "-",
    "--",
    "?",
}


def _safe_float(val: Any) -> Optional[float]:
    if val is None or pd.isna(val):
        return None
    try:
        f = float(val)
        return None if (math.isnan(f) or math.isinf(f)) else round(f, 4)
    except (ValueError, TypeError):
        return None


class CleaningService:
    @classmethod
    def get_dataset_df(
        cls, session_id: str, dataset_id: str, use_cleaned: bool = False
    ) -> Tuple[pd.DataFrame, Path]:
        """Loads dataset as pandas DataFrame from either raw or cleaned Parquet."""
        dataset_dir = FileService.get_dataset_dir(session_id, dataset_id)
        cleaned_path = dataset_dir / "data_cleaned.parquet"
        raw_path = dataset_dir / "data.parquet"

        target_path = cleaned_path if (use_cleaned and cleaned_path.exists()) else raw_path
        if not target_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Parquet store for dataset '{dataset_id}' not found.",
            )

        try:
            con = duckdb.connect(":memory:")
            escaped_path = str(target_path).replace("\\", "/")
            df = con.execute(f"SELECT * FROM read_parquet('{escaped_path}')").df()
            con.close()
            return df, target_path
        except Exception:
            try:
                df = pd.read_parquet(target_path)
                return df, target_path
            except Exception as e:
                logger.error(f"Failed to read parquet store for {dataset_id}: {e}")
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Failed to load dataset parquet store.",
                )

    @classmethod
    def assess_quality(
        cls, session_id: str, dataset_id: str, use_cleaned: bool = False
    ) -> QualityAssessmentResponse:
        """
        Performs comprehensive data-quality assessment across all quality dimensions:
        missing/blank values, duplicates, whitespace, casing, text numbers, date parsing,
        constant/empty columns, outliers, and ambiguous values.
        """
        meta = FileService.get_dataset(session_id, dataset_id)
        dataset_dir = FileService.get_dataset_dir(session_id, dataset_id)
        cleaned_path = dataset_dir / "data_cleaned.parquet"
        has_cleaned = cleaned_path.exists()

        df, active_path = cls.get_dataset_df(session_id, dataset_id, use_cleaned=use_cleaned)
        version_label = "cleaned" if (use_cleaned and has_cleaned) else "raw"

        row_count = int(len(df))
        col_count = int(len(df.columns))
        total_cells = row_count * col_count

        issues: List[QualityIssue] = []

        if row_count == 0 or col_count == 0:
            breakdown = QualityScoreBreakdown(
                base_score=100.0,
                final_score=100 if row_count == 0 and col_count == 0 else 0,
                formula_explanation="Dataset is empty.",
            )
            return QualityAssessmentResponse(
                dataset_id=dataset_id,
                dataset_name=meta.name,
                version=version_label,
                total_rows=0,
                total_columns=col_count,
                total_cells=0,
                quality_score=breakdown.final_score,
                score_breakdown=breakdown,
                issues=[
                    QualityIssue(
                        id="empty_dataset",
                        category="ambiguous_values",
                        severity="critical",
                        title="Empty Dataset",
                        description="The dataset contains zero rows or columns.",
                        can_auto_clean=False,
                        recommended_action="Upload a dataset with valid rows.",
                    )
                ],
                has_cleaned_version=has_cleaned,
                evaluated_at=datetime.utcnow().isoformat(),
            )

        # 1. Missing & Blank Values
        total_missing_cells = 0
        cols_with_missing: List[str] = []
        for col in df.columns:
            s = df[col]
            null_count = int(s.isna().sum())
            if s.dtype == object:
                # Count string blank representations
                str_s = s.dropna().astype(str).str.strip().str.lower()
                blank_matches = int(str_s.isin(BLANK_EQUIVALENTS).sum())
                null_count += blank_matches

            if null_count > 0:
                total_missing_cells += null_count
                cols_with_missing.append(col)
                pct = round((null_count / row_count) * 100.0, 2)
                issues.append(
                    QualityIssue(
                        id=f"missing_{col}",
                        category="missing_values",
                        severity="critical" if pct > 40.0 else ("warning" if pct > 10.0 else "info"),
                        column=col,
                        title=f"Missing Values in '{col}'",
                        description=f"{null_count} cell(s) ({pct}%) are missing, empty, or placeholder blanks.",
                        affected_count=null_count,
                        affected_percentage=pct,
                        can_auto_clean=pct < 60.0,
                        recommended_action="Impute with column median (numeric) or mode/Unknown (categorical)." if pct < 60.0 else "Consider dropping column due to excessive missingness.",
                    )
                )

        # 2. Exact Duplicate Rows
        duplicate_count = int(df.duplicated().sum())
        duplicate_pct = round((duplicate_count / row_count) * 100.0, 2)
        if duplicate_count > 0:
            issues.append(
                QualityIssue(
                    id="duplicate_rows",
                    category="duplicate_rows",
                    severity="warning" if duplicate_pct > 5.0 else "info",
                    title="Exact Duplicate Rows",
                    description=f"{duplicate_count} exact duplicate row(s) detected ({duplicate_pct}% of total records).",
                    affected_count=duplicate_count,
                    affected_percentage=duplicate_pct,
                    can_auto_clean=True,
                    recommended_action="Remove duplicate rows while preserving the first occurrence.",
                )
            )

        # 3. Leading / Trailing Whitespace
        whitespace_cols_count = 0
        total_whitespace_cells = 0
        for col in df.columns:
            s = df[col]
            if s.dtype == object:
                non_null = s.dropna().astype(str)
                has_whitespace = non_null[non_null != non_null.str.strip()]
                ws_count = len(has_whitespace)
                if ws_count > 0:
                    whitespace_cols_count += 1
                    total_whitespace_cells += ws_count
                    pct = round((ws_count / row_count) * 100.0, 2)
                    sample = [f"'{v}'" for v in has_whitespace.head(3).tolist()]
                    issues.append(
                        QualityIssue(
                            id=f"whitespace_{col}",
                            category="whitespace",
                            severity="info",
                            column=col,
                            title=f"Untrimmed Whitespace in '{col}'",
                            description=f"{ws_count} cell(s) ({pct}%) contain leading or trailing spaces.",
                            affected_count=ws_count,
                            affected_percentage=pct,
                            can_auto_clean=True,
                            recommended_action="Trim surrounding whitespace.",
                            sample_values=sample,
                        )
                    )

        # 4. Inconsistent Category Casing
        inconsistent_casing_cols = 0
        for col in df.columns:
            s = df[col]
            if s.dtype == object:
                non_null = s.dropna().astype(str).str.strip()
                if len(non_null) > 0:
                    unique_raw = set(non_null.unique())
                    unique_lower = {v.lower(): v for v in unique_raw}
                    # If lowercased count is strictly less than raw unique count, case variance exists!
                    if len(unique_lower) < len(unique_raw):
                        diff_count = len(unique_raw) - len(unique_lower)
                        inconsistent_casing_cols += 1
                        # Group examples
                        grouped: Dict[str, List[str]] = {}
                        for item in unique_raw:
                            grouped.setdefault(item.lower(), []).append(item)
                        variants = [f"[{', '.join(v)}]" for k, v in grouped.items() if len(v) > 1][:3]
                        issues.append(
                            QualityIssue(
                                id=f"casing_{col}",
                                category="inconsistent_casing",
                                severity="warning",
                                column=col,
                                title=f"Inconsistent Casing in '{col}'",
                                description=f"Found {diff_count} category variance(s) differing only in letter case.",
                                affected_count=diff_count,
                                affected_percentage=round((diff_count / len(unique_raw)) * 100.0, 2),
                                can_auto_clean=True,
                                recommended_action="Normalize values to Title Case.",
                                sample_values=variants,
                            )
                        )

        # 5. Numeric Values Stored as Text
        text_number_cols = 0
        for col in df.columns:
            s = df[col]
            if s.dtype == object:
                non_null = s.dropna().astype(str).str.strip()
                non_blank = non_null[~non_null.str.lower().isin(BLANK_EQUIVALENTS)]
                if len(non_blank) >= 3:
                    # Strip currency symbols and commas
                    cleaned_s = non_blank.str.replace(r"[\$,€,£,₹,%]", "", regex=True).str.strip()
                    parsed = pd.to_numeric(cleaned_s, errors="coerce")
                    valid_numeric_count = int(parsed.notna().sum())
                    if valid_numeric_count > 0 and (valid_numeric_count / len(non_blank)) >= 0.70:
                        text_number_cols += 1
                        pct = round((valid_numeric_count / len(non_blank)) * 100.0, 2)
                        issues.append(
                            QualityIssue(
                                id=f"text_number_{col}",
                                category="text_numbers",
                                severity="warning",
                                column=col,
                                title=f"Numeric Column Stored as Text in '{col}'",
                                description=f"{valid_numeric_count} of {len(non_blank)} values ({pct}%) are formatted numbers with currency or percentage signs.",
                                affected_count=valid_numeric_count,
                                affected_percentage=pct,
                                can_auto_clean=True,
                                recommended_action="Strip currency/percent symbols and cast column to numeric float.",
                                sample_values=non_blank.head(3).tolist(),
                            )
                        )

        # 6. Date / Time Parsing Issues
        for col in df.columns:
            s = df[col]
            if s.dtype == object:
                c_lower = col.lower()
                is_date_col = any(k in c_lower for k in ["date", "time", "created", "updated", "timestamp", "year", "month"])
                if is_date_col:
                    non_null = s.dropna().astype(str).str.strip()
                    if len(non_null) > 0:
                        parsed_dates = pd.to_datetime(non_null, errors="coerce", format="mixed")
                        unparseable = int(parsed_dates.isna().sum())
                        if unparseable > 0:
                            pct = round((unparseable / len(non_null)) * 100.0, 2)
                            issues.append(
                                QualityIssue(
                                    id=f"date_parse_{col}",
                                    category="date_parsing",
                                    severity="warning",
                                    column=col,
                                    title=f"Unparseable Dates in '{col}'",
                                    description=f"{unparseable} date/time value(s) ({pct}%) could not be parsed into standardized ISO timestamps.",
                                    affected_count=unparseable,
                                    affected_percentage=pct,
                                    can_auto_clean=False,
                                    recommended_action="Review and standardize date strings or convert unparseable entries to null.",
                                    sample_values=non_null[parsed_dates.isna()].head(3).tolist(),
                                )
                            )

        # 7. Constant & Nearly Empty Columns
        for col in df.columns:
            s = df[col]
            null_count = int(s.isna().sum())
            if s.dtype == object:
                str_s = s.dropna().astype(str).str.strip().str.lower()
                null_count += int(str_s.isin(BLANK_EQUIVALENTS).sum())

            null_pct = round((null_count / row_count) * 100.0, 2)
            if null_pct >= 90.0:
                issues.append(
                    QualityIssue(
                        id=f"empty_col_{col}",
                        category="high_missing",
                        severity="critical",
                        column=col,
                        title=f"Nearly Empty Column '{col}'",
                        description=f"Column is {null_pct}% empty ({null_count} missing rows).",
                        affected_count=null_count,
                        affected_percentage=null_pct,
                        can_auto_clean=False,
                        recommended_action="Consider dropping column or collecting additional source data.",
                    )
                )
            else:
                non_null_unique = s.dropna().nunique()
                if non_null_unique == 1:
                    issues.append(
                        QualityIssue(
                            id=f"constant_col_{col}",
                            category="constant_columns",
                            severity="warning",
                            column=col,
                            title=f"Zero-Variance Constant Column '{col}'",
                            description=f"Column has identical value '{s.dropna().iloc[0]}' across all valid rows.",
                            affected_count=row_count,
                            affected_percentage=100.0,
                            can_auto_clean=False,
                            recommended_action="Constant columns provide zero analytical variance. Consider excluding from analysis.",
                        )
                    )

        # 8. Potential Outliers (Labelled for review)
        outlier_cols_count = 0
        for col in df.columns:
            s = df[col]
            if pd.api.types.is_numeric_dtype(s):
                valid = s.dropna()
                if len(valid) >= 5:
                    q25 = float(valid.quantile(0.25))
                    q75 = float(valid.quantile(0.75))
                    iqr = q75 - q25
                    if iqr > 0:
                        lower_fence = q25 - 1.5 * iqr
                        upper_fence = q75 + 1.5 * iqr
                        outliers = valid[(valid < lower_fence) | (valid > upper_fence)]
                        outlier_count = len(outliers)
                        if outlier_count > 0:
                            outlier_cols_count += 1
                            pct = round((outlier_count / len(valid)) * 100.0, 2)
                            sample_extremes = [str(round(v, 2)) for v in outliers.head(3).tolist()]
                            issues.append(
                                QualityIssue(
                                    id=f"outlier_{col}",
                                    category="outliers",
                                    severity="info",
                                    column=col,
                                    title=f"Potential Outliers in '{col}'",
                                    description=f"{outlier_count} observation(s) ({pct}%) exceed Tukey IQR bounds [{round(lower_fence, 2)}, {round(upper_fence, 2)}]. Labelled for review.",
                                    affected_count=outlier_count,
                                    affected_percentage=pct,
                                    can_auto_clean=True,
                                    recommended_action="Optionally Winsorize (cap at fences) or retain if genuine high-value transactions.",
                                    sample_values=sample_extremes,
                                )
                            )

        # 9. Documented Quality Score Calculation
        overall_missing_pct = (total_missing_cells / total_cells) * 100.0 if total_cells > 0 else 0.0
        deduction_missing = min(40.0, overall_missing_pct * 0.5)
        deduction_duplicates = min(20.0, duplicate_pct * 1.5)
        deduction_whitespace = min(15.0, (total_whitespace_cells / total_cells) * 100.0 * 0.5) if total_cells > 0 else 0.0
        deduction_casing = min(10.0, inconsistent_casing_cols * 3.0)
        deduction_types = min(10.0, text_number_cols * 4.0)
        deduction_outliers = min(5.0, outlier_cols_count * 1.5)

        final_score = int(round(max(0.0, min(100.0, 100.0 - (
            deduction_missing +
            deduction_duplicates +
            deduction_whitespace +
            deduction_casing +
            deduction_types +
            deduction_outliers
        )))))

        formula_text = (
            "Score = 100 - (missing_deduction: 0.5 * %missing [max 40]) "
            "- (duplicate_deduction: 1.5 * %duplicates [max 20]) "
            "- (whitespace_deduction [max 15]) "
            "- (casing_deduction [max 10]) "
            "- (type_deduction [max 10]) "
            "- (outlier_deduction [max 5])"
        )

        breakdown = QualityScoreBreakdown(
            base_score=100.0,
            completeness_deduction=round(deduction_missing, 2),
            duplicate_deduction=round(deduction_duplicates, 2),
            whitespace_deduction=round(deduction_whitespace, 2),
            inconsistent_casing_deduction=round(deduction_casing, 2),
            type_issue_deduction=round(deduction_types, 2),
            outlier_deduction=round(deduction_outliers, 2),
            final_score=final_score,
            formula_explanation=formula_text,
        )

        # Load history summary if exists
        cleaning_history = cls.get_cleaning_history(session_id, dataset_id)

        return QualityAssessmentResponse(
            dataset_id=dataset_id,
            dataset_name=meta.name,
            version=version_label,
            total_rows=row_count,
            total_columns=col_count,
            total_cells=total_cells,
            quality_score=final_score,
            score_breakdown=breakdown,
            issues=issues,
            has_cleaned_version=has_cleaned,
            cleaning_summary={
                "total_operations": cleaning_history.total_operations,
                "last_cleaned_at": cleaning_history.last_cleaned_at,
                "quality_score_before": cleaning_history.quality_score_before,
                "quality_score_after": cleaning_history.quality_score_after,
            } if has_cleaned else None,
            evaluated_at=datetime.utcnow().isoformat(),
        )

    @classmethod
    def apply_auto_cleaning(
        cls, session_id: str, dataset_id: str, req: ApplyCleaningRequest
    ) -> CleaningHistoryResponse:
        """
        Executes a safe, non-destructive automated cleaning pipeline.
        Writes transformed dataset to data_cleaned.parquet, preserving raw data.parquet.
        Logs every operation in cleaning_history.json.
        """
        meta = FileService.get_dataset(session_id, dataset_id)
        dataset_dir = FileService.get_dataset_dir(session_id, dataset_id)
        raw_path = dataset_dir / "data.parquet"
        cleaned_path = dataset_dir / "data_cleaned.parquet"
        history_path = dataset_dir / "cleaning_history.json"
        active_version_file = dataset_dir / "active_version.txt"

        # Baseline assessment
        initial_assessment = cls.assess_quality(session_id, dataset_id, use_cleaned=False)
        score_before = initial_assessment.quality_score

        # Load fresh raw data (never mutate data.parquet)
        df_raw, _ = cls.get_dataset_df(session_id, dataset_id, use_cleaned=False)
        df = df_raw.copy()

        rows_initial = int(len(df))
        cols_initial = int(len(df.columns))
        missing_cells_initial = int(df.isna().sum().sum())

        operations: List[CleaningOperationRecord] = []
        warnings: List[str] = []
        skipped: List[str] = []

        # Target columns restriction if specified
        target_cols = set(req.selected_columns) if req.selected_columns else set(df.columns)

        # 1. Whitespace Trimming
        if req.trim_whitespace:
            ws_cells = 0
            for col in df.columns:
                if col in target_cols and df[col].dtype == object:
                    mask = df[col].notna()
                    str_vals = df.loc[mask, col].astype(str)
                    trimmed = str_vals.str.strip()
                    diff = int((str_vals != trimmed).sum())
                    if diff > 0:
                        df.loc[mask, col] = trimmed
                        ws_cells += diff
            if ws_cells > 0:
                operations.append(
                    CleaningOperationRecord(
                        step_id=f"step_{uuid.uuid4().hex[:6]}",
                        timestamp=datetime.utcnow().isoformat(),
                        action="trim_whitespace",
                        details=f"Trimmed leading and trailing whitespace across text columns ({ws_cells} cell(s) trimmed).",
                        cells_affected=ws_cells,
                    )
                )

        # 2. Normalize Blank Equivalents to None
        if req.normalize_blanks:
            normalized_count = 0
            for col in df.columns:
                if col in target_cols and df[col].dtype == object:
                    str_s = df[col].astype(str).str.strip().str.lower()
                    match_mask = str_s.isin(BLANK_EQUIVALENTS)
                    n_match = int(match_mask.sum())
                    if n_match > 0:
                        df.loc[match_mask, col] = None
                        normalized_count += n_match
            if normalized_count > 0:
                operations.append(
                    CleaningOperationRecord(
                        step_id=f"step_{uuid.uuid4().hex[:6]}",
                        timestamp=datetime.utcnow().isoformat(),
                        action="normalize_blanks",
                        details=f"Normalized {normalized_count} placeholder blank/empty string(s) to true nulls.",
                        cells_affected=normalized_count,
                    )
                )

        # 3. Drop Exact Duplicates
        if req.drop_duplicates:
            dups_before = int(df.duplicated().sum())
            if dups_before > 0:
                df = df.drop_duplicates(keep="first").reset_index(drop=True)
                dups_removed = dups_before
                operations.append(
                    CleaningOperationRecord(
                        step_id=f"step_{uuid.uuid4().hex[:6]}",
                        timestamp=datetime.utcnow().isoformat(),
                        action="drop_duplicates",
                        rows_affected=dups_removed,
                        details=f"Removed {dups_removed} exact duplicate row(s), keeping first occurrence.",
                    )
                )

        # 4. Standardize Casing for Categories
        if req.standardize_casing:
            casing_changes = 0
            for col in df.columns:
                if col in target_cols and df[col].dtype == object:
                    non_null = df[col].dropna().astype(str).str.strip()
                    if len(non_null) > 0:
                        unique_raw = set(non_null.unique())
                        unique_lower = {v.lower(): v for v in unique_raw}
                        # If case collisions exist
                        if len(unique_lower) < len(unique_raw):
                            # Map to Title Case
                            mapping = {v: v.title() for v in unique_raw}
                            df[col] = df[col].map(lambda x: mapping.get(str(x).strip(), x) if pd.notna(x) else None)
                            casing_changes += (len(unique_raw) - len(unique_lower))
            if casing_changes > 0:
                operations.append(
                    CleaningOperationRecord(
                        step_id=f"step_{uuid.uuid4().hex[:6]}",
                        timestamp=datetime.utcnow().isoformat(),
                        action="standardize_casing",
                        details=f"Standardized inconsistent category letter casing to Title Case across affected categorical columns.",
                        cells_affected=casing_changes,
                    )
                )

        # 5. Coerce Numeric Strings (e.g. "$1,250.00" or "45%")
        if req.coerce_numeric_strings:
            coerced_cols: List[str] = []
            for col in df.columns:
                if col in target_cols and df[col].dtype == object:
                    non_null = df[col].dropna().astype(str).str.strip()
                    if len(non_null) >= 3:
                        cleaned_str = non_null.str.replace(r"[\$,€,£,₹,%]", "", regex=True).str.strip()
                        parsed = pd.to_numeric(cleaned_str, errors="coerce")
                        if int(parsed.notna().sum()) / len(non_null) >= 0.85:
                            # Apply coercion
                            df[col] = pd.to_numeric(df[col].astype(str).str.replace(r"[\$,€,£,₹,%]", "", regex=True).str.strip(), errors="coerce")
                            coerced_cols.append(col)
            if coerced_cols:
                operations.append(
                    CleaningOperationRecord(
                        step_id=f"step_{uuid.uuid4().hex[:6]}",
                        timestamp=datetime.utcnow().isoformat(),
                        action="coerce_numeric",
                        details=f"Coerced formatted numeric string(s) to numerical floats in column(s): {', '.join(coerced_cols)}.",
                        column=", ".join(coerced_cols),
                    )
                )

        # 6. Missing Value Imputation
        if req.impute_missing:
            imputed_cells = 0
            for col in df.columns:
                if col in target_cols:
                    null_mask = df[col].isna()
                    null_count = int(null_mask.sum())
                    if null_count > 0 and (null_count / len(df)) < 0.60:
                        if pd.api.types.is_numeric_dtype(df[col]):
                            if req.numeric_impute_strategy == "median":
                                med_val = float(df[col].dropna().median())
                                df.loc[null_mask, col] = med_val
                                imputed_cells += null_count
                            elif req.numeric_impute_strategy == "mean":
                                mean_val = float(df[col].dropna().mean())
                                df.loc[null_mask, col] = mean_val
                                imputed_cells += null_count
                            elif req.numeric_impute_strategy == "zero":
                                df.loc[null_mask, col] = 0.0
                                imputed_cells += null_count
                        elif df[col].dtype == object:
                            if req.categorical_impute_strategy in ("mode_or_unknown", "mode"):
                                mode_s = df[col].dropna().mode()
                                if not mode_s.empty and (len(df[col].dropna()) > 0) and ((df[col] == mode_s[0]).sum() / len(df[col].dropna())) >= 0.40:
                                    df.loc[null_mask, col] = mode_s[0]
                                    imputed_cells += null_count
                                else:
                                    df.loc[null_mask, col] = "Unknown"
                                    imputed_cells += null_count
                            elif req.categorical_impute_strategy == "unknown":
                                df.loc[null_mask, col] = "Unknown"
                                imputed_cells += null_count
                    elif null_count > 0:
                        skipped.append(f"Skipped imputing '{col}': missingness ({round((null_count / len(df))*100, 1)}%) exceeds 60% threshold.")

            if imputed_cells > 0:
                operations.append(
                    CleaningOperationRecord(
                        step_id=f"step_{uuid.uuid4().hex[:6]}",
                        timestamp=datetime.utcnow().isoformat(),
                        action="impute_missing",
                        details=f"Imputed {imputed_cells} missing cell(s) using strategy (numeric: {req.numeric_impute_strategy}, categorical: {req.categorical_impute_strategy}).",
                        cells_affected=imputed_cells,
                    )
                )

        # 7. Outlier Winsorizing (Optional)
        if req.handle_outliers and req.outlier_strategy == "winsorize":
            winsorized_count = 0
            for col in df.columns:
                if col in target_cols and pd.api.types.is_numeric_dtype(df[col]):
                    valid = df[col].dropna()
                    if len(valid) >= 10:
                        q25 = float(valid.quantile(0.25))
                        q75 = float(valid.quantile(0.75))
                        iqr = q75 - q25
                        if iqr > 0:
                            lower = q25 - 1.5 * iqr
                            upper = q75 + 1.5 * iqr
                            outlier_mask = (df[col] < lower) | (df[col] > upper)
                            n_out = int(outlier_mask.sum())
                            if n_out > 0:
                                df[col] = df[col].clip(lower=lower, upper=upper)
                                winsorized_count += n_out
            if winsorized_count > 0:
                operations.append(
                    CleaningOperationRecord(
                        step_id=f"step_{uuid.uuid4().hex[:6]}",
                        timestamp=datetime.utcnow().isoformat(),
                        action="winsorize_outliers",
                        details=f"Capped {winsorized_count} extreme outlier values to Tukey 1.5*IQR fences (Winsorization).",
                        cells_affected=winsorized_count,
                    )
                )

        # Save cleaned dataset to data_cleaned.parquet using high-performance DuckDB
        save_df_to_parquet(df, cleaned_path)
        active_version_file.write_text("cleaned", encoding="utf-8")

        # Invalidate profile cache so profile reflects cleaned data when requested
        cleaned_profile_cache = dataset_dir / "profile_cleaned.json"
        if cleaned_profile_cache.exists():
            cleaned_profile_cache.unlink()

        # Compute post-cleaning metrics & score
        post_assessment = cls.assess_quality(session_id, dataset_id, use_cleaned=True)
        score_after = post_assessment.quality_score

        history_obj = CleaningHistoryResponse(
            dataset_id=dataset_id,
            has_cleaned_version=True,
            active_version="cleaned",
            last_cleaned_at=datetime.utcnow().isoformat(),
            total_operations=len(operations),
            original_metrics={
                "row_count": rows_initial,
                "column_count": cols_initial,
                "missing_cells": missing_cells_initial,
            },
            cleaned_metrics={
                "row_count": int(len(df)),
                "column_count": int(len(df.columns)),
                "missing_cells": int(df.isna().sum().sum()),
            },
            quality_score_before=score_before,
            quality_score_after=score_after,
            operations=operations,
            warnings=warnings,
            skipped_operations=skipped,
        )

        with open(history_path, "w", encoding="utf-8") as f:
            json.dump(history_obj.model_dump(), f, indent=2)

        return history_obj

    @classmethod
    def get_cleaning_history(
        cls, session_id: str, dataset_id: str
    ) -> CleaningHistoryResponse:
        """Loads persistent cleaning history or returns default empty history."""
        dataset_dir = FileService.get_dataset_dir(session_id, dataset_id)
        history_path = dataset_dir / "cleaning_history.json"
        cleaned_path = dataset_dir / "data_cleaned.parquet"
        active_version_file = dataset_dir / "active_version.txt"

        active_ver = "raw"
        if active_version_file.exists():
            try:
                active_ver = active_version_file.read_text(encoding="utf-8").strip() or "raw"
            except Exception:
                pass

        if history_path.exists():
            try:
                with open(history_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    data["active_version"] = active_ver
                    return CleaningHistoryResponse(**data)
            except Exception as e:
                logger.warning(f"Failed to read cleaning history for {dataset_id}: {e}")

        meta = FileService.get_dataset(session_id, dataset_id)
        return CleaningHistoryResponse(
            dataset_id=dataset_id,
            has_cleaned_version=cleaned_path.exists(),
            active_version=active_ver,
            total_operations=0,
            original_metrics={
                "row_count": meta.row_count,
                "column_count": meta.column_count,
                "missing_cells": sum(c.null_count for c in meta.columns),
            },
            operations=[],
        )

    @classmethod
    def toggle_version(
        cls, session_id: str, dataset_id: str, version: str
    ) -> CleanToggleResponse:
        """Toggles the active dataset version between 'raw' and 'cleaned'."""
        if version not in ("raw", "cleaned"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Version must be either 'raw' or 'cleaned'.",
            )

        dataset_dir = FileService.get_dataset_dir(session_id, dataset_id)
        cleaned_path = dataset_dir / "data_cleaned.parquet"
        if version == "cleaned" and not cleaned_path.exists():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No cleaned version exists for this dataset. Please run cleaning first.",
            )

        active_version_file = dataset_dir / "active_version.txt"
        active_version_file.write_text(version, encoding="utf-8")

        return CleanToggleResponse(
            dataset_id=dataset_id,
            active_version=version,
            message=f"Active dataset version successfully switched to '{version}'.",
        )

    @classmethod
    def revert_cleaning(
        cls, session_id: str, dataset_id: str
    ) -> CleanToggleResponse:
        """Reverts the dataset back to its original raw version and purges cleaned files."""
        dataset_dir = FileService.get_dataset_dir(session_id, dataset_id)
        cleaned_path = dataset_dir / "data_cleaned.parquet"
        history_path = dataset_dir / "cleaning_history.json"
        active_version_file = dataset_dir / "active_version.txt"

        if cleaned_path.exists():
            try:
                cleaned_path.unlink()
            except Exception as e:
                logger.warning(f"Failed to unlink cleaned parquet {cleaned_path}: {e}")

        if history_path.exists():
            try:
                history_path.unlink()
            except Exception as e:
                logger.warning(f"Failed to unlink cleaning history {history_path}: {e}")

        active_version_file.write_text("raw", encoding="utf-8")

        return CleanToggleResponse(
            dataset_id=dataset_id,
            active_version="raw",
            message="Cleaned dataset version removed. Restored to raw original data.",
        )
