export interface HealthResponse {
  status: string;
  app_name: string;
  version: string;
  timestamp: string;
  python_version: string;
  environment: string;
  debug_mode: boolean;
}

export interface ApiErrorDetail {
  code: string;
  message: string;
  details?: unknown;
}

export interface ApiResponse<T = unknown> {
  success: boolean;
  message?: string;
  data?: T;
  error?: ApiErrorDetail;
}

export interface ColumnMeta {
  name: string;
  inferred_type: 'integer' | 'float' | 'string' | 'datetime' | 'boolean' | string;
  null_count: number;
  sample_values: unknown[];
}

export interface DatasetMeta {
  id: string;
  session_id: string;
  name: string;
  original_filename: string;
  file_type: 'csv' | 'tsv' | 'xlsx' | 'xls' | string;
  size_bytes: number;
  created_at: string;
  active_sheet?: string | null;
  sheets: string[];
  row_count: number;
  column_count: number;
  columns: ColumnMeta[];
}

export interface DatasetListResponse {
  datasets: DatasetMeta[];
  total: number;
}

export interface DatasetPreviewResponse {
  dataset_id: string;
  name: string;
  page: number;
  page_size: number;
  total_rows: number;
  total_pages: number;
  columns: ColumnMeta[];
  rows: Record<string, unknown>[];
}

// --- Profiling & EDA Types (Phase 3) ---

export interface HistogramBin {
  bin_start: number;
  bin_end: number;
  count: number;
}

export interface CategoricalFrequency {
  value: string;
  count: number;
  percentage: number;
}

export interface NumericStats {
  count: number;
  null_count: number;
  null_percentage: number;
  mean?: number | null;
  std?: number | null;
  min?: number | null;
  max?: number | null;
  q25?: number | null;
  median?: number | null;
  q75?: number | null;
  iqr?: number | null;
  skewness?: number | null;
  outliers_count: number;
  outliers_percentage: number;
  zeros_count: number;
  zeros_percentage: number;
  negatives_count: number;
  negatives_percentage: number;
  histogram: HistogramBin[];
}

export interface CategoricalStats {
  count: number;
  null_count: number;
  null_percentage: number;
  distinct_count: number;
  unique_ratio: number;
  top_values: CategoricalFrequency[];
}

export interface DatetimeStats {
  count: number;
  null_count: number;
  null_percentage: number;
  distinct_count: number;
  min_date?: string | null;
  max_date?: string | null;
  duration_days?: number | null;
}

export interface ColumnQualityWarning {
  code: string;
  level: 'info' | 'warning' | 'critical';
  message: string;
}

export interface ColumnProfile {
  name: string;
  inferred_type: string;
  semantic_type: 'numeric' | 'categorical' | 'datetime' | 'boolean' | 'text' | 'id' | 'unknown' | string;
  is_heuristic: boolean;
  row_count: number;
  non_null_count: number;
  null_count: number;
  null_percentage: number;
  distinct_count: number;
  unique_ratio: number;
  warnings: ColumnQualityWarning[];
  numeric_stats?: NumericStats | null;
  categorical_stats?: CategoricalStats | null;
  datetime_stats?: DatetimeStats | null;
}

export interface QualityWarning {
  code: string;
  level: 'info' | 'warning' | 'critical';
  title: string;
  message: string;
  affected_columns: string[];
}

export interface DatasetProfileResponse {
  dataset_id: string;
  name: string;
  row_count: number;
  column_count: number;
  total_cells: number;
  total_missing_cells: number;
  completeness_percentage: number;
  duplicate_rows_count: number;
  duplicate_rows_percentage: number;
  memory_footprint_bytes: number;
  memory_footprint_human: string;
  file_size_bytes: number;
  health_score: number;
  columns: ColumnProfile[];
  warnings: QualityWarning[];
  generated_at: string;
}

// --- Visualization & Charting Types (Phase 4) ---

