import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';
import { DatasetContext } from '../context/DatasetContextDefinition';
import type { DatasetContextType } from '../context/DatasetContextDefinition';
import { ProfilingPage } from './ProfilingPage';
import { api } from '../services/api';
import type { DatasetMeta, DatasetProfileResponse } from '../types/api';

vi.mock('../services/api', () => ({
  api: {
    getDatasetProfile: vi.fn(),
  },
  parseApiError: vi.fn((err) => ({
    code: 'TEST_ERROR',
    message: err instanceof Error ? err.message : 'Profiling failed',
  })),
}));

const mockDataset: DatasetMeta = {
  id: 'dataset-profile-123',
  session_id: 'session-xyz',
  name: 'Ecommerce Analytics',
  original_filename: 'ecommerce.csv',
  file_type: 'csv',
  size_bytes: 45000,
  created_at: '2026-01-01T00:00:00Z',
  active_sheet: null,
  sheets: [],
  row_count: 500,
  column_count: 3,
  columns: [
    { name: 'order_id', inferred_type: 'integer', null_count: 0, sample_values: [101] },
    { name: 'amount', inferred_type: 'float', null_count: 10, sample_values: [49.99] },
    { name: 'status', inferred_type: 'string', null_count: 0, sample_values: ['completed'] },
  ],
};

const mockProfile: DatasetProfileResponse = {
  dataset_id: 'dataset-profile-123',
  name: 'Ecommerce Analytics',
  row_count: 500,
  column_count: 3,
  total_cells: 1500,
  total_missing_cells: 10,
  completeness_percentage: 99.33,
  duplicate_rows_count: 2,
  duplicate_rows_percentage: 0.4,
  memory_footprint_bytes: 42100,
  memory_footprint_human: '41.1 KB',
  file_size_bytes: 38200,
  health_score: 96,
  warnings: [
    {
      code: 'DUPLICATE_ROWS',
      level: 'info',
      title: 'Duplicate Rows Detected',
      message: '2 duplicate row(s) found.',
      affected_columns: [],
    },
  ],
  columns: [
    {
      name: 'order_id',
      inferred_type: 'integer',
      semantic_type: 'id',
      is_heuristic: true,
      row_count: 500,
      non_null_count: 500,
      null_count: 0,
      null_percentage: 0.0,
      distinct_count: 500,
      unique_ratio: 1.0,
      warnings: [],
      numeric_stats: {
        count: 500,
        null_count: 0,
        null_percentage: 0.0,
        mean: 350.5,
        std: 144.4,
        min: 101,
        max: 600,
        q25: 225,
        median: 350,
        q75: 475,
        iqr: 250,
        skewness: 0.0,
        outliers_count: 0,
        outliers_percentage: 0.0,
        zeros_count: 0,
        zeros_percentage: 0.0,
        negatives_count: 0,
        negatives_percentage: 0.0,
        histogram: [
          { bin_start: 101, bin_end: 200, count: 100 },
          { bin_start: 201, bin_end: 300, count: 100 },
        ],
      },
    },
    {
      name: 'amount',
      inferred_type: 'float',
      semantic_type: 'numeric',
      is_heuristic: false,
      row_count: 500,
      non_null_count: 490,
      null_count: 10,
      null_percentage: 2.0,
      distinct_count: 320,
      unique_ratio: 0.653,
      warnings: [],
      numeric_stats: {
        count: 490,
        null_count: 10,
        null_percentage: 2.0,
        mean: 75.25,
        std: 28.1,
        min: 5.0,
        max: 250.0,
        q25: 45.0,
        median: 72.0,
        q75: 98.0,
        iqr: 53.0,
        skewness: 0.85,
        outliers_count: 4,
        outliers_percentage: 0.82,
        zeros_count: 0,
        zeros_percentage: 0.0,
        negatives_count: 0,
        negatives_percentage: 0.0,
        histogram: [
          { bin_start: 5.0, bin_end: 50.0, count: 120 },
          { bin_start: 50.1, bin_end: 100.0, count: 250 },
        ],
      },
    },
    {
      name: 'status',
      inferred_type: 'string',
      semantic_type: 'categorical',
      is_heuristic: true,
      row_count: 500,
      non_null_count: 500,
      null_count: 0,
      null_percentage: 0.0,
      distinct_count: 3,
      unique_ratio: 0.006,
      warnings: [],
      categorical_stats: {
        count: 500,
        null_count: 0,
        null_percentage: 0.0,
        distinct_count: 3,
        unique_ratio: 0.006,
        top_values: [
          { value: 'completed', count: 350, percentage: 70.0 },
          { value: 'pending', count: 100, percentage: 20.0 },
          { value: 'refunded', count: 50, percentage: 10.0 },
        ],
      },
    },
  ],
  generated_at: '2026-01-01T00:00:00Z',
};

