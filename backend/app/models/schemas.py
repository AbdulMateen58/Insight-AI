from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str = Field(default="healthy", description="Application health status")
    app_name: str = Field(..., description="Application name")
    version: str = Field(..., description="Application semantic version")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Server UTC timestamp")
    python_version: str = Field(..., description="Active Python runtime version")
    environment: str = Field(..., description="Deployment environment")
    debug_mode: bool = Field(..., description="Whether debug mode is active")


class ErrorDetail(BaseModel):
    code: str = Field(..., description="Application-specific machine-readable error code")
    message: str = Field(..., description="Human-readable explanation of the error")
    details: Optional[Any] = Field(default=None, description="Optional diagnostic context or validation errors")


class ErrorResponse(BaseModel):
    success: bool = Field(default=False, description="Flag indicating failure")
    error: ErrorDetail


class SuccessResponse(BaseModel):
    success: bool = Field(default=True, description="Flag indicating operation success")
    message: Optional[str] = Field(default=None, description="Optional descriptive message")
    data: Optional[Any] = Field(default=None, description="Response payload")


# --- Dataset Schemas (Phase 2) ---

class ColumnMeta(BaseModel):
    name: str = Field(..., description="Column header name")
    inferred_type: str = Field(..., description="Inferred data type (integer, float, string, datetime, boolean)")
    null_count: int = Field(default=0, description="Count of null/empty values in this column")
    sample_values: List[Any] = Field(default_factory=list, description="Sample of first non-null values")


class DatasetMetadata(BaseModel):
    id: str = Field(..., description="Unique dataset identifier (UUID4)")
    session_id: str = Field(..., description="Transient session identifier")
    name: str = Field(..., description="User-facing display name")
    original_filename: str = Field(..., description="Original uploaded filename")
    file_type: str = Field(..., description="File extension / format (csv, tsv, xlsx, xls)")
    size_bytes: int = Field(..., description="Original upload size in bytes")
    created_at: str = Field(..., description="ISO creation timestamp")
    active_sheet: Optional[str] = Field(default=None, description="Active Excel worksheet name if applicable")
    sheets: List[str] = Field(default_factory=list, description="List of worksheet names for Excel files")
    row_count: int = Field(..., description="Total row count in active sheet/table")
    column_count: int = Field(..., description="Total column count in active sheet/table")
    columns: List[ColumnMeta] = Field(default_factory=list, description="Column definitions and inferred types")


class DatasetListResponse(BaseModel):
    datasets: List[DatasetMetadata] = Field(default_factory=list, description="List of datasets for this session")
    total: int = Field(..., description="Total number of datasets")


class DatasetPreviewResponse(BaseModel):
    dataset_id: str = Field(..., description="Dataset identifier")
    name: str = Field(..., description="Dataset name")
    page: int = Field(..., description="Current 1-indexed page")
    page_size: int = Field(..., description="Number of rows per page")
    total_rows: int = Field(..., description="Total available rows in table")
    total_pages: int = Field(..., description="Total page count")
    columns: List[ColumnMeta] = Field(..., description="List of column definitions")
    rows: List[dict[str, Any]] = Field(..., description="Paginated table rows as key-value objects")


class SheetSelectRequest(BaseModel):
    sheet_name: str = Field(..., min_length=1, max_length=128, description="Target worksheet name to activate")


class DatasetUpdateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=128, description="Updated display name for dataset")


# --- Profiling & EDA Schemas (Phase 3) ---

class HistogramBin(BaseModel):
    bin_start: float = Field(..., description="Lower boundary of the histogram bin")
    bin_end: float = Field(..., description="Upper boundary of the histogram bin")
    count: int = Field(..., description="Number of observations within this bin")


class CategoricalFrequency(BaseModel):
    value: str = Field(..., description="Stringified category value")
    count: int = Field(..., description="Frequency count of this value")
    percentage: float = Field(..., description="Percentage of non-null rows containing this value")


class NumericStats(BaseModel):
    count: int = Field(..., description="Number of non-null numeric observations")
    null_count: int = Field(..., description="Number of null/missing observations")
    null_percentage: float = Field(..., description="Percentage of missing values in this column")
    mean: Optional[float] = Field(default=None, description="Arithmetic mean")
    std: Optional[float] = Field(default=None, description="Sample standard deviation (ddof=1)")
    min: Optional[float] = Field(default=None, description="Minimum numeric value")
    max: Optional[float] = Field(default=None, description="Maximum numeric value")
    q25: Optional[float] = Field(default=None, description="25th percentile (first quartile Q1)")
    median: Optional[float] = Field(default=None, description="50th percentile (median Q2)")
    q75: Optional[float] = Field(default=None, description="75th percentile (third quartile Q3)")
    iqr: Optional[float] = Field(default=None, description="Interquartile Range (Q3 - Q1)")
    skewness: Optional[float] = Field(default=None, description="Sample skewness coefficient")
    outliers_count: int = Field(default=0, description="Observations beyond 1.5 * IQR bounds")
    outliers_percentage: float = Field(default=0.0, description="Percentage of observations flagged as outliers")
    zeros_count: int = Field(default=0, description="Count of exact zero values")
    zeros_percentage: float = Field(default=0.0, description="Percentage of exact zero values")
    negatives_count: int = Field(default=0, description="Count of negative values")
    negatives_percentage: float = Field(default=0.0, description="Percentage of negative values")
    histogram: List[HistogramBin] = Field(default_factory=list, description="Distribution histogram bins")