export type ChartType = 'bar' | 'line' | 'scatter' | 'histogram' | 'box' | 'heatmap' | 'pie';
export type AggregationMethod = 'none' | 'count' | 'sum' | 'avg' | 'min' | 'max' | 'median';

export interface ChartConfigRequest {
  chart_type: ChartType | string;
  x_column?: string | null;
  y_column?: string | null;
  aggregation?: AggregationMethod | string;
  group_column?: string | null;
  color_column?: string | null;
  bins?: number;
  limit?: number;
  sort_order?: 'desc' | 'asc' | 'none';
  selected_columns?: string[];
  title?: string;
}

export interface ChartSeries {
  type: string;
  name?: string;
  x?: unknown[];
  y?: unknown[];
  z?: (number | null)[][];
  labels?: string[];
  values?: (number | null)[];
  mode?: string;
  marker?: Record<string, unknown>;
  line?: Record<string, unknown>;
  [key: string]: unknown;
}

export interface ChartDataResponse {
  dataset_id: string;
  chart_type: ChartType | string;
  title: string;
  x_label?: string | null;
  y_label?: string | null;
  series: ChartSeries[];
  metadata: {
    total_points?: number;
    points_returned?: number;
    aggregation?: string;
    limit?: number;
    matrix_size?: string;
    categories_count?: number;
    groups_count?: number;
    bins?: number;
    message?: string;
    [key: string]: unknown;
  };
}

export interface ChartRecommendation {
  id: string;
  chart_type: ChartType;
  title: string;
  rationale: string;
  x_column?: string | null;
  y_column?: string | null;
  aggregation: AggregationMethod | string;
  badge_label: string;
  score: number;
}

export interface ChartRecommendationsResponse {
  dataset_id: string;
  recommendations: ChartRecommendation[];
}

// --- Natural Language Querying (NLQ) Types (Phase 5) ---

export interface NLQueryRequest {
  question: string;
  conversation_id?: string | null;
}

export interface TableData {
  columns: string[];
  column_types: string[];
  rows: (string | number | boolean | null)[][];
  total_rows: number;
}

export interface NLQueryResponse {
  query_id: string;
  question: string;
  intent: string;
  status: 'success' | 'ambiguous' | 'unsupported' | 'error';
  answer: string;
  sql_query?: string | null;
  columns_used: string[];
  aggregation_used?: string | null;
  table_data?: TableData | null;
  chart?: ChartDataResponse | null;
  assumptions: string[];
  limitations: string[];
  follow_up_suggestions: string[];
}

export interface QuerySuggestionsResponse {
  dataset_id: string;
  suggestions: string[];
}

export interface AIStatusResponse {
  provider: string;
  is_external: boolean;
  model_name: string;
  is_active: boolean;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: string;
  response?: NLQueryResponse;
  isLoading?: boolean;
}

// --- Advanced Analytics Types (Phase 6) ---

export interface CorrelationRequest {
  columns?: string[];
  method?: 'pearson' | 'spearman' | string;
}

export interface CorrelationPair {
  col1: string;
  col2: string;
  coefficient: number;
  abs_coefficient: number;
  strength: 'Very Strong' | 'Strong' | 'Moderate' | 'Weak' | 'Negligible' | string;
  direction: 'Positive' | 'Negative' | 'Neutral' | string;
  p_value: number;
  significant: boolean;
}

export interface CorrelationMatrixResponse {
  dataset_id: string;
  method: string;
  columns: string[];
  matrix: number[][];
  pairs: CorrelationPair[];
  top_correlations: CorrelationPair[];
  observations_count: number;
  assumptions: string[];
  limitations: string[];
  chart?: ChartDataResponse | null;
}

export interface GroupSummaryRequest {
  group_column: string;
  target_column: string;
}

export interface GroupMetric {
  group_value: string;
  count: number;
  mean: number;
  std?: number | null;
  median: number;
  min: number;
  max: number;
  q25: number;
  q75: number;
  iqr: number;
  diff_from_overall_mean: number;
  pct_diff_from_overall_mean?: number | null;
}

