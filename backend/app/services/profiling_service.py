import json
import math
import re
from datetime import datetime
from pathlib import Path
from typing import Any, List, Optional, Set, Tuple

import duckdb
import numpy as np
import pandas as pd
from fastapi import HTTPException, status

from app.core.logging import logger
from app.models.schemas import (
    CategoricalFrequency,
    CategoricalStats,
    ColumnProfile,
    ColumnQualityWarning,
    DatasetProfileResponse,
    DatetimeStats,
    HistogramBin,
    NumericStats,
    QualityWarning,
)
from app.services.file_service import FileService


def safe_float(val: Any) -> Optional[float]:
    """Safely casts a value to a rounded float, returning None if NaN, Inf, or invalid."""
    if val is None or pd.isna(val):
        return None
    try:
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return None
        return round(f, 4)
    except (ValueError, TypeError):
        return None


def format_memory_size(bytes_val: int) -> str:
    """Formats raw byte count into human-readable memory representation."""
    if bytes_val < 1024:
        return f"{bytes_val} B"
    elif bytes_val < 1024 * 1024:
        return f"{bytes_val / 1024:.1f} KB"
    elif bytes_val < 1024 * 1024 * 1024:
        return f"{bytes_val / (1024 * 1024):.2f} MB"
    else:
        return f"{bytes_val / (1024 * 1024 * 1024):.2f} GB"