class CategoricalStats(BaseModel):
    count: int = Field(..., description="Number of non-null observations")
    null_count: int = Field(..., description="Number of null/missing observations")
    null_percentage: float = Field(..., description="Percentage of missing values in this column")
    distinct_count: int = Field(..., description="Number of distinct unique values")
    unique_ratio: float = Field(..., description="Ratio of distinct values to non-null count")
    top_values: List[CategoricalFrequency] = Field(default_factory=list, description="Top frequent values with frequencies")


class DatetimeStats(BaseModel):
    count: int = Field(..., description="Number of non-null datetime observations")
    null_count: int = Field(..., description="Number of null/missing observations")
    null_percentage: float = Field(..., description="Percentage of missing values in this column")
    distinct_count: int = Field(..., description="Number of distinct timestamps/dates")
    min_date: Optional[str] = Field(default=None, description="Earliest timestamp in ISO format")
    max_date: Optional[str] = Field(default=None, description="Latest timestamp in ISO format")
    duration_days: Optional[int] = Field(default=None, description="Total span between min and max date in days")


class ColumnQualityWarning(BaseModel):
    code: str = Field(..., description="Machine-readable warning code (e.g., CONSTANT_COLUMN, HIGH_MISSING)")
    level: str = Field(..., description="Severity level: info, warning, or critical")
    message: str = Field(..., description="Human-readable warning explanation")


class ColumnProfile(BaseModel):
    name: str = Field(..., description="Column header name")
    inferred_type: str = Field(..., description="Physical data type (integer, float, string, boolean, datetime)")
    semantic_type: str = Field(..., description="Classified semantic role: numeric, categorical, datetime, boolean, text, id, or unknown")
    is_heuristic: bool = Field(default=False, description="Flag indicating classification was derived via heuristic detection rather than guaranteed schema")
    row_count: int = Field(..., description="Total rows in dataset")
    non_null_count: int = Field(..., description="Number of valid, non-null values")
    null_count: int = Field(..., description="Number of missing values")
    null_percentage: float = Field(..., description="Percentage of missing values")
    distinct_count: int = Field(..., description="Count of unique values")
    unique_ratio: float = Field(..., description="Ratio of unique values to non-null count")
    warnings: List[ColumnQualityWarning] = Field(default_factory=list, description="Column-level data quality flags")
    numeric_stats: Optional[NumericStats] = Field(default=None, description="Descriptive statistics for numeric columns")
    categorical_stats: Optional[CategoricalStats] = Field(default=None, description="Frequency analysis for categorical/text/boolean columns")
    datetime_stats: Optional[DatetimeStats] = Field(default=None, description="Temporal range metrics for date/datetime columns")


class QualityWarning(BaseModel):
    code: str = Field(..., description="Warning identifier code")
    level: str = Field(..., description="Severity level: info, warning, or critical")
    title: str = Field(..., description="Brief warning title")
    message: str = Field(..., description="Detailed description of the quality issue")
    affected_columns: List[str] = Field(default_factory=list, description="List of columns affected by this warning")


class DatasetProfileResponse(BaseModel):
    dataset_id: str = Field(..., description="Dataset identifier")
    name: str = Field(..., description="Dataset name")
    row_count: int = Field(..., description="Total row count")
    column_count: int = Field(..., description="Total column count")
    total_cells: int = Field(..., description="Total cells (rows * columns)")
    total_missing_cells: int = Field(..., description="Total missing cells across entire dataset")
    completeness_percentage: float = Field(..., description="Overall completeness percentage (100 - missing%)")
    duplicate_rows_count: int = Field(..., description="Number of duplicate rows")
    duplicate_rows_percentage: float = Field(..., description="Percentage of duplicate rows")
    memory_footprint_bytes: int = Field(..., description="Estimated in-memory DataFrame footprint in bytes")
    memory_footprint_human: str = Field(..., description="Human-readable memory footprint (e.g. 1.25 MB)")
    file_size_bytes: int = Field(..., description="Storage size on disk in bytes")
    health_score: int = Field(..., description="Overall dataset health score between 0 and 100")
    columns: List[ColumnProfile] = Field(..., description="Detailed profiles for each column")
    warnings: List[QualityWarning] = Field(default_factory=list, description="Dataset-level quality alerts")
    generated_at: str = Field(..., description="ISO timestamp when profile was computed")


# --- Visualization & Charting Schemas (Phase 4) ---