function renderWithContext(contextOverrides: Partial<DatasetContextType> = {}) {
  const defaultContext: DatasetContextType = {
    sessionId: 'session-xyz',
    activeDataset: mockDataset,
    setActiveDataset: vi.fn(),
    datasets: [mockDataset],
    setDatasets: vi.fn(),
    isLoadingDatasets: false,
    fetchDatasets: vi.fn().mockResolvedValue(undefined),
    backendHealth: null,
    isBackendOnline: true,
    isCheckingHealth: false,
    checkHealth: vi.fn().mockResolvedValue(undefined),
    ...contextOverrides,
  };

  return render(
    <DatasetContext.Provider value={defaultContext}>
      <BrowserRouter>
        <ProfilingPage />
      </BrowserRouter>
    </DatasetContext.Provider>
  );
}

describe('ProfilingPage Component', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders empty state when no datasets exist', () => {
    renderWithContext({
      activeDataset: null,
      datasets: [],
    });

    expect(
      screen.getByText(/no datasets available for profiling/i)
    ).toBeInTheDocument();
    expect(
      screen.getByRole('button', { name: /go to dataset management/i })
    ).toBeInTheDocument();
  });

  it('loads and renders dataset overview and column profiling data', async () => {
    vi.mocked(api.getDatasetProfile).mockResolvedValue(mockProfile);

    renderWithContext();

    // Verify header
    expect(
      screen.getByText('Data Profiling & Exploratory Analysis')
    ).toBeInTheDocument();

    // Wait for profile to load
    await waitFor(() => {
      expect(screen.getByText('96%')).toBeInTheDocument(); // Health score
    });

    // Check overview cards
    expect(screen.getByText('99.33%')).toBeInTheDocument(); // Completeness
    expect(screen.getByText('41.1 KB')).toBeInTheDocument(); // Memory
    expect(screen.getByText('High Quality')).toBeInTheDocument();

    // Check columns rendered
    expect(screen.getByText('order_id')).toBeInTheDocument();
    expect(screen.getByText('amount')).toBeInTheDocument();
    expect(screen.getByText('status')).toBeInTheDocument();

    // Check semantic badges
    expect(screen.getByText('key / id')).toBeInTheDocument();
    expect(screen.getByText('numeric')).toBeInTheDocument();
    expect(screen.getByText('categorical')).toBeInTheDocument();
  });

  it('filters columns when search input is typed', async () => {
    vi.mocked(api.getDatasetProfile).mockResolvedValue(mockProfile);

    renderWithContext();

    await waitFor(() => {
      expect(screen.getByText('order_id')).toBeInTheDocument();
    });

    const searchInput = screen.getByPlaceholderText(/filter columns by name/i);
    fireEvent.change(searchInput, { target: { value: 'amount' } });

    // amount should remain visible, order_id and status filtered out
    expect(screen.getByText('amount')).toBeInTheDocument();
    expect(screen.queryByText('order_id')).not.toBeInTheDocument();
    expect(screen.queryByText('status')).not.toBeInTheDocument();
  });

  it('expands column row to reveal detailed distribution and stats', async () => {
    vi.mocked(api.getDatasetProfile).mockResolvedValue(mockProfile);

    renderWithContext();

    await waitFor(() => {
      expect(screen.getByText('amount')).toBeInTheDocument();
    });

    // Click on row for 'amount'
    const amountRow = screen.getByText('amount').closest('tr');
    expect(amountRow).not.toBeNull();
    fireEvent.click(amountRow!);

    // Should reveal IQR, Skewness, Mean, and distribution histogram
    await waitFor(() => {
      expect(screen.getByText('Descriptive Statistics & Five-Number Summary')).toBeInTheDocument();
      expect(screen.getByText(/distribution histogram/i)).toBeInTheDocument();
      expect(screen.getByText('IQR (Q3 - Q1)')).toBeInTheDocument();
    });
  });

  it('handles and displays error state on profiling failure', async () => {
    vi.mocked(api.getDatasetProfile).mockRejectedValue(new Error('Backend timeout querying Parquet store'));

    renderWithContext();

    await waitFor(() => {
      expect(screen.getByText('Backend timeout querying Parquet store')).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /try again/i })).toBeInTheDocument();
    });
  });
});
