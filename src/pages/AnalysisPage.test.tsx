import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';
import { DatasetContext } from '../context/DatasetContextDefinition';
import type { DatasetContextType } from '../context/DatasetContextDefinition';
import { AnalysisPage } from './AnalysisPage';
import { api } from '../services/api';
import type {
  DatasetMeta,
  CorrelationMatrixResponse,
  GroupSummaryResponse,
  TrendAnalysisResponse,
  ForecastResponse,
} from '../types/api';

vi.mock('plotly.js-dist-min', () => ({
  default: {
    react: vi.fn().mockResolvedValue(undefined),
    purge: vi.fn(),
    downloadImage: vi.fn().mockResolvedValue(undefined),
    Plots: {
      resize: vi.fn(),
    },
  },
}));

vi.mock('../services/api', () => ({
  api: {
    getCorrelationMatrix: vi.fn(),
    getGroupSummary: vi.fn(),
    getTrendAnalysis: vi.fn(),
    getForecast: vi.fn(),
  },
  parseApiError: vi.fn((err) => ({
    code: 'ANALYSIS_ERROR',
    message: err instanceof Error ? err.message : 'Analysis operation failed',
  })),
}));

// Mock ResizeObserver for jsdom
window.ResizeObserver = class ResizeObserver {
  observe() {}
  unobserve() {}
  disconnect() {}
};

const mockDataset: DatasetMeta = {
  id: 'dataset-analysis-001',
  session_id: 'session-xyz',
  name: 'Financial Performance',
  original_filename: 'finances.csv',
  file_type: 'csv',
  size_bytes: 45000,
  created_at: '2026-01-01T00:00:00Z',
  active_sheet: null,
  sheets: [],
  row_count: 500,
  column_count: 5,
  columns: [
    { name: 'date', inferred_type: 'datetime', null_count: 0, sample_values: ['2023-01-01'] },
    { name: 'segment', inferred_type: 'string', null_count: 0, sample_values: ['Enterprise', 'SMB'] },
    { name: 'region', inferred_type: 'string', null_count: 0, sample_values: ['North', 'South'] },
    { name: 'sales', inferred_type: 'float', null_count: 0, sample_values: [150.0, 220.5] },
    { name: 'profit', inferred_type: 'float', null_count: 0, sample_values: [35.0, 48.0] },
  ],
};

const mockCorrelationResponse: CorrelationMatrixResponse = {
  dataset_id: 'dataset-analysis-001',
  method: 'pearson',
  columns: ['sales', 'profit'],
  matrix: [
    [1.0, 0.94],
    [0.94, 1.0],
  ],
  pairs: [
    {
      col1: 'sales',
      col2: 'profit',
      coefficient: 0.94,
      abs_coefficient: 0.94,
      strength: 'Very Strong',
      direction: 'Positive',
      p_value: 0.0001,
      significant: true,
    },
  ],
  top_correlations: [],
  observations_count: 500,
  assumptions: ['Linearity assumed across numeric variables.'],
  limitations: ['Correlation does not imply causation.'],
  chart: {
    dataset_id: 'dataset-analysis-001',
    chart_type: 'heatmap',
    title: 'Correlation Heatmap',
    x_label: null,
    y_label: null,
    metadata: {},
    series: [
      {
        name: 'Correlation Heatmap',
        x: ['sales', 'profit'],
        y: ['sales', 'profit'],
        type: 'heatmap',
      },
    ],
  },
};