class ChartConfigRequest(BaseModel):
    chart_type: str = Field(..., description="Chart type: bar, line, scatter, histogram, box, heatmap, pie")
    x_column: Optional[str] = Field(default=None, description="Primary X-axis column")
    y_column: Optional[str] = Field(default=None, description="Primary Y-axis column")
    aggregation: Optional[str] = Field(default="none", description="Aggregation method: none, count, sum, avg, min, max, median")
    group_column: Optional[str] = Field(default=None, description="Optional secondary grouping column for multi-series charts")
    color_column: Optional[str] = Field(default=None, description="Optional color scale column for scatter / bubble plots")
    bins: Optional[int] = Field(default=20, ge=5, le=100, description="Bin count for histogram distribution")
    limit: Optional[int] = Field(default=5000, ge=10, le=10000, description="Maximum data points / categories returned")
    sort_order: Optional[str] = Field(default="desc", description="Sort order for categories: desc, asc, none")
    selected_columns: Optional[List[str]] = Field(default=None, description="List of columns for correlation heatmap")
    title: Optional[str] = Field(default=None, description="Optional custom chart title")


class ChartDataResponse(BaseModel):
    dataset_id: str = Field(..., description="Dataset identifier")
    chart_type: str = Field(..., description="Configured chart type")
    title: str = Field(..., description="Chart title")
    x_label: Optional[str] = Field(default=None, description="X-axis label")
    y_label: Optional[str] = Field(default=None, description="Y-axis label")
    series: List[dict[str, Any]] = Field(default_factory=list, description="Plotly-ready trace specifications")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Metadata including point count, aggregation, and truncation flag")


class ChartRecommendation(BaseModel):
    id: str = Field(..., description="Unique recommendation identifier")
    chart_type: str = Field(..., description="Recommended chart type: bar, line, scatter, histogram, box, heatmap, pie")
    title: str = Field(..., description="Human-friendly chart title")
    rationale: str = Field(..., description="Explainable reason why this chart is recommended")
    x_column: Optional[str] = None
    y_column: Optional[str] = None
    aggregation: str = "none"
    badge_label: str = Field(..., description="Short category badge like 'Correlation', 'Trend', 'Distribution'")
    score: float = Field(..., description="Relevance ranking score (0.0 to 1.0)")


class ChartRecommendationsResponse(BaseModel):
    dataset_id: str = Field(..., description="Dataset identifier")
    recommendations: List[ChartRecommendation] = Field(default_factory=list, description="Ranked list of chart recommendations")


# --- Natural Language Querying (NLQ) Schemas (Phase 5) ---

class NLQueryRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=500, description="Natural language question from user")
    conversation_id: Optional[str] = Field(default=None, description="Optional conversation context identifier")


class TableData(BaseModel):
    columns: List[str] = Field(..., description="List of column names returned by query")
    column_types: List[str] = Field(default_factory=list, description="Data types for columns")
    rows: List[List[Any]] = Field(default_factory=list, description="Row data values")
    total_rows: int = Field(default=0, description="Total row count in result")


class NLQueryResponse(BaseModel):
    query_id: str = Field(..., description="Unique query execution identifier")
    question: str = Field(..., description="Original user question")
    intent: str = Field(..., description="Categorized analytical intent")
    status: str = Field(..., description="Execution status: success, ambiguous, unsupported, error")
    answer: str = Field(..., description="Natural language plain English explanation and finding")
    sql_query: Optional[str] = Field(default=None, description="Transparent DuckDB SQL query executed")
    columns_used: List[str] = Field(default_factory=list, description="List of columns involved in analysis")
    aggregation_used: Optional[str] = Field(default=None, description="Aggregation method applied if any")
    table_data: Optional[TableData] = Field(default=None, description="Tabular results dataset")
    chart: Optional[ChartDataResponse] = Field(default=None, description="Optional Plotly-ready visualization")
    assumptions: List[str] = Field(default_factory=list, description="Assumptions made during analysis")
    limitations: List[str] = Field(default_factory=list, description="Data limitations or exclusions")
    follow_up_suggestions: List[str] = Field(default_factory=list, description="Suggested follow-up questions")


class QuerySuggestionsResponse(BaseModel):
    dataset_id: str = Field(..., description="Dataset identifier")
    suggestions: List[str] = Field(default_factory=list, description="List of suggested natural language questions")


class AIStatusResponse(BaseModel):
    provider: str = Field(..., description="Configured AI provider name (mock, openai, anthropic, ollama)")
    is_external: bool = Field(..., description="Whether an external AI provider is configured")
    model_name: str = Field(..., description="Model identifier in use")
    is_active: bool = Field(..., description="Whether the analytical query engine is ready")


# --- Advanced Analytics Schemas (Phase 6) ---

class CorrelationRequest(BaseModel):
    columns: Optional[List[str]] = Field(default=None, description="Subset of numeric columns to evaluate; defaults to all numeric columns")
    method: str = Field(default="pearson", description="Correlation method: pearson (linear) or spearman (monotonic rank)")