export interface StatisticalTestResult {
  test_name: string;
  statistic_name: string;
  statistic_value: number;
  p_value: number;
  degrees_of_freedom: string;
  is_significant: boolean;
  interpretation: string;
  assumptions: string[];
}

export interface GroupSummaryResponse {
  dataset_id: string;
  group_column: string;
  target_column: string;
  overall_mean: number;
  overall_count: number;
  groups: GroupMetric[];
  statistical_test?: StatisticalTestResult | null;
  top_group: string;
  bottom_group: string;
  assumptions: string[];
  limitations: string[];
  chart?: ChartDataResponse | null;
}

export interface TrendAnalysisRequest {
  date_column: string;
  target_column: string;
  time_granularity?: 'day' | 'week' | 'month' | 'year' | string;
}

export interface TrendMetrics {
  direction: 'Upward' | 'Downward' | 'Stationary' | string;
  slope: number;
  intercept: number;
  r_squared: number;
  p_value: number;
  is_significant: boolean;
  percent_change: number;
  start_date: string;
  end_date: string;
  start_value: number;
  end_value: number;
  total_periods: number;
  rolling_window: number;
}

export interface TrendDataPoint {
  period: string;
  actual: number;
  trend_line: number;
  moving_average?: number | null;
}

export interface TrendAnalysisResponse {
  dataset_id: string;
  date_column: string;
  target_column: string;
  granularity: string;
  metrics: TrendMetrics;
  data_points: TrendDataPoint[];
  assumptions: string[];
  limitations: string[];
  chart?: ChartDataResponse | null;
}

export interface ForecastRequest {
  date_column: string;
  target_column: string;
  horizon?: number;
  time_granularity?: 'day' | 'week' | 'month' | 'year' | string;
  model_type?: 'holt_linear' | 'exponential_smoothing' | 'ols_trend' | string;
  holdout_periods?: number;
}

export interface EvaluationMetrics {
  validation_method: string;
  train_periods: number;
  test_periods: number;
  mae: number;
  rmse: number;
  mape?: number | null;
  r_squared?: number | null;
}

export interface HistoricalPoint {
  period: string;
  actual: number;
  fitted?: number | null;
  is_holdout: boolean;
  holdout_predicted?: number | null;
}

export interface ForecastPoint {
  period: string;
  step: number;
  predicted: number;
  ci_80_lower: number;
  ci_80_upper: number;
  ci_95_lower: number;
  ci_95_upper: number;
}

export interface ForecastResponse {
  dataset_id: string;
  date_column: string;
  target_column: string;
  granularity: string;
  model_type: string;
  model_description: string;
  evaluation: EvaluationMetrics;
  historical: HistoricalPoint[];
  forecast: ForecastPoint[];
  assumptions: string[];
  limitations: string[];
  uncertainty_notice: string;
  chart?: ChartDataResponse | null;
}

// --- Reports & Exports Types (Phase 7) ---

export interface ExportReportRequest {
  title?: string;
  include_summary?: boolean;
  include_profiling?: boolean;
  include_correlations?: boolean;
  include_quality_warnings?: boolean;
  selected_columns?: string[];
}

export interface ExportDataRequest {
  format?: 'csv' | 'xlsx' | string;
  columns?: string[];
  limit?: number;
  include_summary?: boolean;
}

export interface ExportTableRequest {
  format: 'csv' | 'xlsx';
  title: string;
  columns: string[];
  rows: (string | number | boolean | null)[][];
  filename?: string;
}

export interface ReportMetadataResponse {
  dataset_id: string;
  dataset_name: string;
  row_count: number;
  column_count: number;
  health_score: number;
  completeness_percentage: number;
  duplicate_rows_count: number;
  duplicate_rows_percentage: number;
  file_size_bytes: number;
  generated_at: string;
}

// --- Safe Data Cleaning Types (Phase B) ---

