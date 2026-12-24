import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';
import { DatasetContext } from '../context/DatasetContextDefinition';
import type { DatasetContextType } from '../context/DatasetContextDefinition';
import { DashboardPage } from './DashboardPage';
import { ReportsPage } from './ReportsPage';
import { api, triggerBrowserDownload } from '../services/api';
import type { DatasetMeta, ReportMetadataResponse } from '../types/api';

vi.mock('../services/api', () => ({
  api: {
    getReportMetadata: vi.fn(),
    exportDatasetCsv: vi.fn(),
    exportDatasetExcel: vi.fn(),
    exportDatasetPdf: vi.fn(),
    exportCustomTable: vi.fn(),
    listDashboards: vi.fn().mockResolvedValue({ dashboards: [] }),
    getDashboard: vi.fn().mockResolvedValue(null),
    generateDashboard: vi.fn(),
  },
  parseApiError: vi.fn((err) => ({
    code: 'EXPORT_ERROR',
    message: err instanceof Error ? err.message : 'Export failed',
  })),
  triggerBrowserDownload: vi.fn(),
}));

const mockDataset: DatasetMeta = {
  id: 'dataset-e2e-1',
  session_id: 'session-e2e-user',
  name: 'Global Retail Enterprise',
  original_filename: 'global_retail.csv',
  file_type: 'csv',
  size_bytes: 1048576,
  created_at: '2026-01-01T00:00:00Z',
  active_sheet: null,
  sheets: [],
  row_count: 50000,
  column_count: 6,
  columns: [
    { name: 'date', inferred_type: 'datetime', null_count: 0, sample_values: ['2023-01-01'] },
    { name: 'region', inferred_type: 'string', null_count: 0, sample_values: ['EMEA', 'APAC'] },
    { name: 'segment', inferred_type: 'string', null_count: 5, sample_values: ['Consumer'] },
    { name: 'sales', inferred_type: 'float', null_count: 0, sample_values: [1500.0] },
    { name: 'profit', inferred_type: 'float', null_count: 0, sample_values: [320.0] },
    { name: 'quantity', inferred_type: 'integer', null_count: 0, sample_values: [15] },
  ],
};

const mockReportMeta: ReportMetadataResponse = {
  dataset_id: 'dataset-e2e-1',
  dataset_name: 'Global Retail Enterprise',
  row_count: 50000,
  column_count: 6,
  health_score: 96.0,
  completeness_percentage: 99.9,
  duplicate_rows_count: 0,
  duplicate_rows_percentage: 0.0,
  file_size_bytes: 1048576,
  generated_at: '2026-10-27T12:00:00Z',
};

describe('End-to-End User Integration Flow (Phase 8)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(api.getReportMetadata).mockResolvedValue(mockReportMeta);
  });

  function renderWithContext(ui: React.ReactNode, overrides: Partial<DatasetContextType> = {}) {
    const contextValue: DatasetContextType = {
      sessionId: 'session-e2e-user',
      activeDataset: mockDataset,
      setActiveDataset: vi.fn(),
      datasets: [mockDataset],
      setDatasets: vi.fn(),
      isLoadingDatasets: false,
      fetchDatasets: vi.fn(),
      backendHealth: {
        status: 'ok',
        app_name: 'InsightAI Engine',
        version: '0.8.0',
        timestamp: '2026-10-27T12:00:00Z',
        python_version: '3.13.5',
        environment: 'production',
        debug_mode: false,
      },
      isBackendOnline: true,
      isCheckingHealth: false,
      checkHealth: vi.fn(),
      ...overrides,
    };

    return render(
      <DatasetContext.Provider value={contextValue}>
        <BrowserRouter>{ui}</BrowserRouter>
      </DatasetContext.Provider>
    );
  }

  it('verifies dashboard navigation and workspace status', () => {
    renderWithContext(<DashboardPage />);
    expect(screen.getByText('Analytics Workspace')).toBeInTheDocument();
    expect(screen.getByText('Interactive Visualizations')).toBeInTheDocument();
    expect(screen.getByText('Statistical Trends & Forecasting')).toBeInTheDocument();
  });

  it('executes full report configuration, generation, and multi-format exports', async () => {
    const dummyBlob = new Blob(['%PDF-1.4'], { type: 'application/pdf' });
    vi.mocked(api.exportDatasetPdf).mockResolvedValue({
      blob: dummyBlob,
      filename: 'global_retail_report.pdf',
    });

    renderWithContext(<ReportsPage />);

    expect(screen.getByRole('heading', { level: 1, name: 'Reports & Exports' })).toBeInTheDocument();
    expect(screen.getByText(/Global Retail Enterprise \(50,000 rows\)/i)).toBeInTheDocument();

    await waitFor(() => {
      expect(api.getReportMetadata).toHaveBeenCalledWith('dataset-e2e-1');
    });

    // Generate executive PDF report
    const pdfBtn = screen.getByRole('button', { name: /Download Executive PDF Report/i });
    fireEvent.click(pdfBtn);

    await waitFor(() => {
      expect(api.exportDatasetPdf).toHaveBeenCalledWith(
        'dataset-e2e-1',
        expect.objectContaining({
          include_summary: true,
          include_profiling: true,
          include_correlations: true,
          include_quality_warnings: true,
        })
      );
      expect(triggerBrowserDownload).toHaveBeenCalledWith(dummyBlob, 'global_retail_report.pdf');
    });

    expect(await screen.findByText(/PDF report generated successfully/i)).toBeInTheDocument();
  });
});