class CorrelationPair(BaseModel):
    col1: str = Field(..., description="First variable name")
    col2: str = Field(..., description="Second variable name")
    coefficient: float = Field(..., description="Calculated correlation coefficient r in [-1.0, 1.0]")
    abs_coefficient: float = Field(..., description="Absolute strength |r|")
    strength: str = Field(..., description="Qualitative category: Very Strong, Strong, Moderate, Weak, or Negligible")
    direction: str = Field(..., description="Association direction: Positive, Negative, or Neutral")
    p_value: float = Field(..., description="Two-tailed p-value for statistical significance")
    significant: bool = Field(..., description="Whether p-value < 0.05")


class CorrelationMatrixResponse(BaseModel):
    dataset_id: str = Field(..., description="Dataset identifier")
    method: str = Field(..., description="Method used: pearson or spearman")
    columns: List[str] = Field(..., description="Ordered list of variables included in correlation matrix")
    matrix: List[List[float]] = Field(..., description="2D symmetric correlation matrix")
    pairs: List[CorrelationPair] = Field(..., description="Ranked list of all pairwise correlations")
    top_correlations: List[CorrelationPair] = Field(..., description="Top non-trivial correlations sorted by absolute strength")
    observations_count: int = Field(..., description="Number of complete non-null rows analyzed")
    assumptions: List[str] = Field(default_factory=list, description="Underlying statistical assumptions")
    limitations: List[str] = Field(default_factory=list, description="Methodological limitations")
    chart: Optional[ChartDataResponse] = Field(default=None, description="Plotly-ready heatmap visualization specification")


class GroupSummaryRequest(BaseModel):
    group_column: str = Field(..., min_length=1, description="Categorical or discrete column to group by")
    target_column: str = Field(..., min_length=1, description="Continuous numeric column to aggregate and compare")


class GroupMetric(BaseModel):
    group_value: str = Field(..., description="Category label")
    count: int = Field(..., description="Observations in this group")
    mean: float = Field(..., description="Arithmetic mean")
    std: Optional[float] = Field(default=None, description="Standard deviation")
    median: float = Field(..., description="Median value (50th percentile)")
    min: float = Field(..., description="Minimum value")
    max: float = Field(..., description="Maximum value")
    q25: float = Field(..., description="25th percentile (Q1)")
    q75: float = Field(..., description="75th percentile (Q3)")
    iqr: float = Field(..., description="Interquartile Range (Q3 - Q1)")
    diff_from_overall_mean: float = Field(..., description="Difference from population mean")
    pct_diff_from_overall_mean: Optional[float] = Field(default=None, description="Percentage difference from population mean")


class StatisticalTestResult(BaseModel):
    test_name: str = Field(..., description="Name of statistical test conducted (e.g., One-Way ANOVA or Student's t-test)")
    statistic_name: str = Field(..., description="Identifier of test statistic (e.g., F-statistic or t-statistic)")
    statistic_value: float = Field(..., description="Calculated test statistic value")
    p_value: float = Field(..., description="Calculated two-tailed p-value")
    degrees_of_freedom: str = Field(..., description="Degrees of freedom string")
    is_significant: bool = Field(..., description="Whether p-value < 0.05")
    interpretation: str = Field(..., description="Plain English interpretation of test result")
    assumptions: List[str] = Field(default_factory=list, description="Prerequisites and assumptions of the statistical test")


class GroupSummaryResponse(BaseModel):
    dataset_id: str = Field(..., description="Dataset identifier")
    group_column: str = Field(..., description="Grouping column used")
    target_column: str = Field(..., description="Continuous target column analyzed")
    overall_mean: float = Field(..., description="Overall population mean")
    overall_count: int = Field(..., description="Total non-null rows evaluated")
    groups: List[GroupMetric] = Field(..., description="Per-group statistical breakdowns")
    statistical_test: Optional[StatisticalTestResult] = Field(default=None, description="Between-groups statistical hypothesis test")
    top_group: str = Field(..., description="Group with highest mean")
    bottom_group: str = Field(..., description="Group with lowest mean")
    assumptions: List[str] = Field(default_factory=list, description="Methodological assumptions")
    limitations: List[str] = Field(default_factory=list, description="Dataset limitations")
    chart: Optional[ChartDataResponse] = Field(default=None, description="Plotly-ready comparison chart specification")


class TrendAnalysisRequest(BaseModel):
    date_column: str = Field(..., min_length=1, description="Date or datetime column for chronological sequencing")
    target_column: str = Field(..., min_length=1, description="Continuous numeric column to track across time")
    time_granularity: str = Field(default="month", description="Aggregation granularity: day, week, month, or year")


class TrendMetrics(BaseModel):
    direction: str = Field(..., description="Trajectory direction: Upward, Downward, or Stationary")
    slope: float = Field(..., description="Ordinary Least Squares (OLS) regression slope per period")
    intercept: float = Field(..., description="OLS regression y-intercept")
    r_squared: float = Field(..., description="Coefficient of determination R^2 in [0.0, 1.0]")
    p_value: float = Field(..., description="Two-tailed p-value of slope significance")
    is_significant: bool = Field(..., description="Whether trend slope is statistically significant (p < 0.05)")
    percent_change: float = Field(..., description="Overall percentage change between start and end fitted values")
    start_date: str = Field(..., description="Earliest evaluated period")
    end_date: str = Field(..., description="Latest evaluated period")
    start_value: float = Field(..., description="Actual value at start period")
    end_value: float = Field(..., description="Actual value at end period")
    total_periods: int = Field(..., description="Total chronological observation periods")
    rolling_window: int = Field(..., description="Window size used for moving average")