export interface QualityIssue {
  id: string;
  category:
    | 'missing_values'
    | 'duplicate_rows'
    | 'whitespace'
    | 'inconsistent_casing'
    | 'text_numbers'
    | 'date_parsing'
    | 'constant_columns'
    | 'high_missing'
    | 'outliers'
    | 'ambiguous_values'
    | string;
  severity: 'info' | 'warning' | 'critical';
  column?: string | null;
  title: string;
  description: string;
  affected_count: number;
  affected_percentage: number;
  can_auto_clean: boolean;
  recommended_action: string;
  sample_values?: string[];
}

export interface QualityScoreBreakdown {
  base_score: number;
  completeness_deduction: number;
  duplicate_deduction: number;
  whitespace_deduction: number;
  inconsistent_casing_deduction: number;
  type_issue_deduction: number;
  outlier_deduction: number;
  final_score: number;
  formula_explanation: string;
}

export interface QualityAssessmentResponse {
  dataset_id: string;
  dataset_name: string;
  version: 'raw' | 'cleaned' | string;
  total_rows: number;
  total_columns: number;
  total_cells: number;
  quality_score: number;
  score_breakdown: QualityScoreBreakdown;
  issues: QualityIssue[];
  has_cleaned_version: boolean;
  cleaning_summary?: {
    total_operations: number;
    last_cleaned_at?: string;
    quality_score_before?: number;
    quality_score_after?: number;
  } | null;
  evaluated_at: string;
}

export interface CleaningOperationRecord {
  step_id: string;
  timestamp: string;
  action: string;
  column?: string | null;
  details: string;
  rows_affected: number;
  cells_affected: number;
  values_changed_sample: string[];
}

export interface CleaningHistoryResponse {
  dataset_id: string;
  has_cleaned_version: boolean;
  active_version: 'raw' | 'cleaned' | string;
  last_cleaned_at?: string | null;
  total_operations: number;
  original_metrics: Record<string, unknown>;
  cleaned_metrics?: Record<string, unknown> | null;
  quality_score_before: number;
  quality_score_after?: number | null;
  operations: CleaningOperationRecord[];
  warnings: string[];
  skipped_operations: string[];
}

export interface ApplyCleaningRequest {
  trim_whitespace?: boolean;
  normalize_blanks?: boolean;
  drop_duplicates?: boolean;
  standardize_casing?: boolean;
  coerce_numeric_strings?: boolean;
  impute_missing?: boolean;
  numeric_impute_strategy?: 'median' | 'mean' | 'zero' | 'none';
  categorical_impute_strategy?: 'mode_or_unknown' | 'unknown' | 'none';
  handle_outliers?: boolean;
  outlier_strategy?: 'winsorize' | 'flag' | 'none';
  selected_columns?: string[];
}

export interface CleanToggleRequest {
  version: 'raw' | 'cleaned';
}

export interface CleanToggleResponse {
  dataset_id: string;
  active_version: 'raw' | 'cleaned' | string;
  message: string;
}

// --- Automatic Dashboard Generation Types (Phase C) ---

export interface KPIComparison {
  period_column?: string | null;
  current_value: number;
  previous_value?: number | null;
  percentage_change?: number | null;
  is_positive?: boolean | null;
}

export interface KPIDefinition {
  id: string;
  label: string;
  metric_column: string;
  aggregation: 'sum' | 'avg' | 'count' | 'count_distinct' | 'median' | 'min' | 'max' | string;
  format: 'number' | 'currency' | 'percentage' | string;
  prefix?: string | null;
  suffix?: string | null;
  precision: number;
  value?: number | null;
  formatted_value?: string | null;
  comparison?: KPIComparison | null;
}

export interface GridPosition {
  x: number;
  y: number;
  w: number;
  h: number;
}

export interface DashboardChartSpec {
  id: string;
  title: string;
  chart_type: 'line' | 'bar' | 'pie' | 'scatter' | 'histogram' | 'box' | 'heatmap' | 'table' | string;
  x_column?: string | null;
  y_column?: string | null;
  z_column?: string | null;
  aggregation?: string | null;
  time_granularity?: string | null;
  sort_order?: string | null;
  color_column?: string | null;
  table_columns?: string[] | null;
  grid_position: GridPosition;
  chart_data?:
    | ChartDataResponse
    | { rows: Record<string, unknown>[]; columns: string[]; total_rows: number }
    | Record<string, unknown>
    | null;
  omission_reason?: string | null;
}