const mockGroupSummaryResponse: GroupSummaryResponse = {
  dataset_id: 'dataset-analysis-001',
  group_column: 'segment',
  target_column: 'sales',
  overall_mean: 185.25,
  overall_count: 500,
  groups: [
    {
      group_value: 'Enterprise',
      count: 250,
      mean: 230.5,
      std: 25.4,
      median: 228.0,
      min: 150.0,
      max: 310.0,
      q25: 210.0,
      q75: 250.0,
      iqr: 40.0,
      diff_from_overall_mean: 45.25,
      pct_diff_from_overall_mean: 24.4,
    },
    {
      group_value: 'SMB',
      count: 250,
      mean: 140.0,
      std: 18.2,
      median: 139.5,
      min: 100.0,
      max: 195.0,
      q25: 125.0,
      q75: 155.0,
      iqr: 30.0,
      diff_from_overall_mean: -45.25,
      pct_diff_from_overall_mean: -24.4,
    },
  ],
  statistical_test: {
    test_name: "Two-Sample Independent Student's t-test",
    statistic_name: 't-statistic',
    statistic_value: 12.45,
    p_value: 0.00001,
    degrees_of_freedom: '498',
    is_significant: true,
    interpretation: 'Statistically significant difference detected between segment groups.',
    assumptions: ['Normality of metric within groups.', 'Homogeneity of variance.'],
  },
  top_group: 'Enterprise',
  bottom_group: 'SMB',
  assumptions: ['Independent sampling across groups.'],
  limitations: ['Unobserved covariates may confound results.'],
  chart: {
    dataset_id: 'dataset-analysis-001',
    chart_type: 'bar',
    title: 'Mean sales by segment',
    x_label: 'segment',
    y_label: 'Mean sales',
    metadata: {},
    series: [
      {
        name: 'sales',
        x: ['Enterprise', 'SMB'],
        y: [230.5, 140.0],
        type: 'bar',
      },
    ],
  },
};

const mockTrendResponse: TrendAnalysisResponse = {
  dataset_id: 'dataset-analysis-001',
  date_column: 'date',
  target_column: 'sales',
  granularity: 'month',
  metrics: {
    direction: 'Upward',
    slope: 15.42,
    intercept: 100.5,
    r_squared: 0.92,
    p_value: 0.0002,
    is_significant: true,
    percent_change: 145.2,
    start_date: '2023-01',
    end_date: '2024-03',
    start_value: 105.0,
    end_value: 260.0,
    total_periods: 15,
    rolling_window: 3,
  },
  data_points: [
    { period: '2023-01', actual: 105.0, trend_line: 100.5, moving_average: 105.0 },
    { period: '2023-02', actual: 120.0, trend_line: 115.9, moving_average: 112.5 },
  ],
  assumptions: ['Linear constant rate of change trajectory.'],
  limitations: ['Past trends do not guarantee future continuation.'],
  chart: {
    dataset_id: 'dataset-analysis-001',
    chart_type: 'line',
    title: 'Chronological Trend: sales by month',
    x_label: 'Period (Month)',
    y_label: 'sales',
    metadata: {},
    series: [
      { name: 'Actual sales', x: ['2023-01', '2023-02'], y: [105.0, 120.0], type: 'scatter' },
    ],
  },
};

const mockForecastResponse: ForecastResponse = {
  dataset_id: 'dataset-analysis-001',
  date_column: 'date',
  target_column: 'sales',
  granularity: 'month',
  model_type: 'holt_linear',
  model_description: "Holt's Linear Exponential Smoothing with Level and Additive Trend",
  evaluation: {
    validation_method: 'Temporal Holdout Backtest',
    train_periods: 12,
    test_periods: 3,
    mae: 4.85,
    rmse: 6.12,
    mape: 2.8,
    r_squared: 0.95,
  },
  historical: [
    { period: '2023-01', actual: 105.0, fitted: 102.0, is_holdout: false, holdout_predicted: null },
  ],
  forecast: [
    {
      period: '2024-04',
      step: 1,
      predicted: 275.5,
      ci_80_lower: 268.0,
      ci_80_upper: 283.0,
      ci_95_lower: 260.0,
      ci_95_upper: 291.0,
    },
    {
      period: '2024-05',
      step: 2,
      predicted: 290.0,
      ci_80_lower: 280.0,
      ci_80_upper: 300.0,
      ci_95_lower: 270.0,
      ci_95_upper: 310.0,
    },
  ],
  assumptions: ['Historical trend dynamics persist into forecast horizon.'],
  limitations: ['Structural breaks and economic shocks cannot be predicted.'],
  uncertainty_notice:
    'Time-series projections represent mathematical scenario modeling, not guaranteed outcomes.',
  chart: {
    dataset_id: 'dataset-analysis-001',
    chart_type: 'line',
    title: 'Time-Series Forecast: sales',
    x_label: 'Period',
    y_label: 'sales',
    metadata: {},
    series: [
      { name: 'Historical Actuals', x: ['2023-01'], y: [105.0], type: 'scatter' },
      { name: 'Forecast Projection', x: ['2024-04', '2024-05'], y: [275.5, 290.0], type: 'scatter' },
    ],
  },
};