class TrendDataPoint(BaseModel):
    period: str = Field(..., description="Chronological period string (e.g. 2023-01)")
    actual: float = Field(..., description="Observed aggregated value")
    trend_line: float = Field(..., description="Fitted OLS regression trend value")
    moving_average: Optional[float] = Field(default=None, description="Smoothed moving average value")


class TrendAnalysisResponse(BaseModel):
    dataset_id: str = Field(..., description="Dataset identifier")
    date_column: str = Field(..., description="Date column analyzed")
    target_column: str = Field(..., description="Metric column analyzed")
    granularity: str = Field(..., description="Chronological granularity applied")
    metrics: TrendMetrics = Field(..., description="Summary regression and trend statistics")
    data_points: List[TrendDataPoint] = Field(..., description="Ordered time series observations with fitted values")
    assumptions: List[str] = Field(default_factory=list, description="Linear model assumptions")
    limitations: List[str] = Field(default_factory=list, description="Dataset and scope limitations")
    chart: Optional[ChartDataResponse] = Field(default=None, description="Plotly-ready trend and moving average visualization")


class ForecastRequest(BaseModel):
    date_column: str = Field(..., min_length=1, description="Date or datetime column")
    target_column: str = Field(..., min_length=1, description="Continuous numeric target column to project")
    horizon: int = Field(default=12, ge=1, le=50, description="Future forecast horizon in periods")
    time_granularity: str = Field(default="month", description="Time interval granularity: day, week, month, or year")
    model_type: str = Field(default="holt_linear", description="Forecasting algorithm: holt_linear, exponential_smoothing, or ols_trend")
    holdout_periods: int = Field(default=3, ge=1, le=12, description="Out-of-time validation holdout size for backtesting")


class EvaluationMetrics(BaseModel):
    validation_method: str = Field(..., description="Description of out-of-time evaluation methodology")
    train_periods: int = Field(..., description="Historical observations used for training split")
    test_periods: int = Field(..., description="Historical observations held out for out-of-sample testing")
    mae: float = Field(..., description="Mean Absolute Error on holdout test set")
    rmse: float = Field(..., description="Root Mean Squared Error on holdout test set")
    mape: Optional[float] = Field(default=None, description="Mean Absolute Percentage Error on holdout test set")
    r_squared: Optional[float] = Field(default=None, description="Goodness of fit on training split")


class HistoricalPoint(BaseModel):
    period: str = Field(..., description="Period string")
    actual: float = Field(..., description="Observed historical value")
    fitted: Optional[float] = Field(default=None, description="In-sample fitted value")
    is_holdout: bool = Field(default=False, description="Whether this period was in the out-of-time holdout test set")
    holdout_predicted: Optional[float] = Field(default=None, description="Out-of-time prediction during validation backtest")


class ForecastPoint(BaseModel):
    period: str = Field(..., description="Future period string")
    step: int = Field(..., description="Forecast step ahead h = 1, 2, ...")
    predicted: float = Field(..., description="Point forecast value")
    ci_80_lower: float = Field(..., description="Lower 80% prediction interval bound")
    ci_80_upper: float = Field(..., description="Upper 80% prediction interval bound")
    ci_95_lower: float = Field(..., description="Lower 95% prediction interval bound")
    ci_95_upper: float = Field(..., description="Upper 95% prediction interval bound")


class ForecastResponse(BaseModel):
    dataset_id: str = Field(..., description="Dataset identifier")
    date_column: str = Field(..., description="Date column used")
    target_column: str = Field(..., description="Target metric column forecasted")
    granularity: str = Field(..., description="Chronological granularity")
    model_type: str = Field(..., description="Model identifier used for projection")
    model_description: str = Field(..., description="Plain English description of model algorithm and parameters")
    evaluation: EvaluationMetrics = Field(..., description="Out-of-time holdout backtest evaluation diagnostics")
    historical: List[HistoricalPoint] = Field(..., description="Historical actuals, in-sample fitted values, and holdout backtest predictions")
    forecast: List[ForecastPoint] = Field(..., description="Future projected points with 80% and 95% prediction intervals")
    assumptions: List[str] = Field(default_factory=list, description="Model assumptions")
    limitations: List[str] = Field(default_factory=list, description="Methodological limitations")
    uncertainty_notice: str = Field(..., description="Clear disclosure regarding projection uncertainty and non-guaranteed outcomes")
    chart: Optional[ChartDataResponse] = Field(default=None, description="Plotly-ready forecast visualization with shaded confidence bands")


# --- Reports and Exports Schemas (Phase 7) ---

class ExportReportRequest(BaseModel):
    title: Optional[str] = Field(default="Executive Data Analysis & Quality Audit", description="Custom report document title")
    include_summary: bool = Field(default=True, description="Include executive dataset KPI summary")
    include_profiling: bool = True
    include_correlations: bool = True
    include_quality_warnings: bool = True
    selected_columns: Optional[List[str]] = Field(default=None, description="Optional subset of columns to document in report")


