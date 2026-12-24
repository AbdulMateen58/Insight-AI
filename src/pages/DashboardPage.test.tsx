import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';
import { DatasetContext } from '../context/DatasetContextDefinition';
import { DashboardPage } from './DashboardPage';
import type { DatasetMeta, DashboardConfig, DashboardFilterOptionsResponse } from '../types/api';
import * as apiModule from '../services/api';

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

// Mock ResizeObserver for jsdom
window.ResizeObserver = class ResizeObserver {
  observe() {}
  unobserve() {}
  disconnect() {}
};

const mockDataset: DatasetMeta = {
  id: 'dataset-sales-123',
  session_id: 'session-test-01',
  name: 'Global Sales Data',
  original_filename: 'sales.csv',
  file_type: 'csv',
  size_bytes: 40960,
  created_at: '2026-01-01T10:00:00Z',
  active_sheet: null,
  sheets: [],
  row_count: 500,
  column_count: 5,
  columns: [
    { name: 'date', inferred_type: 'datetime', null_count: 0, sample_values: ['2026-01-01'] },
    { name: 'region', inferred_type: 'string', null_count: 0, sample_values: ['North', 'South'] },
    { name: 'sales', inferred_type: 'float', null_count: 0, sample_values: [1000] },
    { name: 'profit', inferred_type: 'float', null_count: 0, sample_values: [200] },
    { name: 'units', inferred_type: 'integer', null_count: 0, sample_values: [10] },
  ],
};

const mockDashboard: DashboardConfig = {
  id: 'dash_test_123',
  session_id: 'session-test-01',
  dataset_id: 'dataset-sales-123',
  title: 'Executive Sales Performance',
  description: 'Auto-generated executive dashboard',
  use_cleaned_data: true,
  active_version: 'cleaned',
  created_at: '2026-01-01T12:00:00Z',
  updated_at: '2026-01-01T12:00:00Z',
  kpis: [
    {
      id: 'kpi_1',
      label: 'Total Revenue',
      metric_column: 'sales',
      aggregation: 'sum',
      format: 'currency',
      prefix: '$',
      precision: 0,
      value: 1420000.0,
      formatted_value: '$1.42M',
      comparison: {
        current_value: 1420000.0,
        previous_value: 1280000.0,
        percentage_change: 10.9,
        is_positive: true,
      },
    },
  ],
  charts: [
    {
      id: 'chart_trend',
      title: 'Revenue Over Time',
      chart_type: 'line',
      x_column: 'date',
      y_column: 'sales',
      grid_position: { x: 0, y: 0, w: 8, h: 5 },
      chart_data: {
        dataset_id: 'dataset-sales-123',
        chart_type: 'line',
        title: 'Revenue Over Time',
        series: [
          {
            type: 'scatter',
            name: 'sales',
            x: ['2026-01', '2026-02'],
            y: [1000, 2000],
          },
        ],
        metadata: { total_points: 2 },
      },
    },
    {
      id: 'chart_3d',
      title: '3D Spatial Correlation',
      chart_type: 'scatter3d',
      x_column: 'sales',
      y_column: 'profit',
      z_column: 'units',
      grid_position: { x: 8, y: 0, w: 4, h: 5 },
      chart_data: {
        dataset_id: 'dataset-sales-123',
        chart_type: 'scatter3d',
        title: '3D Spatial Correlation',
        series: [
          {
            type: 'scatter3d',
            name: 'sales vs profit vs units',
            x: [1000, 2000],
            y: [200, 400],
            z: [10, 20],
          },
        ],
        metadata: { total_points: 2 },
      },
    },
  ],
  global_filters: [],
  layout_version: 1,
};

const mockFilterOptions: DashboardFilterOptionsResponse = {
  dashboard_id: 'dash_test_123',
  dataset_id: 'dataset-sales-123',
  date_filters: [{ column: 'date', min_date: '2026-01-01', max_date: '2026-12-31' }],
  category_filters: [{ column: 'region', cardinality: 2, sample_values: ['North', 'South'] }],
  numeric_filters: [{ column: 'sales', min_value: 0, max_value: 5000 }],
};