class ProfilingService:
    @classmethod
    def get_profile(
        cls, session_id: str, dataset_id: str, force_refresh: bool = False
    ) -> DatasetProfileResponse:
        """
        Computes or loads cached exploratory data profiling metrics for a dataset.
        Enforces session isolation and read-only access to underlying Parquet data.
        """
        # Validates session ownership and dataset existence
        meta = FileService.get_dataset(session_id, dataset_id)
        dataset_dir = FileService.get_dataset_dir(session_id, dataset_id)
        parquet_path = FileService.get_dataset_parquet_path(session_id, dataset_id)
        cache_name = "profile_cleaned.json" if parquet_path.name == "data_cleaned.parquet" else "profile.json"
        profile_cache_path = dataset_dir / cache_name

        # Return cached profile if available and not forcing refresh
        if not force_refresh and profile_cache_path.exists():
            try:
                with open(profile_cache_path, "r", encoding="utf-8") as f:
                    cached_data = json.load(f)
                    return DatasetProfileResponse(**cached_data)
            except Exception as e:
                logger.warning(f"Failed to read cached profile for {dataset_id}, recalculating: {e}")

        if not parquet_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Parquet data store for dataset '{dataset_id}' not found.",
            )

        # Read-only ingestion from Apache Parquet store
        try:
            escaped_parquet = str(parquet_path).replace("\\", "/")
            con = duckdb.connect(":memory:")
            df = con.execute(f"SELECT * FROM read_parquet('{escaped_parquet}')").df()
            con.close()
        except Exception:
            try:
                df = pd.read_parquet(parquet_path)
            except Exception as e:
                logger.error(f"Failed to read parquet data for profiling {dataset_id}: {e}")
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Unable to load dataset for profiling analysis.",
                )

        row_count = int(len(df))
        column_count = int(len(df.columns))
        total_cells = row_count * column_count
        total_missing_cells = int(df.isna().sum().sum()) if row_count > 0 else 0

        completeness_pct = (
            round((1.0 - (total_missing_cells / total_cells)) * 100.0, 2)
            if total_cells > 0
            else 100.0
        )

        duplicate_rows_count = int(df.duplicated().sum()) if row_count > 0 else 0
        duplicate_rows_pct = (
            round((duplicate_rows_count / row_count) * 100.0, 2)
            if row_count > 0
            else 0.0
        )

        memory_bytes = int(df.memory_usage(deep=True).sum()) if row_count > 0 else 0
        memory_human = format_memory_size(memory_bytes)
        file_size_bytes = parquet_path.stat().st_size

        column_profiles: List[ColumnProfile] = []
        all_null_cols: List[str] = []
        constant_cols: List[str] = []
        high_missing_cols: List[str] = []

        for col_name in df.columns:
            series = df[col_name]
            col_prof = cls._profile_column(series, col_name, row_count)
            column_profiles.append(col_prof)

            # Accumulate quality indicators
            for warn in col_prof.warnings:
                if warn.code == "ALL_NULL":
                    all_null_cols.append(col_name)
                elif warn.code == "CONSTANT_COLUMN":
                    constant_cols.append(col_name)
                elif warn.code == "HIGH_MISSING":
                    high_missing_cols.append(col_name)

        # Dataset-level warnings
        dataset_warnings: List[QualityWarning] = []
        if duplicate_rows_count > 0:
            dataset_warnings.append(
                QualityWarning(
                    code="DUPLICATE_ROWS",
                    level="warning" if duplicate_rows_pct > 5.0 else "info",
                    title="Duplicate Rows Detected",
                    message=f"{duplicate_rows_count} duplicate row(s) found ({duplicate_rows_pct}% of total records).",
                    affected_columns=[],
                )
            )

        if completeness_pct < 80.0:
            dataset_warnings.append(
                QualityWarning(
                    code="HIGH_DATASET_MISSING",
                    level="warning",
                    title="Significant Missing Data",
                    message=f"Overall dataset completeness is {completeness_pct}%. {total_missing_cells} cells are empty.",
                    affected_columns=high_missing_cols,
                )
            )

        if all_null_cols:
            dataset_warnings.append(
                QualityWarning(
                    code="ALL_NULL_COLUMNS",
                    level="critical",
                    title="All-Null Columns Present",
                    message=f"{len(all_null_cols)} column(s) contain 100% missing values.",
                    affected_columns=all_null_cols,
                )
            )

        if constant_cols:
            dataset_warnings.append(
                QualityWarning(
                    code="CONSTANT_COLUMNS",
                    level="warning",
                    title="Zero-Variance Constant Columns",
                    message=f"{len(constant_cols)} column(s) have identical non-null values across all rows.",
                    affected_columns=constant_cols,
                )
            )

        # Health score calculation (0 - 100)
        health_score = 100.0
        health_score -= (100.0 - completeness_pct) * 0.4
        health_score -= min(25.0, duplicate_rows_pct * 1.5)
        health_score -= min(25.0, (len(all_null_cols) * 10.0) + (len(constant_cols) * 5.0))
        final_health_score = max(0, min(100, int(round(health_score))))

        profile_response = DatasetProfileResponse(
            dataset_id=dataset_id,
            name=meta.name,
            row_count=row_count,
            column_count=column_count,
            total_cells=total_cells,
            total_missing_cells=total_missing_cells,
            completeness_percentage=completeness_pct,
            duplicate_rows_count=duplicate_rows_count,
            duplicate_rows_percentage=duplicate_rows_pct,
            memory_footprint_bytes=memory_bytes,
            memory_footprint_human=memory_human,
            file_size_bytes=file_size_bytes,
            health_score=final_health_score,
            columns=column_profiles,
            warnings=dataset_warnings,
            generated_at=datetime.utcnow().isoformat(),
        )

        # Write to cache
        try:
            with open(profile_cache_path, "w", encoding="utf-8") as f:
                f.write(profile_response.model_dump_json(indent=2))
        except Exception as e:
            logger.warning(f"Failed to cache profile for {dataset_id}: {e}")

        return profile_response

    @classmethod
    def _profile_column(
        cls, series: pd.Series, col_name: str, total_rows: int
    ) -> ColumnProfile:
        """Profiles a single column, generating statistics, classifications, and quality flags."""
        valid_series = series.dropna()
        non_null_count = int(len(valid_series))
        null_count = int(series.isna().sum())
        null_pct = round((null_count / total_rows) * 100.0, 2) if total_rows > 0 else 0.0
        distinct_count = int(valid_series.nunique())
        unique_ratio = (
            round(distinct_count / non_null_count, 4) if non_null_count > 0 else 0.0
        )

        # Determine physical type and semantic classification
        inferred_type, semantic_type, is_heuristic = cls._classify_column(
            series, valid_series, col_name, non_null_count, distinct_count, unique_ratio
        )

        warnings: List[ColumnQualityWarning] = []
        if non_null_count == 0:
            warnings.append(
                ColumnQualityWarning(
                    code="ALL_NULL",
                    level="critical",
                    message="Column contains 100% missing values (0 non-null records).",
                )
            )
        elif null_pct > 20.0:
            warnings.append(
                ColumnQualityWarning(
                    code="HIGH_MISSING",
                    level="warning",
                    message=f"High missingness: {null_pct}% of entries are empty.",
                )
            )

        if non_null_count > 1 and distinct_count == 1:
            warnings.append(
                ColumnQualityWarning(
                    code="CONSTANT_COLUMN",
                    level="warning",
                    message="Zero variance: all non-null values are identical.",
                )
            )

        numeric_stats: Optional[NumericStats] = None
        categorical_stats: Optional[CategoricalStats] = None
        datetime_stats: Optional[DatetimeStats] = None

        if semantic_type in ("numeric", "id") and non_null_count > 0:
            numeric_stats = cls._compute_numeric_stats(
                valid_series, non_null_count, null_count, null_pct, distinct_count, warnings
            )

        if (
            semantic_type in ("categorical", "text", "boolean", "id")
            or distinct_count <= 50
        ) and non_null_count > 0:
            categorical_stats = cls._compute_categorical_stats(
                valid_series, non_null_count, null_count, null_pct, distinct_count, unique_ratio, semantic_type, warnings
            )

        if (semantic_type == "datetime" or inferred_type == "datetime") and non_null_count > 0:
            datetime_stats = cls._compute_datetime_stats(
                valid_series, non_null_count, null_count, null_pct, distinct_count
            )

        return ColumnProfile(
            name=str(col_name),
            inferred_type=inferred_type,
            semantic_type=semantic_type,
            is_heuristic=is_heuristic,
            row_count=total_rows,
            non_null_count=non_null_count,
            null_count=null_count,
            null_percentage=null_pct,
            distinct_count=distinct_count,
            unique_ratio=unique_ratio,
            warnings=warnings,
            numeric_stats=numeric_stats,
            categorical_stats=categorical_stats,
            datetime_stats=datetime_stats,
        )

    @classmethod
    def _classify_column(
        cls,
        series: pd.Series,
        valid_series: pd.Series,
        col_name: str,
        non_null_count: int,
        distinct_count: int,
        unique_ratio: float,
    ) -> Tuple[str, str, bool]:
        """
        Classifies physical and semantic data types.
        Distinguishes guaranteed schema types from heuristic deductions.
        """
        if non_null_count == 0:
            return "string", "unknown", False

        # Guaranteed boolean
        if pd.api.types.is_bool_dtype(series):
            return "boolean", "boolean", False

        # Guaranteed datetime
        if pd.api.types.is_datetime64_any_dtype(series):
            return "datetime", "datetime", False

        # Guaranteed numeric
        if pd.api.types.is_numeric_dtype(series):
            inferred = "integer" if pd.api.types.is_integer_dtype(series) else "float"
            # Check if this integer acts as an identifier / key
            is_id_name = bool(
                re.search(r"(^id$|_id$|^id_|^code$|_code$|^uuid$|^key$)", col_name.lower())
            )
            if is_id_name and distinct_count == non_null_count and non_null_count > 5:
                return inferred, "id", True
            return inferred, "numeric", False

        # String / Object types: check heuristics
        sample = valid_series.head(50)

        # 1. Check if string values are date-like
        if len(sample) > 0:
            first_val_str = str(sample.iloc[0]).strip()
            if len(first_val_str) >= 8 and any(sep in first_val_str for sep in ["-", "/", ":"]):
                try:
                    parsed_sample = pd.to_datetime(sample, errors="coerce")
                    valid_dt_count = parsed_sample.notna().sum()
                    if valid_dt_count >= len(sample) * 0.8:
                        years = parsed_sample.dropna().dt.year
                        if ((years >= 1800) & (years <= 2200)).all():
                            return "string", "datetime", True
                except Exception:
                    pass

        # 2. Check if string values represent boolean flags
        val_samples_lower: Set[str] = {
            str(v).strip().lower() for v in sample.unique()
        }
        if (
            val_samples_lower.issubset(
                {"true", "false", "0", "1", "yes", "no", "t", "f", "y", "n"}
            )
            and distinct_count <= 2
        ):
            return "string", "boolean", True

        # 3. Check if string values are numeric (e.g., numbers stored as strings)
        try:
            num_check = pd.to_numeric(sample, errors="coerce")
            if num_check.notna().sum() >= len(sample) * 0.95:
                # Confirm with full series
                full_num = pd.to_numeric(valid_series, errors="coerce")
                if full_num.notna().sum() >= non_null_count * 0.95:
                    return "string", "numeric", True
        except Exception:
            pass

        # 4. Identifier vs Categorical vs Free Text
        is_id_name = bool(
            re.search(r"(^id$|_id$|^id_|^code$|_code$|^uuid$|^key$)", col_name.lower())
        )
        if is_id_name and distinct_count == non_null_count and non_null_count > 5:
            return "string", "id", True

        if distinct_count <= 50 or (unique_ratio < 0.3 and distinct_count <= 200):
            return "string", "categorical", True

        return "string", "text", True

    @classmethod
    def _compute_numeric_stats(
        cls,
        valid_series: pd.Series,
        non_null_count: int,
        null_count: int,
        null_pct: float,
        distinct_count: int,
        warnings: List[ColumnQualityWarning],
    ) -> NumericStats:
        """Computes comprehensive descriptive statistics and distribution bins for numeric columns."""
        num_s = pd.to_numeric(valid_series, errors="coerce").dropna()
        if len(num_s) == 0:
            return NumericStats(
                count=0,
                null_count=null_count,
                null_percentage=null_pct,
            )

        mean_val = safe_float(num_s.mean())
        std_val = safe_float(num_s.std(ddof=1)) if len(num_s) > 1 else 0.0
        min_val = safe_float(num_s.min())
        max_val = safe_float(num_s.max())
        q25_val = safe_float(num_s.quantile(0.25))
        median_val = safe_float(num_s.median())
        q75_val = safe_float(num_s.quantile(0.75))

        iqr_val = (
            safe_float(q75_val - q25_val)
            if (q75_val is not None and q25_val is not None)
            else None
        )

        skew_val = safe_float(num_s.skew()) if len(num_s) >= 3 else 0.0

        # Outlier calculation via 1.5x IQR rule
        outliers_count = 0
        outliers_pct = 0.0
        if iqr_val is not None and q25_val is not None and q75_val is not None:
            lower_bound = q25_val - 1.5 * iqr_val
            upper_bound = q75_val + 1.5 * iqr_val
            outliers_mask = (num_s < lower_bound) | (num_s > upper_bound)
            outliers_count = int(outliers_mask.sum())
            outliers_pct = round((outliers_count / len(num_s)) * 100.0, 2)

            if outliers_pct > 5.0:
                warnings.append(
                    ColumnQualityWarning(
                        code="HIGH_OUTLIERS",
                        level="warning",
                        message=f"Outlier concentration: {outliers_pct}% of values lie outside 1.5x IQR bounds.",
                    )
                )

        if skew_val is not None and abs(skew_val) > 1.5:
            warnings.append(
                ColumnQualityWarning(
                    code="HIGH_SKEWNESS",
                    level="info",
                    message=f"Distribution is noticeably skewed (skewness = {skew_val}).",
                )
            )

        zeros_count = int((num_s == 0).sum())
        zeros_pct = round((zeros_count / len(num_s)) * 100.0, 2)
        if zeros_pct > 50.0:
            warnings.append(
                ColumnQualityWarning(
                    code="HIGH_ZEROS",
                    level="info",
                    message=f"High zero concentration: {zeros_pct}% of values are exactly zero.",
                )
            )

        negatives_count = int((num_s < 0).sum())
        negatives_pct = round((negatives_count / len(num_s)) * 100.0, 2)

        # Histogram distribution generation (10 bins)
        histogram: List[HistogramBin] = []
        if min_val is not None and max_val is not None:
            if min_val == max_val or distinct_count == 1:
                histogram.append(
                    HistogramBin(
                        bin_start=min_val,
                        bin_end=max_val,
                        count=len(num_s),
                    )
                )
            else:
                bin_count = min(10, max(2, distinct_count))
                counts, bin_edges = np.histogram(num_s, bins=bin_count)
                for i in range(len(counts)):
                    histogram.append(
                        HistogramBin(
                            bin_start=safe_float(bin_edges[i]) or 0.0,
                            bin_end=safe_float(bin_edges[i + 1]) or 0.0,
                            count=int(counts[i]),
                        )
                    )

        return NumericStats(
            count=len(num_s),
            null_count=null_count,
            null_percentage=null_pct,
            mean=mean_val,
            std=std_val,
            min=min_val,
            max=max_val,
            q25=q25_val,
            median=median_val,
            q75=q75_val,
            iqr=iqr_val,
            skewness=skew_val,
            outliers_count=outliers_count,
            outliers_percentage=outliers_pct,
            zeros_count=zeros_count,
            zeros_percentage=zeros_pct,
            negatives_count=negatives_count,
            negatives_percentage=negatives_pct,
            histogram=histogram,
        )

    @classmethod
    def _compute_categorical_stats(
        cls,
        valid_series: pd.Series,
        non_null_count: int,
        null_count: int,
        null_pct: float,
        distinct_count: int,
        unique_ratio: float,
        semantic_type: str,
        warnings: List[ColumnQualityWarning],
    ) -> CategoricalStats:
        """Computes frequency distributions for categorical, boolean, and text columns."""
        val_counts = valid_series.astype(str).value_counts()
        top_values = [
            CategoricalFrequency(
                value=str(val)[:120],
                count=int(cnt),
                percentage=round((int(cnt) / non_null_count) * 100.0, 2),
            )
            for val, cnt in val_counts.head(10).items()
        ]

        if semantic_type in ("categorical", "text") and distinct_count > 50 and unique_ratio > 0.8:
            warnings.append(
                ColumnQualityWarning(
                    code="HIGH_CARDINALITY",
                    level="info",
                    message="High cardinality: unique values approach record count.",
                )
            )

        return CategoricalStats(
            count=non_null_count,
            null_count=null_count,
            null_percentage=null_pct,
            distinct_count=distinct_count,
            unique_ratio=unique_ratio,
            top_values=top_values,
        )

    @classmethod
    def _compute_datetime_stats(
        cls,
        valid_series: pd.Series,
        non_null_count: int,
        null_count: int,
        null_pct: float,
        distinct_count: int,
    ) -> DatetimeStats:
        """Extracts temporal boundaries and durations for date/time columns."""
        dt_s = pd.to_datetime(valid_series, errors="coerce").dropna()
        if len(dt_s) == 0:
            return DatetimeStats(
                count=0,
                null_count=null_count,
                null_percentage=null_pct,
                distinct_count=distinct_count,
            )

        min_dt = dt_s.min()
        max_dt = dt_s.max()
        duration_days = (max_dt - min_dt).days

        return DatetimeStats(
            count=len(dt_s),
            null_count=null_count,
            null_percentage=null_pct,
            distinct_count=int(dt_s.nunique()),
            min_date=min_dt.isoformat() if hasattr(min_dt, "isoformat") else str(min_dt),
            max_date=max_dt.isoformat() if hasattr(max_dt, "isoformat") else str(max_dt),
            duration_days=duration_days,
        )