class ExportDataRequest(BaseModel):
    format: str = Field(default="csv", description="Target export format: csv or xlsx")
    columns: Optional[List[str]] = Field(default=None, description="Optional subset of columns to export")
    limit: Optional[int] = Field(default=None, ge=1, le=100000, description="Optional row export limit (up to 100,000)")
    include_summary: bool = Field(default=True, description="Include summary & profiling sheet in Excel exports")


class ExportTableRequest(BaseModel):
    format: str = Field(default="csv", description="Target export format: csv or xlsx")
    title: str = Field(default="Analysis Results Table", description="Table title")
    columns: List[str] = Field(..., min_length=1, description="Table column headers")
    rows: List[List[Any]] = Field(..., description="2D table rows")
    filename: Optional[str] = Field(default="analysis_export", description="Base download filename without extension")


class ReportMetadataResponse(BaseModel):
    dataset_id: str = Field(..., description="Dataset identifier")
    dataset_name: str = Field(..., description="Dataset title")
    row_count: int = Field(..., description="Total observations")
    column_count: int = Field(..., description="Total attributes")
    health_score: float = Field(..., description="Data health quality index 0-100")
    completeness_percentage: float = Field(..., description="Non-null cell percentage")
    duplicate_rows_count: int = Field(..., description="Identical duplicate records")
    duplicate_rows_percentage: float = Field(..., description="Duplicate rows percentage")
    file_size_bytes: int = Field(..., description="Raw dataset byte size")
    generated_at: str = Field(..., description="Report metadata generation timestamp ISO")




# --- Data Quality Assessment & Cleaning Schemas (Phase B) ---

class QualityIssue(BaseModel):
    id: str = Field(..., description="Unique issue identifier")
    category: str = Field(..., description="Issue category: missing_values, duplicate_rows, whitespace, inconsistent_casing, text_numbers, date_parsing, constant_columns, high_missing, outliers, ambiguous_values")
    severity: str = Field(..., description="Severity level: info, warning, critical")
    column: Optional[str] = Field(default=None, description="Affected column name if column-specific")
    title: str = Field(..., description="Short human-friendly title")
    description: str = Field(..., description="Detailed description of detected defect")
    affected_count: int = Field(default=0, description="Number of rows or cells affected")
    affected_percentage: float = Field(default=0.0, description="Percentage of rows or cells affected")
    can_auto_clean: bool = Field(default=True, description="Whether this issue can be safely addressed automatically")
    recommended_action: str = Field(..., description="Recommended remediation action")
    sample_values: List[str] = Field(default_factory=list, description="Sample of problematic values")


class QualityScoreBreakdown(BaseModel):
    base_score: float = 100.0
    completeness_deduction: float = Field(default=0.0, description="Deduction for missing/blank cells")
    duplicate_deduction: float = Field(default=0.0, description="Deduction for duplicate records")
    whitespace_deduction: float = Field(default=0.0, description="Deduction for untrimmed whitespace")
    inconsistent_casing_deduction: float = Field(default=0.0, description="Deduction for inconsistent category casing")
    type_issue_deduction: float = Field(default=0.0, description="Deduction for text numbers / date parsing issues")
    outlier_deduction: float = Field(default=0.0, description="Deduction for extreme outlier candidates")
    final_score: int = Field(..., description="Overall calculated data quality score from 0 to 100")
    formula_explanation: str = Field(..., description="Documented formula explaining how score was derived")


class QualityAssessmentResponse(BaseModel):
    dataset_id: str
    dataset_name: str
    version: str = Field(default="raw", description="Evaluated version: raw or cleaned")
    total_rows: int
    total_columns: int
    total_cells: int
    quality_score: int
    score_breakdown: QualityScoreBreakdown
    issues: List[QualityIssue] = Field(default_factory=list)
    has_cleaned_version: bool = Field(default=False)
    cleaning_summary: Optional[Dict[str, Any]] = None
    evaluated_at: str


class CleaningOperationRecord(BaseModel):
    step_id: str
    timestamp: str
    action: str = Field(..., description="Action name")
    column: Optional[str] = None
    parameters: Dict[str, Any] = Field(default_factory=dict)
    rows_affected: int = 0
    cells_affected: int = 0
    details: str
    sample_changes: List[Dict[str, Any]] = Field(default_factory=list)


class CleaningHistoryResponse(BaseModel):
    dataset_id: str
    has_cleaned_version: bool
    active_version: str = Field(default="raw", description="Currently active view: raw or cleaned")
    last_cleaned_at: Optional[str] = None
    total_operations: int = 0
    original_metrics: Dict[str, Any]
    cleaned_metrics: Optional[Dict[str, Any]] = None
    quality_score_before: int = 100
    quality_score_after: Optional[int] = None
    operations: List[CleaningOperationRecord] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    skipped_operations: List[str] = Field(default_factory=list)


