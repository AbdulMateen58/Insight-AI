import math
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import duckdb
import numpy as np
import pandas as pd
from fastapi import HTTPException, status

from app.core.logging import logger
from app.models.schemas import (
    ChartDataResponse,
    CorrelationMatrixResponse,
    CorrelationPair,
    CorrelationRequest,
    EvaluationMetrics,
    ForecastPoint,
    ForecastRequest,
    ForecastResponse,
    GroupMetric,
    GroupSummaryRequest,
    GroupSummaryResponse,
    HistoricalPoint,
    StatisticalTestResult,
    TrendAnalysisRequest,
    TrendAnalysisResponse,
    TrendDataPoint,
    TrendMetrics,
)
from app.services.file_service import FileService


# --- Numerical & Statistical Distribution Primitives ---

def _safe_float(val: Any, decimals: int = 4) -> Optional[float]:
    """Sanitizes floats for strict JSON serialization, handling NaN, Inf, and NumPy types."""
    if val is None or pd.isna(val):
        return None
    try:
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return None
        return round(f, decimals)
    except (TypeError, ValueError):
        return None


def _betacf(a: float, b: float, x: float) -> float:
    """Evaluates continued fraction for regularized incomplete beta function."""
    MAXIT = 100
    EPS = 3.0e-7
    FPMIN = 1.0e-30
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < FPMIN:
        d = FPMIN
    d = 1.0 / d
    h = d
    for m in range(1, MAXIT + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < FPMIN:
            d = FPMIN
        c = 1.0 + aa / c
        if abs(c) < FPMIN:
            c = FPMIN
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < FPMIN:
            d = FPMIN
        c = 1.0 + aa / c
        if abs(c) < FPMIN:
            c = FPMIN
        d = 1.0 / d
        del_h = d * c
        h *= del_h
        if abs(del_h - 1.0) < EPS:
            break
    return h


def _ibeta(a: float, b: float, x: float) -> float:
    """Computes the regularized incomplete beta function I_x(a, b)."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(
        math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1.0 - x)
    )
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    else:
        return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def _t_p_value(t_stat: float, df: int) -> float:
    """Computes exact two-tailed p-value for Student's t-distribution with df degrees of freedom."""
    if df <= 0:
        return 1.0
    t2 = t_stat * t_stat
    x = df / (df + t2)
    p = _ibeta(df / 2.0, 0.5, x)
    return max(0.0, min(1.0, float(p)))


def _f_p_value(f_stat: float, df1: int, df2: int) -> float:
    """Computes exact p-value for F-distribution with df1, df2 degrees of freedom."""
    if f_stat <= 0.0 or df1 <= 0 or df2 <= 0:
        return 1.0
    x = df2 / (df2 + df1 * f_stat)
    p = _ibeta(df2 / 2.0, df1 / 2.0, x)
    return max(0.0, min(1.0, float(p)))


def _classify_correlation(r: float) -> Tuple[str, str]:
    """Returns qualitative strength and direction for correlation coefficient r."""
    abs_r = abs(r)
    if abs_r >= 0.8:
        strength = "Very Strong"
    elif abs_r >= 0.6:
        strength = "Strong"
    elif abs_r >= 0.4:
        strength = "Moderate"
    elif abs_r >= 0.2:
        strength = "Weak"
    else:
        strength = "Negligible"

    if r > 0.05:
        direction = "Positive"
    elif r < -0.05:
        direction = "Negative"
    else:
        direction = "Neutral"

    return strength, direction


class AnalysisService:
    """
    Advanced Analytics Service providing:
    - Pearson and Spearman correlation matrices with exact significance testing
    - Grouped summaries and between-groups hypothesis tests (ANOVA / Student's t-test)
    - OLS linear trend detection and rolling moving averages
    - Time-series forecasting with out-of-time evaluation (preventing data leakage) and 80%/95% confidence intervals
    """

    @classmethod
    def _load_dataset_df(cls, session_id: str, dataset_id: str) -> pd.DataFrame:
        """Loads dataset safely from Parquet using native DuckDB engine."""
        parquet_path = FileService.get_dataset_parquet_path(session_id, dataset_id)
        if not parquet_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Dataset '{dataset_id}' storage not found.",
            )
        escaped_parquet = str(parquet_path).replace("\\", "/")
        try:
            con = duckdb.connect(database=":memory:")
            df = con.execute(f"SELECT * FROM read_parquet('{escaped_parquet}')").df()
            con.close()
            return df
        except Exception as e:
            logger.error(f"Failed to read parquet table for dataset {dataset_id}: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Unable to read dataset data store for analytical computation.",
            )

    @classmethod
    def compute_correlation(
        cls, session_id: str, dataset_id: str, req: CorrelationRequest
    ) -> CorrelationMatrixResponse:
        """
        Computes Pearson or Spearman correlation matrix across numeric columns.
        Performs zero-variance checks, drops missing values pairwise or listwise,
        calculates exact two-tailed p-values, and generates a Plotly heatmap specification.
        """
        meta = FileService.get_dataset(session_id, dataset_id)
        df = cls._load_dataset_df(session_id, dataset_id)

        all_numeric_cols = [c.name for c in meta.columns if c.inferred_type in ("integer", "float")]

        # Determine target columns
        if req.columns and len(req.columns) > 0:
            target_cols = []
            for col in req.columns:
                if col not in df.columns:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Specified column '{col}' does not exist in dataset schema.",
                    )
                if col not in all_numeric_cols:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Specified column '{col}' is not numeric. Correlation requires numeric variables.",
                    )
                target_cols.append(col)
        else:
            target_cols = all_numeric_cols

        if len(target_cols) < 2:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Correlation analysis requires at least two numeric columns (found {len(target_cols)}).",
            )

        # Drop null values across target columns
        clean_df = df[target_cols].dropna()
        n_obs = int(len(clean_df))

        if n_obs < 3:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"At least 3 complete non-null rows are required for correlation calculation (found {n_obs}).",
            )

        # Detect and filter constant columns (std == 0)
        valid_cols = []
        constant_cols = []
        for c in target_cols:
            series = clean_df[c].astype(float)
            if series.std() == 0 or np.isnan(series.std()):
                constant_cols.append(c)
            else:
                valid_cols.append(c)

        if len(valid_cols) < 2:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Insufficient non-constant numeric columns. Columns {constant_cols} have zero variance "
                    "and cannot be correlated."
                ),
            )

        # Compute correlation matrix
        method = "spearman" if req.method.lower().strip() == "spearman" else "pearson"
        corr_matrix = clean_df[valid_cols].corr(method=method)

        # Construct pairs and p-values
        matrix_data: List[List[float]] = []
        all_pairs: List[CorrelationPair] = []

        for i, col1 in enumerate(valid_cols):
            row_vals: List[float] = []
            for j, col2 in enumerate(valid_cols):
                r_val = float(corr_matrix.iloc[i, j])
                r_clean = _safe_float(r_val) or 0.0
                row_vals.append(r_clean)

                if i < j:
                    # Calculate Student's t test statistic for correlation
                    df_deg = n_obs - 2
                    if abs(r_val) >= 1.0 or df_deg <= 0:
                        p_val = 0.0
                    else:
                        denom = math.sqrt(max(1.0e-12, 1.0 - r_val * r_val))
                        t_stat = r_val * math.sqrt(df_deg) / denom
                        p_val = _t_p_value(t_stat, df_deg)

                    strength, direction = _classify_correlation(r_val)
                    all_pairs.append(
                        CorrelationPair(
                            col1=col1,
                            col2=col2,
                            coefficient=r_clean,
                            abs_coefficient=round(abs(r_clean), 4),
                            strength=strength,
                            direction=direction,
                            p_value=round(p_val, 5),
                            significant=bool(p_val < 0.05),
                        )
                    )
            matrix_data.append(row_vals)

        # Sort pairs by absolute correlation strength
        all_pairs.sort(key=lambda p: p.abs_coefficient, reverse=True)
        top_pairs = all_pairs[:10]

        assumptions = [
            f"Evaluated {n_obs} non-null observations across {len(valid_cols)} numeric variables.",
            "Pearson correlation evaluates linear relationships; Spearman rank evaluates monotonic association.",
            "Statistical significance computed via Student's t-test with N-2 degrees of freedom.",
        ]
        limitations = [
            "Correlation does not imply causation: strong associations may arise from common confounding factors or shared trends.",
            "Extreme outliers or non-linear relationships may distort correlation coefficients.",
        ]
        if constant_cols:
            limitations.append(f"Excluded constant zero-variance column(s): {', '.join(constant_cols)}.")

        # Plotly Heatmap
        chart = ChartDataResponse(
            dataset_id=dataset_id,
            chart_type="heatmap",
            title=f"Numeric Correlation Heatmap ({method.capitalize()})",
            x_label="Variables",
            y_label="Variables",
            series=[
                {
                    "type": "heatmap",
                    "x": valid_cols,
                    "y": valid_cols,
                    "z": matrix_data,
                    "colorscale": [
                        [0.0, "#EF4444"],  # Red for negative
                        [0.5, "#F8FAFC"],  # White neutral
                        [1.0, "#4F46E5"],  # Indigo positive
                    ],
                    "zmin": -1.0,
                    "zmax": 1.0,
                    "colorbar": {"title": "r"},
                }
            ],
            metadata={"observations": n_obs, "method": method, "variables_count": len(valid_cols)},
        )

        return CorrelationMatrixResponse(
            dataset_id=dataset_id,
            method=method,
            columns=valid_cols,
            matrix=matrix_data,
            pairs=all_pairs,
            top_correlations=top_pairs,
            observations_count=n_obs,
            assumptions=assumptions,
            limitations=limitations,
            chart=chart,
        )

    @classmethod
    def compute_group_summary(
        cls, session_id: str, dataset_id: str, req: GroupSummaryRequest
    ) -> GroupSummaryResponse:
        """
        Computes grouped descriptive summaries (mean, std, median, min, max, IQR)
        and executes between-groups statistical hypothesis testing (ANOVA / Student's t-test).
        """
        meta = FileService.get_dataset(session_id, dataset_id)
        df = cls._load_dataset_df(session_id, dataset_id)

        col_dict = {c.name.lower(): c.name for c in meta.columns}
        g_col_key = req.group_column.lower().strip()
        t_col_key = req.target_column.lower().strip()

        if g_col_key not in col_dict:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Grouping column '{req.group_column}' does not exist in dataset.",
            )
        if t_col_key not in col_dict:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Target column '{req.target_column}' does not exist in dataset.",
            )

        g_col = col_dict[g_col_key]
        t_col = col_dict[t_col_key]

        # Verify target column is numeric
        target_meta = next(c for c in meta.columns if c.name == t_col)
        if target_meta.inferred_type not in ("integer", "float"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Target column '{t_col}' is {target_meta.inferred_type}; grouped summary comparison requires a continuous numeric variable.",
            )

        clean_df = df[[g_col, t_col]].dropna()
        clean_df[t_col] = pd.to_numeric(clean_df[t_col], errors="coerce")
        clean_df = clean_df.dropna()

        total_obs = int(len(clean_df))
        if total_obs < 3:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Insufficient non-null observations (found {total_obs}). Minimum 3 required.",
            )

        overall_mean = float(clean_df[t_col].mean())
        grouped = clean_df.groupby(g_col)
        unique_groups = list(grouped.groups.keys())

        if len(unique_groups) < 2:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Grouping column '{g_col}' must contain at least 2 distinct categories for comparative analysis.",
            )

        # Collect metrics for each group
        group_metrics: List[GroupMetric] = []
        group_arrays: List[np.ndarray] = []

        for g_val, g_data in grouped:
            vals = g_data[t_col].to_numpy(dtype=float)
            group_arrays.append(vals)
            cnt = len(vals)
            m = float(np.mean(vals))
            s = float(np.std(vals, ddof=1)) if cnt > 1 else None
            med = float(np.median(vals))
            min_v = float(np.min(vals))
            max_v = float(np.max(vals))
            q25 = float(np.percentile(vals, 25))
            q75 = float(np.percentile(vals, 75))
            iqr = q75 - q25
            diff = m - overall_mean
            pct_diff = (diff / abs(overall_mean) * 100.0) if overall_mean != 0 else None

            group_metrics.append(
                GroupMetric(
                    group_value=str(g_val),
                    count=cnt,
                    mean=round(m, 4),
                    std=round(s, 4) if s is not None else None,
                    median=round(med, 4),
                    min=round(min_v, 4),
                    max=round(max_v, 4),
                    q25=round(q25, 4),
                    q75=round(q75, 4),
                    iqr=round(iqr, 4),
                    diff_from_overall_mean=round(diff, 4),
                    pct_diff_from_overall_mean=round(pct_diff, 2) if pct_diff is not None else None,
                )
            )

        # Sort group metrics descending by mean
        group_metrics.sort(key=lambda g: g.mean, reverse=True)
        top_group = group_metrics[0].group_value
        bottom_group = group_metrics[-1].group_value

        # Statistical Hypothesis Testing
        k = len(unique_groups)
        stat_test: Optional[StatisticalTestResult] = None

        if k == 2:
            # Two-sample Student's t-test
            vals1, vals2 = group_arrays[0], group_arrays[1]
            n1, n2 = len(vals1), len(vals2)
            if n1 > 1 and n2 > 1:
                var1 = float(np.var(vals1, ddof=1))
                var2 = float(np.var(vals2, ddof=1))
                df_pool = n1 + n2 - 2
                sp2 = ((n1 - 1) * var1 + (n2 - 1) * var2) / df_pool if df_pool > 0 else 0
                se_diff = math.sqrt(sp2 * (1.0 / n1 + 1.0 / n2)) if sp2 > 0 else 1.0e-9
                t_stat = (np.mean(vals1) - np.mean(vals2)) / se_diff
                p_val = _t_p_value(t_stat, df_pool)

                interp = (
                    f"Statistically significant difference between group means (p = {p_val:.4f} < 0.05)."
                    if p_val < 0.05
                    else f"No statistically significant difference detected between group means (p = {p_val:.4f} >= 0.05)."
                )

                stat_test = StatisticalTestResult(
                    test_name="Two-Sample Independent Student's t-test",
                    statistic_name="t-statistic",
                    statistic_value=round(float(t_stat), 4),
                    p_value=round(float(p_val), 5),
                    degrees_of_freedom=f"df = {df_pool}",
                    is_significant=bool(p_val < 0.05),
                    interpretation=interp,
                    assumptions=[
                        "Continuous metric scale for target variable.",
                        "Independent observations across and within groups.",
                        "Approximate normal distribution in both populations.",
                        "Homogeneity of variance between groups.",
                    ],
                )
        else:
            # One-Way ANOVA (F-test)
            df_between = k - 1
            df_within = total_obs - k
            if df_between > 0 and df_within > 0:
                ss_between = sum(len(g) * (float(np.mean(g)) - overall_mean) ** 2 for g in group_arrays)
                ss_within = sum(sum((x - float(np.mean(g))) ** 2 for x in g) for g in group_arrays)

                ms_between = ss_between / df_between
                ms_within = ss_within / df_within if df_within > 0 else 1.0e-9

                f_stat = ms_between / ms_within if ms_within > 0 else 0.0
                p_val = _f_p_value(f_stat, df_between, df_within)

                interp = (
                    f"Statistically significant difference among group means (p = {p_val:.4f} < 0.05)."
                    if p_val < 0.05
                    else f"No statistically significant variance among group means (p = {p_val:.4f} >= 0.05)."
                )

                stat_test = StatisticalTestResult(
                    test_name="One-Way Analysis of Variance (ANOVA)",
                    statistic_name="F-statistic",
                    statistic_value=round(float(f_stat), 4),
                    p_value=round(float(p_val), 5),
                    degrees_of_freedom=f"df1 = {df_between}, df2 = {df_within}",
                    is_significant=bool(p_val < 0.05),
                    interpretation=interp,
                    assumptions=[
                        "Target variable is continuous on an interval or ratio scale.",
                        "Independent samples drawn across distinct categorical levels.",
                        "Target distributions approximate normality within groups.",
                        "Homoscedasticity: equality of variances across groups.",
                    ],
                )

        assumptions = [
            f"Compared {k} groups containing {total_obs} total non-null observations.",
            f"Overall population mean across all groups is {overall_mean:.4f}.",
            "Statistical test evaluates equality of population means.",
        ]
        limitations = [
            "Statistical differences in means do not prove causality.",
            "Unbalanced sample sizes across categories may impact test power.",
        ]

        # Bar chart comparison
        chart = ChartDataResponse(
            dataset_id=dataset_id,
            chart_type="bar",
            title=f"Group Comparison: Mean {t_col} by {g_col}",
            x_label=g_col,
            y_label=f"Mean {t_col}",
            series=[
                {
                    "type": "bar",
                    "name": f"Mean {t_col}",
                    "x": [g.group_value for g in group_metrics],
                    "y": [g.mean for g in group_metrics],
                    "marker": {"color": "#4F46E5"},
                }
            ],
            metadata={"group_count": k, "overall_mean": round(overall_mean, 4)},
        )

        return GroupSummaryResponse(
            dataset_id=dataset_id,
            group_column=g_col,
            target_column=t_col,
            overall_mean=round(overall_mean, 4),
            overall_count=total_obs,
            groups=group_metrics,
            statistical_test=stat_test,
            top_group=top_group,
            bottom_group=bottom_group,
            assumptions=assumptions,
            limitations=limitations,
            chart=chart,
        )

    @classmethod
    def compute_trends(
        cls, session_id: str, dataset_id: str, req: TrendAnalysisRequest
    ) -> TrendAnalysisResponse:
        """
        Computes chronological trend analysis:
        OLS slope, intercept, R^2, slope p-value, direction, and rolling moving averages.
        """
        meta = FileService.get_dataset(session_id, dataset_id)
        df = cls._load_dataset_df(session_id, dataset_id)

        col_dict = {c.name.lower(): c.name for c in meta.columns}
        d_col_key = req.date_column.lower().strip()
        t_col_key = req.target_column.lower().strip()

        if d_col_key not in col_dict:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Date column '{req.date_column}' not found in dataset.",
            )
        if t_col_key not in col_dict:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Target column '{req.target_column}' not found in dataset.",
            )

        d_col = col_dict[d_col_key]
        t_col = col_dict[t_col_key]

        # Parse date and numeric target
        clean_df = df[[d_col, t_col]].copy()
        clean_df["_parsed_date"] = pd.to_datetime(clean_df[d_col], errors="coerce")
        clean_df["_parsed_metric"] = pd.to_numeric(clean_df[t_col], errors="coerce")
        clean_df = clean_df.dropna(subset=["_parsed_date", "_parsed_metric"])

        if len(clean_df) < 5:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"At least 5 valid chronological observations are required for trend detection (found {len(clean_df)}).",
            )

        # Sort chronologically
        clean_df = clean_df.sort_values(by="_parsed_date")

        # Aggregate by requested granularity
        granularity = req.time_granularity.lower().strip()
        if granularity == "year":
            clean_df["_period"] = clean_df["_parsed_date"].dt.strftime("%Y")
        elif granularity == "week":
            clean_df["_period"] = clean_df["_parsed_date"].dt.strftime("%Y-W%W")
        elif granularity == "day":
            clean_df["_period"] = clean_df["_parsed_date"].dt.strftime("%Y-%m-%d")
        else:
            granularity = "month"
            clean_df["_period"] = clean_df["_parsed_date"].dt.strftime("%Y-%m")

        # Group by period taking mean
        agg_df = clean_df.groupby("_period", as_index=False)["_parsed_metric"].mean()
        agg_df = agg_df.sort_values(by="_period")
        t_len = len(agg_df)

        if t_len < 3:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Aggregated timeline produced fewer than 3 chronological periods ({t_len}). Please select a finer granularity (e.g. 'day' or 'week').",
            )

        periods = agg_df["_period"].tolist()
        y_vals = agg_df["_parsed_metric"].to_numpy(dtype=float)
        x_vals = np.arange(t_len, dtype=float)

        # OLS Linear Regression
        x_mean = float(np.mean(x_vals))
        y_mean = float(np.mean(y_vals))
        ss_xx = float(np.sum((x_vals - x_mean) ** 2))

        if ss_xx == 0 or np.std(y_vals) == 0:
            slope = 0.0
            intercept = y_mean
            r2 = 0.0
            p_val = 1.0
        else:
            slope, intercept = np.polyfit(x_vals, y_vals, deg=1)
            fitted_y = intercept + slope * x_vals
            ss_tot = float(np.sum((y_vals - y_mean) ** 2))
            ss_res = float(np.sum((y_vals - fitted_y) ** 2))
            r2 = max(0.0, min(1.0, 1.0 - (ss_res / ss_tot))) if ss_tot > 0 else 0.0

            df_res = t_len - 2
            se_res = math.sqrt(ss_res / df_res) if df_res > 0 else 1.0e-6
            se_slope = se_res / math.sqrt(ss_xx) if ss_xx > 0 else 1.0e-6
            t_stat = slope / se_slope if se_slope > 0 else 0.0
            p_val = _t_p_value(t_stat, df_res)

        fitted_line = [round(float(intercept + slope * i), 4) for i in range(t_len)]

        # Rolling Moving Average
        window_size = max(2, min(5, t_len // 3))
        ma_series = pd.Series(y_vals).rolling(window=window_size, min_periods=1).mean().tolist()

        data_points = [
            TrendDataPoint(
                period=str(periods[i]),
                actual=round(float(y_vals[i]), 4),
                trend_line=fitted_line[i],
                moving_average=round(float(ma_series[i]), 4),
            )
            for i in range(t_len)
        ]

        # Trajectory direction
        if slope > 0 and (p_val < 0.05 or r2 > 0.15):
            direction = "Upward"
        elif slope < 0 and (p_val < 0.05 or r2 > 0.15):
            direction = "Downward"
        else:
            direction = "Stationary"

        start_val = float(y_vals[0])
        end_val = float(y_vals[-1])
        start_fit = fitted_line[0]
        end_fit = fitted_line[-1]
        pct_change = ((end_fit - start_fit) / abs(start_fit) * 100.0) if start_fit != 0 else 0.0

        metrics = TrendMetrics(
            direction=direction,
            slope=round(float(slope), 4),
            intercept=round(float(intercept), 4),
            r_squared=round(float(r2), 4),
            p_value=round(float(p_val), 5),
            is_significant=bool(p_val < 0.05),
            percent_change=round(float(pct_change), 2),
            start_date=str(periods[0]),
            end_date=str(periods[-1]),
            start_value=round(start_val, 4),
            end_value=round(end_val, 4),
            total_periods=t_len,
            rolling_window=window_size,
        )

        assumptions = [
            f"Evaluated {t_len} chronological {granularity} periods from {periods[0]} to {periods[-1]}.",
            f"Linear model assumes constant trajectory rate of {slope:.4f} units per {granularity}.",
            f"Moving average computed using a {window_size}-period sliding window.",
        ]
        limitations = [
            "Linear trends assume trajectory remains continuous and uninfluenced by seasonal inflections or external shocks.",
            "Historical fit does not guarantee ongoing continuation of the observed slope.",
        ]

        chart = ChartDataResponse(
            dataset_id=dataset_id,
            chart_type="line",
            title=f"Trend Analysis: {t_col} over {d_col} ({direction})",
            x_label=f"Period ({granularity.capitalize()})",
            y_label=t_col,
            series=[
                {
                    "type": "scatter",
                    "mode": "lines+markers",
                    "name": "Actual Observed",
                    "x": periods,
                    "y": [round(float(v), 4) for v in y_vals],
                    "line": {"color": "#4F46E5", "width": 2},
                    "marker": {"size": 6, "color": "#4F46E5"},
                },
                {
                    "type": "scatter",
                    "mode": "lines",
                    "name": "OLS Linear Trend",
                    "x": periods,
                    "y": fitted_line,
                    "line": {"color": "#EF4444", "width": 2, "dash": "dash"},
                },
                {
                    "type": "scatter",
                    "mode": "lines",
                    "name": f"{window_size}-Period Moving Avg",
                    "x": periods,
                    "y": [round(float(v), 4) for v in ma_series],
                    "line": {"color": "#06B6D4", "width": 1.5, "dash": "dot"},
                },
            ],
            metadata={"direction": direction, "slope": slope, "r_squared": r2},
        )

        return TrendAnalysisResponse(
            dataset_id=dataset_id,
            date_column=d_col,
            target_column=t_col,
            granularity=granularity,
            metrics=metrics,
            data_points=data_points,
            assumptions=assumptions,
            limitations=limitations,
            chart=chart,
        )

    @classmethod
    def compute_forecast(
        cls, session_id: str, dataset_id: str, req: ForecastRequest
    ) -> ForecastResponse:
        """
        Executes time-series forecasting with configurable forecast horizon:
        - Strict out-of-time holdout backtesting to evaluate MAE, RMSE, and MAPE without data leakage.
        - Full-horizon projection with Holt's Linear Exponential Smoothing, SES, or OLS.
        - Calculated 80% and 95% confidence intervals (prediction bounds).
        """
        meta = FileService.get_dataset(session_id, dataset_id)
        df = cls._load_dataset_df(session_id, dataset_id)

        col_dict = {c.name.lower(): c.name for c in meta.columns}
        d_col_key = req.date_column.lower().strip()
        t_col_key = req.target_column.lower().strip()

        if d_col_key not in col_dict:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Date column '{req.date_column}' not found in dataset.",
            )
        if t_col_key not in col_dict:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Target column '{req.target_column}' not found in dataset.",
            )

        d_col = col_dict[d_col_key]
        t_col = col_dict[t_col_key]

        # Clean and parse timestamps
        clean_df = df[[d_col, t_col]].copy()
        clean_df["_parsed_date"] = pd.to_datetime(clean_df[d_col], errors="coerce")
        clean_df["_parsed_metric"] = pd.to_numeric(clean_df[t_col], errors="coerce")
        clean_df = clean_df.dropna(subset=["_parsed_date", "_parsed_metric"])

        if len(clean_df) < 10:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Time-series forecasting requires at least 10 chronological observations (found {len(clean_df)}).",
            )

        clean_df = clean_df.sort_values(by="_parsed_date")

        # Aggregate chronologically by granularity
        granularity = req.time_granularity.lower().strip()
        if granularity == "year":
            clean_df["_period"] = clean_df["_parsed_date"].dt.strftime("%Y")
            freq_alias = "YE"
        elif granularity == "week":
            clean_df["_period"] = clean_df["_parsed_date"].dt.strftime("%Y-W%W")
            freq_alias = "W"
        elif granularity == "day":
            clean_df["_period"] = clean_df["_parsed_date"].dt.strftime("%Y-%m-%d")
            freq_alias = "D"
        else:
            granularity = "month"
            clean_df["_period"] = clean_df["_parsed_date"].dt.strftime("%Y-%m")
            freq_alias = "MS"

        agg_df = clean_df.groupby("_period", as_index=False)["_parsed_metric"].mean()
        agg_df = agg_df.sort_values(by="_period")
        t_len = len(agg_df)

        if t_len < 8:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Aggregated timeline has only {t_len} chronological periods. At least 8 periods are required to perform model evaluation and forward projection.",
            )

        y_all = agg_df["_parsed_metric"].to_numpy(dtype=float)
        periods_all = agg_df["_period"].tolist()

        if np.std(y_all) == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Target column '{t_col}' has zero variance (constant value {y_all[0]}). Non-constant series required for forecasting.",
            )

        # --- Time-Appropriate Model Evaluation (Out-of-time Holdout Backtesting) ---
        # Strictly split into training set and holdout test set to PREVENT data leakage
        holdout_k = max(2, min(req.holdout_periods, max(2, int(t_len * 0.25))))
        train_len = t_len - holdout_k

        y_train = y_all[:train_len]
        y_test = y_all[train_len:]

        model_type = req.model_type.lower().strip()
        if model_type not in ("holt_linear", "exponential_smoothing", "ols_trend"):
            model_type = "holt_linear"

        # Fit model on training split only
        def fit_and_predict(train_series: np.ndarray, forecast_horizon: int) -> Tuple[np.ndarray, np.ndarray, float]:
            """
            Fits chosen model on train_series and returns:
            (in_sample_fitted, forecast_values, residual_std_error).
            """
            n = len(train_series)
            if model_type == "ols_trend":
                x = np.arange(n, dtype=float)
                b, a = np.polyfit(x, train_series, 1)
                fitted = a + b * x
                res = train_series - fitted
                sigma = float(np.std(res, ddof=2)) if n > 2 else float(np.std(res))
                x_fore = np.arange(n, n + forecast_horizon, dtype=float)
                fore = a + b * x_fore
                return fitted, fore, max(1.0e-4, sigma)

            elif model_type == "exponential_smoothing":
                # Single Exponential Smoothing (optimal alpha)
                best_alpha = 0.3
                best_mse = float("inf")
                for alpha_cand in np.linspace(0.1, 0.9, 9):
                    l_t = train_series[0]
                    cand_res = []
                    for t in range(1, n):
                        pred_t = l_t
                        cand_res.append(train_series[t] - pred_t)
                        l_t = alpha_cand * train_series[t] + (1.0 - alpha_cand) * l_t
                    mse = float(np.mean(np.array(cand_res) ** 2))
                    if mse < best_mse:
                        best_mse = mse
                        best_alpha = alpha_cand

                # Generate fitted
                l_t = train_series[0]
                fitted = [l_t]
                res_all = []
                for t in range(1, n):
                    pred_t = l_t
                    fitted.append(pred_t)
                    res_all.append(train_series[t] - pred_t)
                    l_t = best_alpha * train_series[t] + (1.0 - best_alpha) * l_t

                sigma = float(np.std(res_all, ddof=1)) if len(res_all) > 1 else float(np.std(train_series))
                fore = np.full(forecast_horizon, l_t)
                return np.array(fitted), fore, max(1.0e-4, sigma)

            else:
                # Holt's Linear Exponential Smoothing (Level + Trend)
                best_alpha, best_beta = 0.3, 0.1
                best_mse = float("inf")
                for a_cand in [0.2, 0.4, 0.6, 0.8]:
                    for b_cand in [0.05, 0.1, 0.2]:
                        l_prev = train_series[0]
                        b_prev = train_series[1] - train_series[0] if n > 1 else 0.0
                        cand_res = []
                        for t in range(1, n):
                            pred_t = l_prev + b_prev
                            cand_res.append(train_series[t] - pred_t)
                            l_curr = a_cand * train_series[t] + (1.0 - a_cand) * (l_prev + b_prev)
                            b_curr = b_cand * (l_curr - l_prev) + (1.0 - b_cand) * b_prev
                            l_prev, b_prev = l_curr, b_curr
                        mse = float(np.mean(np.array(cand_res) ** 2))
                        if mse < best_mse:
                            best_mse = mse
                            best_alpha, best_beta = a_cand, b_cand

                # Final pass with optimal params
                l_prev = train_series[0]
                b_prev = train_series[1] - train_series[0] if n > 1 else 0.0
                fitted = [l_prev]
                res_all = []
                for t in range(1, n):
                    pred_t = l_prev + b_prev
                    fitted.append(pred_t)
                    res_all.append(train_series[t] - pred_t)
                    l_curr = best_alpha * train_series[t] + (1.0 - best_alpha) * (l_prev + b_prev)
                    b_curr = best_beta * (l_curr - l_prev) + (1.0 - best_beta) * b_prev
                    l_prev, b_prev = l_curr, b_curr

                sigma = float(np.std(res_all, ddof=2)) if len(res_all) > 2 else float(np.std(train_series))
                fore = np.array([l_prev + (h + 1) * b_prev for h in range(forecast_horizon)])
                return np.array(fitted), fore, max(1.0e-4, sigma)

        # 1. Backtest validation step (trained on Y_train, tested on Y_test)
        _, holdout_preds, _ = fit_and_predict(y_train, holdout_k)
        mae = float(np.mean(np.abs(y_test - holdout_preds)))
        rmse = float(math.sqrt(np.mean((y_test - holdout_preds) ** 2)))

        # MAPE calculation ignoring near-zero denominators
        nonzero_mask = np.abs(y_test) > 1.0e-6
        if np.any(nonzero_mask):
            mape = float(np.mean(np.abs((y_test[nonzero_mask] - holdout_preds[nonzero_mask]) / y_test[nonzero_mask])) * 100.0)
        else:
            mape = None

        # 2. Full model estimation (trained on all Y_all, projecting horizon forward)
        horizon = min(max(1, req.horizon), 50)
        full_fitted, future_preds, full_sigma = fit_and_predict(y_all, horizon)

        # Calculate Goodness of fit R^2 on full historical
        ss_tot = float(np.sum((y_all - np.mean(y_all)) ** 2))
        ss_res = float(np.sum((y_all - full_fitted) ** 2))
        r2_fit = max(0.0, min(1.0, 1.0 - (ss_res / ss_tot))) if ss_tot > 0 else 0.0

        # Build Historical points
        historical_points: List[HistoricalPoint] = []
        for i in range(t_len):
            is_h = i >= train_len
            h_pred = float(holdout_preds[i - train_len]) if is_h else None
            historical_points.append(
                HistoricalPoint(
                    period=str(periods_all[i]),
                    actual=round(float(y_all[i]), 4),
                    fitted=round(float(full_fitted[i]), 4),
                    is_holdout=is_h,
                    holdout_predicted=round(h_pred, 4) if h_pred is not None else None,
                )
            )

        # Generate future period labels
        last_date_str = str(periods_all[-1])
        future_periods = []
        try:
            if granularity == "year":
                last_year = int(last_date_str)
                future_periods = [str(last_year + h + 1) for h in range(horizon)]
            elif granularity == "month":
                last_dt = pd.to_datetime(last_date_str + "-01")
                future_dt = pd.date_range(start=last_dt + pd.DateOffset(months=1), periods=horizon, freq="MS")
                future_periods = future_dt.strftime("%Y-%m").tolist()
            elif granularity == "day":
                last_dt = pd.to_datetime(last_date_str)
                future_dt = pd.date_range(start=last_dt + pd.DateOffset(days=1), periods=horizon, freq="D")
                future_periods = future_dt.strftime("%Y-%m-%d").tolist()
            else:
                future_periods = [f"Step +{h + 1}" for h in range(horizon)]
        except Exception:
            future_periods = [f"Period +{h + 1}" for h in range(horizon)]

        # 3. Confidence Bands (80% and 95% Prediction Intervals)
        # Prediction interval grows with horizon h
        forecast_points: List[ForecastPoint] = []
        for h in range(horizon):
            point_val = float(future_preds[h])
            # Compound forecast error standard deviation
            h_step = h + 1
            se_h = full_sigma * math.sqrt(1.0 + 0.15 * (h_step - 1))
            ci_80 = 1.282 * se_h
            ci_95 = 1.960 * se_h

            forecast_points.append(
                ForecastPoint(
                    period=str(future_periods[h]),
                    step=h_step,
                    predicted=round(point_val, 4),
                    ci_80_lower=round(point_val - ci_80, 4),
                    ci_80_upper=round(point_val + ci_80, 4),
                    ci_95_lower=round(point_val - ci_95, 4),
                    ci_95_upper=round(point_val + ci_95, 4),
                )
            )

        # Model descriptions
        model_descs = {
            "holt_linear": "Holt's Double Linear Exponential Smoothing (tracks adaptive level and persistent trend components)",
            "exponential_smoothing": "Single Exponential Smoothing (recursive weighted exponential decay suitable for stationary series)",
            "ols_trend": "Ordinary Least Squares Linear Trend Projection (unweighted deterministic linear extrapolation)",
        }

        eval_summary = EvaluationMetrics(
            validation_method=f"Temporal Holdout Validation ({train_len} training periods, {holdout_k} out-of-time test periods; zero future data leakage)",
            train_periods=train_len,
            test_periods=holdout_k,
            mae=round(mae, 4),
            rmse=round(rmse, 4),
            mape=round(mape, 2) if mape is not None else None,
            r_squared=round(r2_fit, 4),
        )

        assumptions = [
            f"Fitted {model_type} algorithm across {t_len} chronological {granularity} periods.",
            f"Model validated on last {holdout_k} periods with holdout MAE = {mae:.2f} and RMSE = {rmse:.2f}.",
            f"Prediction intervals expand as a function of horizon step h to reflect cumulative uncertainty.",
        ]
        limitations = [
            "Projections rely on the continuation of historical patterns and cannot account for unforeseen black swan events or policy shifts.",
            "Confidence bands denote statistical variance under model assumptions and are not guaranteed real-world boundaries.",
        ]
        uncertainty_notice = (
            "NOTICE ON FORECAST UNCERTAINTY: Time-series projections represent mathematical modeling "
            "of observed historical dynamics. They must be interpreted as informed scenario forecasts rather than guaranteed outcomes. "
            "Economic shocks, structural breaks, and unobserved variables can cause significant real-world divergence."
        )

        # Multi-trace Plotly visualization with shaded confidence bands
        hist_x = [p.period for p in historical_points]
        hist_y = [p.actual for p in historical_points]
        holdout_x = [p.period for p in historical_points if p.is_holdout]
        holdout_y = [p.holdout_predicted for p in historical_points if p.is_holdout]

        fore_x = [p.period for p in forecast_points]
        fore_y = [p.predicted for p in forecast_points]
        ci_95_upper = [p.ci_95_upper for p in forecast_points]
        ci_95_lower = [p.ci_95_lower for p in forecast_points]
        ci_80_upper = [p.ci_80_upper for p in forecast_points]
        ci_80_lower = [p.ci_80_lower for p in forecast_points]

        chart_series = [
            # 1. Historical Actuals
            {
                "type": "scatter",
                "mode": "lines+markers",
                "name": "Historical Actuals",
                "x": hist_x,
                "y": hist_y,
                "line": {"color": "#1E293B", "width": 2},
                "marker": {"size": 5, "color": "#1E293B"},
            },
            # 2. Holdout Backtest Predictions
            {
                "type": "scatter",
                "mode": "lines+markers",
                "name": "Holdout Backtest Fit",
                "x": holdout_x,
                "y": holdout_y,
                "line": {"color": "#F59E0B", "width": 2, "dash": "dash"},
                "marker": {"size": 6, "color": "#F59E0B"},
            },
            # 3. 95% Confidence Band (Upper and Lower shaded)
            {
                "type": "scatter",
                "mode": "lines",
                "name": "95% Confidence Upper",
                "x": fore_x,
                "y": ci_95_upper,
                "line": {"width": 0, "color": "rgba(79, 70, 229, 0)"},
                "showlegend": False,
            },
            {
                "type": "scatter",
                "mode": "lines",
                "name": "95% Prediction Interval",
                "x": fore_x,
                "y": ci_95_lower,
                "line": {"width": 0, "color": "rgba(79, 70, 229, 0)"},
                "fill": "tonexty",
                "fillcolor": "rgba(79, 70, 229, 0.12)",
            },
            # 4. 80% Confidence Band
            {
                "type": "scatter",
                "mode": "lines",
                "name": "80% Confidence Upper",
                "x": fore_x,
                "y": ci_80_upper,
                "line": {"width": 0, "color": "rgba(79, 70, 229, 0)"},
                "showlegend": False,
            },
            {
                "type": "scatter",
                "mode": "lines",
                "name": "80% Prediction Interval",
                "x": fore_x,
                "y": ci_80_lower,
                "line": {"width": 0, "color": "rgba(79, 70, 229, 0)"},
                "fill": "tonexty",
                "fillcolor": "rgba(79, 70, 229, 0.22)",
            },
            # 5. Future Forecast line
            {
                "type": "scatter",
                "mode": "lines+markers",
                "name": f"Forecast Projection ({horizon} {granularity}s)",
                "x": fore_x,
                "y": fore_y,
                "line": {"color": "#4F46E5", "width": 2.5},
                "marker": {"size": 6, "color": "#4F46E5"},
            },
        ]

        chart = ChartDataResponse(
            dataset_id=dataset_id,
            chart_type="line",
            title=f"Time-Series Forecast: {t_col} ({horizon} {granularity}s Ahead)",
            x_label=f"Period ({granularity.capitalize()})",
            y_label=t_col,
            series=chart_series,
            metadata={"horizon": horizon, "mae": round(mae, 4), "rmse": round(rmse, 4)},
        )

        return ForecastResponse(
            dataset_id=dataset_id,
            date_column=d_col,
            target_column=t_col,
            granularity=granularity,
            model_type=model_type,
            model_description=model_descs.get(model_type, model_type),
            evaluation=eval_summary,
            historical=historical_points,
            forecast=forecast_points,
            assumptions=assumptions,
            limitations=limitations,
            uncertainty_notice=uncertainty_notice,
            chart=chart,
        )