export interface FilterDefinition {
  column: string;
  operator: 'equals' | 'in' | 'between' | 'greater_than' | 'less_than' | string;
  value: unknown;
  source_chart_id?: string | null;
}

export interface DashboardConfig {
  id: string;
  slug?: string | null;
  session_id: string;
  dataset_id: string;
  title: string;
  description?: string | null;
  use_cleaned_data: boolean;
  active_version: 'raw' | 'cleaned' | string;
  created_at: string;
  updated_at: string;
  kpis: KPIDefinition[];
  charts: DashboardChartSpec[];
  global_filters: FilterDefinition[];
  layout_version: number;
  is_shared?: boolean;
  share_token?: string | null;
}

export interface DashboardGenerateRequest {
  title?: string | null;
  use_cleaned?: boolean | null;
}

export interface DashboardUpdateRequest {
  title?: string | null;
  description?: string | null;
  kpis?: KPIDefinition[] | null;
  charts?: DashboardChartSpec[] | null;
  global_filters?: FilterDefinition[] | null;
}

export interface DashboardListResponse {
  dashboards: DashboardConfig[];
  total: number;
}

export interface DashboardRenderDataRequest {
  filters?: FilterDefinition[] | null;
}

export interface DashboardRenderDataResponse {
  dashboard_id: string;
  dataset_id: string;
  active_version: string;
  total_rows: number;
  filtered_rows: number;
  kpis: KPIDefinition[];
  charts: Record<string, unknown>;
  active_filters: FilterDefinition[];
}

// --- Interactive Dashboard & Chartboard Types (Phase D) ---

export interface CategoricalFilterOption {
  column: string;
  cardinality: number;
  sample_values: string[];
}

export interface NumericFilterOption {
  column: string;
  min_value: number;
  max_value: number;
}

export interface DateFilterOption {
  column: string;
  min_date?: string | null;
  max_date?: string | null;
}

export interface DashboardFilterOptionsResponse {
  dashboard_id: string;
  dataset_id: string;
  date_filters: DateFilterOption[];
  category_filters: CategoricalFilterOption[];
  numeric_filters: NumericFilterOption[];
}

export interface ChartboardInstructionRequest {
  instruction: string;
  target_chart_id?: string | null;
}

export interface ChartboardEditOperation {
  target_chart_id?: string | null;
  target_chart_title?: string | null;
  operation_type:
    | 'change_chart_type'
    | 'change_axis'
    | 'change_aggregation'
    | 'group_by'
    | 'sort'
    | 'add_filter'
    | 'remove_filter'
    | 'change_title'
    | 'limit_rows'
    | 'enable_3d'
    | 'disable_3d'
    | 'unknown'
    | string;
  proposed_changes: Record<string, unknown>;
  explanation: string;
  is_valid: boolean;
  validation_error?: string | null;
  alternative_suggestion?: string | null;
}

export interface ChartboardInstructionResponse {
  instruction: string;
  operation: ChartboardEditOperation;
  can_undo: boolean;
}

export interface ChartboardApplyRequest {
  operation: ChartboardEditOperation;
}

export interface DashboardUndoResponse {
  success: boolean;
  message: string;
  restored_dashboard?: DashboardConfig | null;
  history_depth: number;
}

// --- Clean URLs & Sharing Types (Phase E) ---

export interface DashboardShareResponse {
  share_token: string;
  share_url: string;
  is_active: boolean;
  created_at: string;
  dashboard_id: string;
  dashboard_title: string;
}

export interface SharedDashboardView {
  dashboard_id: string;
  title: string;
  description?: string | null;
  created_at: string;
  updated_at: string;
  kpis: KPIDefinition[];
  charts: DashboardChartSpec[];
  is_shared: boolean;
  total_rows: number;
}