class ApplyCleaningRequest(BaseModel):
    trim_whitespace: bool = True
    normalize_blanks: bool = True
    drop_duplicates: bool = True
    standardize_casing: bool = True
    coerce_numeric_strings: bool = True
    impute_missing: bool = True
    numeric_impute_strategy: str = Field(default="median", description="median, mean, zero, or none")
    categorical_impute_strategy: str = Field(default="mode_or_unknown", description="mode_or_unknown, unknown, or none")
    handle_outliers: bool = False
    outlier_strategy: str = Field(default="winsorize", description="winsorize, flag, or none")
    selected_columns: Optional[List[str]] = None


class CleanStepRequest(BaseModel):
    action: str = Field(..., description="Action name to execute")
    column: Optional[str] = None
    parameters: Dict[str, Any] = Field(default_factory=dict)


class CleanToggleRequest(BaseModel):
    version: str = Field(..., pattern="^(raw|cleaned)$", description="Version to activate ('raw' or 'cleaned')")


class CleanToggleResponse(BaseModel):
    dataset_id: str
    active_version: str
    message: str


# --- Dashboard Generation & Layout Schemas (Phase C) ---

class KPIComparison(BaseModel):
    period_column: Optional[str] = Field(default=None, description="Datetime column used for period comparison")
    current_value: float = Field(..., description="Value for current period")
    previous_value: Optional[float] = Field(default=None, description="Value for prior period")
    percentage_change: Optional[float] = Field(default=None, description="Percentage change (+/-)")
    is_positive: Optional[bool] = Field(default=None, description="Whether change is favorable")


class KPIDefinition(BaseModel):
    id: str = Field(..., description="Unique KPI identifier")
    label: str = Field(..., description="Display label for KPI")
    metric_column: str = Field(..., description="Column on which aggregation is computed")
    aggregation: str = Field(default="sum", description="Aggregation method: sum, avg, count, count_distinct, median, min, max")
    format: str = Field(default="number", description="Formatting style: number, currency, percentage")
    prefix: Optional[str] = Field(default=None, description="Prefix symbol e.g. $")
    suffix: Optional[str] = Field(default=None, description="Suffix symbol e.g. %")
    precision: int = Field(default=0, description="Decimal places")
    value: Optional[float] = Field(default=None, description="Computed raw numeric value")
    formatted_value: Optional[str] = Field(default=None, description="Human-friendly formatted value string")
    comparison: Optional[KPIComparison] = Field(default=None, description="Period-over-period delta")


class GridPosition(BaseModel):
    x: int = Field(default=0, ge=0, le=11, description="Grid column 0-11")
    y: int = Field(default=0, ge=0, description="Grid row position")
    w: int = Field(default=6, ge=1, le=12, description="Grid width span 1-12")
    h: int = Field(default=5, ge=1, le=20, description="Grid height span")


class DashboardChartSpec(BaseModel):
    id: str = Field(..., description="Unique chart component ID")
    title: str = Field(..., description="Card title")
    chart_type: str = Field(..., description="Chart type: line, bar, pie, scatter, histogram, box, heatmap, table")
    x_column: Optional[str] = Field(default=None, description="X-axis column")
    y_column: Optional[str] = Field(default=None, description="Y-axis column")
    z_column: Optional[str] = Field(default=None, description="Z-axis column (for 3D charts)")
    aggregation: Optional[str] = Field(default=None, description="Aggregation method")
    time_granularity: Optional[str] = Field(default=None, description="month, day, year")
    sort_order: Optional[str] = Field(default=None, description="asc, desc, none")
    color_column: Optional[str] = Field(default=None, description="Grouping / color column")
    table_columns: Optional[List[str]] = Field(default=None, description="Columns to display if chart_type is table")
    grid_position: GridPosition = Field(default_factory=GridPosition)
    chart_data: Optional[Dict[str, Any]] = Field(default=None, description="Pre-rendered Plotly chart data or table rows")
    omission_reason: Optional[str] = Field(default=None, description="Explanation if chart could not be rendered")


class FilterDefinition(BaseModel):
    column: str = Field(..., description="Column filtered on")
    operator: str = Field(default="equals", description="equals, in, between, greater_than, less_than")
    value: Any = Field(..., description="Selected filter value(s)")
    source_chart_id: Optional[str] = Field(default=None, description="Chart that triggered filter")


class DashboardConfig(BaseModel):
    id: str = Field(..., description="Unique dashboard ID e.g. dash_12345678")
    slug: Optional[str] = Field(default=None, description="URL-friendly human readable slug e.g. sales-performance")
    session_id: str = Field(..., description="Session identifier")
    dataset_id: str = Field(..., description="Associated dataset identifier")
    title: str = Field(..., description="Dashboard title")
    description: Optional[str] = Field(default=None, description="Dashboard summary description")
    use_cleaned_data: bool = Field(default=True, description="Whether dashboard uses cleaned or raw parquet")
    active_version: str = Field(default="cleaned", description="Active dataset version: raw or cleaned")
    created_at: str = Field(..., description="ISO creation timestamp")
    updated_at: str = Field(..., description="ISO last updated timestamp")
    kpis: List[KPIDefinition] = Field(default_factory=list, description="Top-level KPI metric cards")
    charts: List[DashboardChartSpec] = Field(default_factory=list, description="Curated visualization cards")
    global_filters: List[FilterDefinition] = Field(default_factory=list, description="Active dashboard cross-filters")
    layout_version: int = Field(default=1, description="Layout schema version")
    is_shared: bool = Field(default=False, description="Whether public sharing is enabled")
    share_token: Optional[str] = Field(default=None, description="Public sharing token if enabled")