describe('DashboardPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders workspace title and phase modules when no active dataset', () => {
    render(
      <DatasetContext.Provider
        value={{
          sessionId: 'session-test',
          activeDataset: null,
          setActiveDataset: vi.fn(),
          datasets: [],
          setDatasets: vi.fn(),
          isLoadingDatasets: false,
          fetchDatasets: vi.fn(),
          backendHealth: {
            status: 'healthy',
            app_name: 'InsightAI',
            version: '1.2.0',
            timestamp: '2026-10-28T12:00:00Z',
            python_version: '3.13.7',
            environment: 'development',
            debug_mode: true,
          },
          isBackendOnline: true,
          isCheckingHealth: false,
          checkHealth: vi.fn(),
        }}
      >
        <BrowserRouter>
          <DashboardPage />
        </BrowserRouter>
      </DatasetContext.Provider>
    );

    expect(screen.getByText('Analytics Workspace')).toBeInTheDocument();
    expect(screen.getByText('Dataset Ingestion & Storage')).toBeInTheDocument();
    expect(screen.getByText('No Active Dataset')).toBeInTheDocument();
  });

  it('renders one-click generate callout banner when active dataset has no dashboard yet', async () => {
    vi.spyOn(apiModule.api, 'listDashboards').mockResolvedValue({ dashboards: [], total: 0 });

    render(
      <DatasetContext.Provider
        value={{
          sessionId: 'session-test',
          activeDataset: mockDataset,
          setActiveDataset: vi.fn(),
          datasets: [mockDataset],
          setDatasets: vi.fn(),
          isLoadingDatasets: false,
          fetchDatasets: vi.fn(),
          backendHealth: null,
          isBackendOnline: true,
          isCheckingHealth: false,
          checkHealth: vi.fn(),
          activeDataVersion: 'raw',
        }}
      >
        <BrowserRouter>
          <DashboardPage />
        </BrowserRouter>
      </DatasetContext.Provider>
    );

    await waitFor(() => {
      expect(screen.getByText(/Generate Executive Dashboard in One Click/i)).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /Generate Dashboard Now/i })).toBeInTheDocument();
    });
  });

  it('renders auto-generated dashboard with KPIs, filter bar, and 3D scatter card', async () => {
    vi.spyOn(apiModule.api, 'listDashboards').mockResolvedValue({
      dashboards: [mockDashboard],
      total: 1,
    });
    vi.spyOn(apiModule.api, 'getDashboard').mockResolvedValue(mockDashboard);
    vi.spyOn(apiModule.api, 'getDashboardFilterOptions').mockResolvedValue(mockFilterOptions);

    render(
      <DatasetContext.Provider
        value={{
          sessionId: 'session-test',
          activeDataset: mockDataset,
          setActiveDataset: vi.fn(),
          datasets: [mockDataset],
          setDatasets: vi.fn(),
          isLoadingDatasets: false,
          fetchDatasets: vi.fn(),
          backendHealth: null,
          isBackendOnline: true,
          isCheckingHealth: false,
          checkHealth: vi.fn(),
          activeDataVersion: 'cleaned',
          datasetQualityScore: 98,
        }}
      >
        <BrowserRouter>
          <DashboardPage />
        </BrowserRouter>
      </DatasetContext.Provider>
    );

    await waitFor(() => {
      expect(screen.getByText('Executive Sales Performance')).toBeInTheDocument();
      expect(screen.getByText('Total Revenue')).toBeInTheDocument();
      expect(screen.getByText('$1.42M')).toBeInTheDocument();
      expect(screen.getByText('Revenue Over Time')).toBeInTheDocument();
      expect(screen.getByText('3D Spatial Correlation')).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /Chartboard Editor/i })).toBeInTheDocument();
      expect(screen.getByText(/Cross-Filters/i)).toBeInTheDocument();
      expect(screen.getByText(/Accessible 2D/i)).toBeInTheDocument();
    });
  });

  it('opens Chartboard Editor drawer when button is clicked', async () => {
    vi.spyOn(apiModule.api, 'listDashboards').mockResolvedValue({
      dashboards: [mockDashboard],
      total: 1,
    });
    vi.spyOn(apiModule.api, 'getDashboard').mockResolvedValue(mockDashboard);
    vi.spyOn(apiModule.api, 'getDashboardFilterOptions').mockResolvedValue(mockFilterOptions);

    render(
      <DatasetContext.Provider
        value={{
          sessionId: 'session-test',
          activeDataset: mockDataset,
          setActiveDataset: vi.fn(),
          datasets: [mockDataset],
          setDatasets: vi.fn(),
          isLoadingDatasets: false,
          fetchDatasets: vi.fn(),
          backendHealth: null,
          isBackendOnline: true,
          isCheckingHealth: false,
          checkHealth: vi.fn(),
          activeDataVersion: 'cleaned',
          datasetQualityScore: 98,
        }}
      >
        <BrowserRouter>
          <DashboardPage />
        </BrowserRouter>
      </DatasetContext.Provider>
    );

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Chartboard Editor/i })).toBeInTheDocument();
    });

    const editBtn = screen.getByRole('button', { name: /Chartboard Editor/i });
    fireEvent.click(editBtn);

    // Verify drawer appears
    await waitFor(() => {
      expect(screen.getByText('Natural Language')).toBeInTheDocument();
      expect(screen.getByText('Direct Settings')).toBeInTheDocument();
      expect(screen.getByPlaceholderText(/Change this bar chart to a line chart/i)).toBeInTheDocument();
    });
  });

  it('opens Share modal and displays public presentation link', async () => {
    vi.spyOn(apiModule.api, 'listDashboards').mockResolvedValue({
      dashboards: [mockDashboard],
      total: 1,
    });
    vi.spyOn(apiModule.api, 'getDashboard').mockResolvedValue(mockDashboard);
    vi.spyOn(apiModule.api, 'getDashboardFilterOptions').mockResolvedValue(mockFilterOptions);
    vi.spyOn(apiModule.api, 'shareDashboard').mockResolvedValue({
      share_token: 'token_abc123',
      share_url: '/d/shared/token_abc123',
      is_active: true,
      created_at: '2026-01-01T12:00:00Z',
      dashboard_id: 'dash_test_123',
      dashboard_title: 'Executive Sales Performance',
    });

    render(
      <DatasetContext.Provider
        value={{
          sessionId: 'session-test',
          activeDataset: mockDataset,
          setActiveDataset: vi.fn(),
          datasets: [mockDataset],
          setDatasets: vi.fn(),
          isLoadingDatasets: false,
          fetchDatasets: vi.fn(),
          backendHealth: null,
          isBackendOnline: true,
          isCheckingHealth: false,
          checkHealth: vi.fn(),
          activeDataVersion: 'cleaned',
        }}
      >
        <BrowserRouter>
          <DashboardPage />
        </BrowserRouter>
      </DatasetContext.Provider>
    );

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /^Share$/i })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /^Share$/i }));

    await waitFor(() => {
      expect(screen.getByText('Share Dashboard')).toBeInTheDocument();
      expect(screen.getByText(/Public Read-Only Presentation URL:/i)).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /Revoke Access/i })).toBeInTheDocument();
    });
  });
});