const renderWithContext = (contextOverrides: Partial<DatasetContextType> = {}) => {
  const defaultContext: DatasetContextType = {
    sessionId: 'session-xyz',
    datasets: [mockDataset],
    setDatasets: vi.fn(),
    activeDataset: mockDataset,
    setActiveDataset: vi.fn(),
    isLoadingDatasets: false,
    fetchDatasets: vi.fn(),
    backendHealth: null,
    isBackendOnline: true,
    isCheckingHealth: false,
    checkHealth: vi.fn(),
    ...contextOverrides,
  };

  return render(
    <BrowserRouter>
      <DatasetContext.Provider value={defaultContext}>
        <AnalysisPage />
      </DatasetContext.Provider>
    </BrowserRouter>
  );
};

describe('AnalysisPage Component', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders empty state when no datasets are uploaded', () => {
    renderWithContext({ datasets: [], activeDataset: null });
    expect(screen.getByText(/no datasets available/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /upload dataset/i })).toBeInTheDocument();
  });

  it('renders all 4 tabs and allows tab navigation', () => {
    renderWithContext();
    expect(screen.getByRole('button', { name: /correlation analysis/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /group summaries/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /chronological trends/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /time-series forecasting/i })).toBeInTheDocument();

    // Default tab is Correlation Analysis
    expect(screen.getByText(/correlation matrix configuration/i)).toBeInTheDocument();

    // Switch to Group tab
    fireEvent.click(screen.getByRole('button', { name: /group summaries/i }));
    expect(screen.getByText(/group comparison & statistical test setup/i)).toBeInTheDocument();

    // Switch to Trend tab
    fireEvent.click(screen.getByRole('button', { name: /chronological trends/i }));
    expect(screen.getByText(/trend trajectory configuration/i)).toBeInTheDocument();

    // Switch to Forecast tab
    fireEvent.click(screen.getByRole('button', { name: /time-series forecasting/i }));
    expect(screen.getByText(/time-series forecasting configuration/i)).toBeInTheDocument();
  });

  it('computes and displays correlation matrix, heatmap, and pairs table', async () => {
    vi.mocked(api.getCorrelationMatrix).mockResolvedValueOnce(mockCorrelationResponse);
    renderWithContext();

    const computeBtn = screen.getByRole('button', { name: /compute correlation matrix/i });
    expect(computeBtn).not.toBeDisabled();
    fireEvent.click(computeBtn);

    expect(api.getCorrelationMatrix).toHaveBeenCalledWith('dataset-analysis-001', {
      method: 'pearson',
      columns: ['sales', 'profit'],
    });

    await waitFor(() => {
      expect(screen.getByText(/top pairwise correlations/i)).toBeInTheDocument();
    });

    expect(screen.getByText('Very Strong')).toBeInTheDocument();
    expect(screen.getByText('Positive')).toBeInTheDocument();
    expect(screen.getByText('0.9400')).toBeInTheDocument();
    expect(screen.getByText(/linearity assumed across numeric variables/i)).toBeInTheDocument();
    expect(screen.getByText(/correlation does not imply causation/i)).toBeInTheDocument();
  });

  it('computes and displays group comparisons with Student t-test', async () => {
    vi.mocked(api.getGroupSummary).mockResolvedValueOnce(mockGroupSummaryResponse);
    renderWithContext();

    fireEvent.click(screen.getByRole('button', { name: /group summaries/i }));

    const analyzeBtn = screen.getByRole('button', { name: /analyze groups/i });
    fireEvent.click(analyzeBtn);

    expect(api.getGroupSummary).toHaveBeenCalledWith('dataset-analysis-001', {
      group_column: 'segment',
      target_column: 'sales',
    });

    await waitFor(() => {
      expect(screen.getByText(/two-sample independent student's t-test/i)).toBeInTheDocument();
    });

    expect(screen.getByText(/statistically significant \(p < 0.05\)/i)).toBeInTheDocument();
    expect(screen.getByText('12.4500')).toBeInTheDocument();
    expect(screen.getByText('Enterprise')).toBeInTheDocument();
    expect(screen.getByText('SMB')).toBeInTheDocument();
    expect(screen.getByText('230.50')).toBeInTheDocument();
  });

  it('computes and displays chronological trend analysis with OLS slope', async () => {
    vi.mocked(api.getTrendAnalysis).mockResolvedValueOnce(mockTrendResponse);
    renderWithContext();

    fireEvent.click(screen.getByRole('button', { name: /chronological trends/i }));

    const detectBtn = screen.getByRole('button', { name: /detect trajectory/i });
    fireEvent.click(detectBtn);

    expect(api.getTrendAnalysis).toHaveBeenCalledWith('dataset-analysis-001', {
      date_column: 'date',
      target_column: 'sales',
      time_granularity: 'month',
    });

    await waitFor(() => {
      expect(screen.getByText('Upward')).toBeInTheDocument();
    });

    expect(screen.getByText('+15.4200')).toBeInTheDocument();
    expect(screen.getByText('92.0%')).toBeInTheDocument();
  });

  it('computes and displays forecasting with out-of-time evaluation and uncertainty disclaimer', async () => {
    vi.mocked(api.getForecast).mockResolvedValueOnce(mockForecastResponse);
    renderWithContext();

    fireEvent.click(screen.getByRole('button', { name: /time-series forecasting/i }));

    const forecastBtn = screen.getByRole('button', { name: /generate forecast/i });
    fireEvent.click(forecastBtn);

    expect(api.getForecast).toHaveBeenCalledWith('dataset-analysis-001', {
      date_column: 'date',
      target_column: 'sales',
      horizon: 6,
      time_granularity: 'month',
      model_type: 'holt_linear',
      holdout_periods: 3,
    });

    await waitFor(() => {
      expect(screen.getByText(/important notice on projection uncertainty/i)).toBeInTheDocument();
    });

    expect(screen.getByText(/not guaranteed outcomes/i)).toBeInTheDocument();
    expect(screen.getByText('4.85')).toBeInTheDocument(); // MAE
    expect(screen.getByText('6.12')).toBeInTheDocument(); // RMSE
    expect(screen.getByText('2.8%')).toBeInTheDocument(); // MAPE
    expect(screen.getByText('275.50')).toBeInTheDocument(); // Projected value
    expect(screen.getByText('[268.00 — 283.00]')).toBeInTheDocument(); // 80% CI
  });

  it('handles API errors gracefully', async () => {
    vi.mocked(api.getCorrelationMatrix).mockRejectedValueOnce(new Error('At least 2 numeric columns required'));
    renderWithContext();

    fireEvent.click(screen.getByRole('button', { name: /compute correlation matrix/i }));

    await waitFor(() => {
      expect(screen.getByText(/at least 2 numeric columns required/i)).toBeInTheDocument();
    });
  });
});