class DashboardGenerateRequest(BaseModel):
    title: Optional[str] = Field(default=None, description="Optional custom dashboard title")
    use_cleaned: Optional[bool] = Field(default=None, description="Explicitly request raw or cleaned dataset")


class DashboardUpdateRequest(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    kpis: Optional[List[KPIDefinition]] = None
    charts: Optional[List[DashboardChartSpec]] = None
    global_filters: Optional[List[FilterDefinition]] = None


class DashboardListResponse(BaseModel):
    dashboards: List[DashboardConfig]
    total: int


class DashboardRenderDataRequest(BaseModel):
    filters: Optional[List[FilterDefinition]] = None


class DashboardRenderDataResponse(BaseModel):
    dashboard_id: str
    dataset_id: str
    active_version: str
    total_rows: int
    filtered_rows: int
    kpis: List[KPIDefinition]
    charts: Dict[str, Any] = Field(default_factory=dict, description="chart_id -> chart series payload or table rows")
    active_filters: List[FilterDefinition] = Field(default_factory=list)


# --- Interactive Dashboard & Chartboard Schemas (Phase D) ---

class CategoricalFilterOption(BaseModel):
    column: str
    cardinality: int
    sample_values: List[str]


class NumericFilterOption(BaseModel):
    column: str
    min_value: float
    max_value: float


class DateFilterOption(BaseModel):
    column: str
    min_date: Optional[str] = None
    max_date: Optional[str] = None


class DashboardFilterOptionsResponse(BaseModel):
    dashboard_id: str
    dataset_id: str
    date_filters: List[DateFilterOption] = Field(default_factory=list)
    category_filters: List[CategoricalFilterOption] = Field(default_factory=list)
    numeric_filters: List[NumericFilterOption] = Field(default_factory=list)


class ChartboardInstructionRequest(BaseModel):
    instruction: str = Field(..., description="Natural language editing instruction e.g. 'Change bar chart to line chart'")
    target_chart_id: Optional[str] = Field(default=None, description="Optional focused chart ID")


class ChartboardEditOperation(BaseModel):
    target_chart_id: Optional[str] = Field(default=None, description="Target chart ID affected by instruction")
    target_chart_title: Optional[str] = Field(default=None, description="Title of targeted chart")
    operation_type: str = Field(
        ...,
        description="change_chart_type, change_axis, change_aggregation, group_by, sort, add_filter, remove_filter, change_title, limit_rows, enable_3d, disable_3d, unknown"
    )
    proposed_changes: Dict[str, Any] = Field(default_factory=dict, description="Structured mutations to apply")
    explanation: str = Field(..., description="Concise human explanation of what the operation will do")
    is_valid: bool = Field(default=True, description="Whether the instruction is valid for this dataset")
    validation_error: Optional[str] = Field(default=None, description="Detailed explanation if invalid")
    alternative_suggestion: Optional[str] = Field(default=None, description="Suggested valid alternative if invalid")


class ChartboardInstructionResponse(BaseModel):
    instruction: str
    operation: ChartboardEditOperation
    can_undo: bool = Field(default=False)


class ChartboardApplyRequest(BaseModel):
    operation: ChartboardEditOperation


class DashboardUndoResponse(BaseModel):
    success: bool
    message: str
    restored_dashboard: Optional[DashboardConfig] = None
    history_depth: int = 0


# --- Clean URLs & Sharing Schemas (Phase E) ---

class DashboardShareResponse(BaseModel):
    share_token: str = Field(..., description="Cryptographically secure public share token")
    share_url: str = Field(..., description="Shareable relative or full URL for public viewing")
    is_active: bool = Field(default=True, description="Whether public sharing is currently active")
    created_at: str = Field(..., description="ISO creation timestamp")
    dashboard_id: str = Field(..., description="Target dashboard ID")
    dashboard_title: str = Field(..., description="Dashboard title")


class SharedDashboardView(BaseModel):
    dashboard_id: str = Field(..., description="Target dashboard ID")
    title: str = Field(..., description="Public dashboard title")
    description: Optional[str] = Field(default=None, description="Dashboard summary description")
    created_at: str = Field(..., description="ISO creation timestamp")
    updated_at: str = Field(..., description="ISO last updated timestamp")
    kpis: List[KPIDefinition] = Field(default_factory=list, description="Public KPI cards")
    charts: List[DashboardChartSpec] = Field(default_factory=list, description="Public chart configurations")
    is_shared: bool = Field(default=True, description="Sharing status")
    total_rows: int = Field(default=0, description="Total observations")



