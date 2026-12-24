import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';
import { DatasetContext } from '../context/DatasetContextDefinition';
import type { DatasetContextType } from '../context/DatasetContextDefinition';
import { VisualizationPage } from './VisualizationPage';
import { api } from '../services/api';
import type { DatasetMeta, ChartRecommendationsResponse, ChartDataResponse } from '../types/api';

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
    getChartRecommendations: vi.fn(),
    getChartData: vi.fn(),
  },
  parseApiError: vi.fn((err) => ({
    code: 'CHART_ERROR',
    message: err instanceof Error ? err.message : 'Failed to query chart data',
  })),
}));

// Mock ResizeObserver for jsdom
window.ResizeObserver = class ResizeObserver {
  observe() {}
  unobserve() {}
  disconnect() {}
};

const mockDataset: DatasetMeta = {
  id: 'dataset-viz-100',
  session_id: 'session-xyz',
  name: 'Retail Analytics',
  original_filename: 'retail.csv',
  file_type: 'csv',
  size_bytes: 35000,
  created_at: '2026-01-01T00:00:00Z',
  active_sheet: null,
  sheets: [],
  row_count: 800,
  column_count: 4,
  columns: [
    { name: 'date', inferred_type: 'datetime', null_count: 0, sample_values: ['2023-01-01'] },
    { name: 'region', inferred_type: 'string', null_count: 0, sample_values: ['North'] },
    { name: 'sales', inferred_type: 'float', null_count: 0, sample_values: [120.5] },
    { name: 'units', inferred_type: 'integer', null_count: 0, sample_values: [5] },
  ],
};

const mockRecommendations: ChartRecommendationsResponse = {
  dataset_id: 'dataset-viz-100',
  recommendations: [
    {
      id: 'rec-01',
      chart_type: 'line',
      title: 'sales Trend Over Time',
      rationale: "Visualizes chronological progression of 'sales' across 'date'.",
      x_column: 'date',
      y_column: 'sales',
      aggregation: 'avg',
      badge_label: 'Temporal Trend',
      score: 0.95,
    },
    {
      id: 'rec-02',
      chart_type: 'bar',
      title: 'Total sales by region',
      rationale: "Compares aggregated 'sales' across discrete segments in 'region'.",
      x_column: 'region',
      y_column: 'sales',
      aggregation: 'sum',
      badge_label: 'Categorical Breakdown',
      score: 0.92,
    },
  ],
};

const mockChartData: ChartDataResponse = {
  dataset_id: 'dataset-viz-100',
  chart_type: 'line',
  title: 'sales Trend Over Time',
  x_label: 'date',
  y_label: 'sales',
  series: [
    {
      type: 'scatter',
      mode: 'lines+markers',
      name: 'sales',
      x: ['2023-01-01', '2023-01-02'],
      y: [120.5, 145.0],
    },
  ],
  metadata: {
    points_returned: 2,
    aggregation: 'avg',
  },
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
        <VisualizationPage />
      </BrowserRouter>
    </DatasetContext.Provider>
  );
}

describe('VisualizationPage Component', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders empty state when no datasets are uploaded', () => {
    renderWithContext({
      activeDataset: null,
      datasets: [],
    });

    expect(
      screen.getByText(/no datasets available for visualization/i)
    ).toBeInTheDocument();
    expect(
      screen.getByRole('button', { name: /go to dataset management/i })
    ).toBeInTheDocument();
  });

  it('fetches and displays smart recommendations', async () => {
    vi.mocked(api.getChartRecommendations).mockResolvedValue(mockRecommendations);
    vi.mocked(api.getChartData).mockResolvedValue(mockChartData);

    renderWithContext();

    expect(screen.getByText('Interactive Data Visualizations')).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText('Temporal Trend')).toBeInTheDocument();
      expect(screen.getByText('Total sales by region')).toBeInTheDocument();
    });
  });

  it('applies recommendation when Apply button is clicked', async () => {
    vi.mocked(api.getChartRecommendations).mockResolvedValue(mockRecommendations);
    vi.mocked(api.getChartData).mockResolvedValue(mockChartData);

    renderWithContext();

    await waitFor(() => {
      expect(screen.getByText('Categorical Breakdown')).toBeInTheDocument();
    });

    const applyButtons = screen.getAllByRole('button', { name: /apply/i });
    expect(applyButtons.length).toBeGreaterThan(0);
    fireEvent.click(applyButtons[1]); // Apply second recommendation (Bar chart)

    await waitFor(() => {
      expect(api.getChartData).toHaveBeenCalledWith(
        'dataset-viz-100',
        expect.objectContaining({
          chart_type: 'bar',
          x_column: 'region',
          y_column: 'sales',
        })
      );
    });
  });

  it('renders error state on chart query failure', async () => {
    vi.mocked(api.getChartRecommendations).mockResolvedValue(mockRecommendations);
    vi.mocked(api.getChartData).mockRejectedValue(new Error('DuckDB query timeout on invalid axis'));

    renderWithContext();

    await waitFor(() => {
      expect(screen.getByText('DuckDB query timeout on invalid axis')).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /try again/i })).toBeInTheDocument();
    });
  });

  it('provides export PNG and export SVG action triggers', async () => {
    vi.mocked(api.getChartRecommendations).mockResolvedValue(mockRecommendations);
    vi.mocked(api.getChartData).mockResolvedValue(mockChartData);

    renderWithContext();

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /export png/i })).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /export svg/i })).toBeInTheDocument();
    });
  });
});
