import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';
import { DatasetContext } from '../context/DatasetContextDefinition';
import type { DatasetContextType } from '../context/DatasetContextDefinition';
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
  },
  parseApiError: vi.fn((err) => ({
    code: 'EXPORT_ERROR',
    message: err instanceof Error ? err.message : 'Export failed to process',
  })),
  triggerBrowserDownload: vi.fn(),
}));

const mockDataset: DatasetMeta = {
  id: 'dataset-report-100',
  session_id: 'session-abc',
  name: 'Financial Audit 2026',
  original_filename: 'financials.csv',
  file_type: 'csv',
  size_bytes: 5242880,
  created_at: '2026-01-01T00:00:00Z',
  active_sheet: null,
  sheets: [],
  row_count: 12500,
  column_count: 4,
  columns: [
    { name: 'transaction_id', inferred_type: 'integer', null_count: 0, sample_values: [1001, 1002] },
    { name: 'category', inferred_type: 'string', null_count: 12, sample_values: ['Revenue', 'Operations'] },
    { name: 'amount', inferred_type: 'float', null_count: 0, sample_values: [4500.5, 120.0] },
    { name: 'date', inferred_type: 'datetime', null_count: 5, sample_values: ['2026-01-15'] },
  ],
};

const mockMetadata: ReportMetadataResponse = {
  dataset_id: 'dataset-report-100',
  dataset_name: 'Financial Audit 2026',
  row_count: 12500,
  column_count: 4,
  health_score: 94.5,
  completeness_percentage: 98.8,
  duplicate_rows_count: 0,
  duplicate_rows_percentage: 0.0,
  file_size_bytes: 5242880,
  generated_at: '2026-10-27T12:00:00Z',
};

function renderWithContext(contextOverrides: Partial<DatasetContextType> = {}) {
  const defaultContext: DatasetContextType = {
    sessionId: 'session-abc',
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
    ...contextOverrides,
  };

  return render(
    <DatasetContext.Provider value={defaultContext}>
      <BrowserRouter>
        <ReportsPage />
      </BrowserRouter>
    </DatasetContext.Provider>
  );
}

describe('ReportsPage (Phase 7)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(api.getReportMetadata).mockResolvedValue(mockMetadata);
  });

  it('renders empty state when no datasets are present', () => {
    renderWithContext({
      activeDataset: null,
      datasets: [],
    });

    expect(screen.getByText('No Datasets Available for Export')).toBeInTheDocument();
    expect(
      screen.getByText(/Upload or select a dataset first to generate executive PDF reports/i)
    ).toBeInTheDocument();
  });

  it('renders report configuration options and KPI banner when dataset is present', async () => {
    renderWithContext();

    expect(screen.getByRole('heading', { level: 1, name: 'Reports & Exports' })).toBeInTheDocument();
    expect(screen.getByText('Financial Audit 2026 (12,500 rows)')).toBeInTheDocument();
    expect(screen.getByText('Executive PDF Analysis Report')).toBeInTheDocument();
    expect(screen.getByText('Tabular Dataset Export')).toBeInTheDocument();
    expect(screen.getByText('Column Schema & Quality Audit Table')).toBeInTheDocument();

    await waitFor(() => {
      expect(api.getReportMetadata).toHaveBeenCalledWith('dataset-report-100');
    });

    expect(screen.getByText('95/100')).toBeInTheDocument();
    expect(screen.getByText(/98.8% complete/i)).toBeInTheDocument();
  });

  it('generates and downloads executive PDF report', async () => {
    const dummyBlob = new Blob(['%PDF-1.4 dummy content'], { type: 'application/pdf' });
    vi.mocked(api.exportDatasetPdf).mockResolvedValue({
      blob: dummyBlob,
      filename: 'financials_report.pdf',
    });

    renderWithContext();

    const generatePdfButton = screen.getByRole('button', {
      name: /Download Executive PDF Report/i,
    });
    fireEvent.click(generatePdfButton);

    await waitFor(() => {
      expect(api.exportDatasetPdf).toHaveBeenCalledWith('dataset-report-100', {
        title: 'Executive Data Analysis & Quality Audit',
        include_summary: true,
        include_profiling: true,
        include_correlations: true,
        include_quality_warnings: true,
        selected_columns: undefined,
      });
      expect(triggerBrowserDownload).toHaveBeenCalledWith(dummyBlob, 'financials_report.pdf');
    });

    expect(
      await screen.findByText(/PDF report generated successfully: financials_report.pdf/i)
    ).toBeInTheDocument();
  });

  it('exports dataset as clean CSV stream', async () => {
    const dummyBlob = new Blob(['col1,col2\n1,2'], { type: 'text/csv' });
    vi.mocked(api.exportDatasetCsv).mockResolvedValue({
      blob: dummyBlob,
      filename: 'financials.csv',
    });

    renderWithContext();

    const exportCsvButton = screen.getByRole('button', {
      name: /Export Dataset as CSV/i,
    });
    fireEvent.click(exportCsvButton);

    await waitFor(() => {
      expect(api.exportDatasetCsv).toHaveBeenCalledWith('dataset-report-100', undefined, undefined);
      expect(triggerBrowserDownload).toHaveBeenCalledWith(dummyBlob, 'financials.csv');
    });

    expect(
      await screen.findByText(/CSV dataset exported successfully: financials.csv/i)
    ).toBeInTheDocument();
  });

  it('exports dataset as styled Excel workbook when XLSX is selected', async () => {
    const dummyBlob = new Blob(['PK dummy xlsx bytes'], {
      type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    });
    vi.mocked(api.exportDatasetExcel).mockResolvedValue({
      blob: dummyBlob,
      filename: 'financials.xlsx',
    });

    renderWithContext();

    // Select Excel format
    const excelFormatButton = screen.getByText('Excel (.xlsx)');
    fireEvent.click(excelFormatButton);

    const exportExcelButton = screen.getByRole('button', {
      name: /Export Dataset as XLSX/i,
    });
    fireEvent.click(exportExcelButton);

    await waitFor(() => {
      expect(api.exportDatasetExcel).toHaveBeenCalledWith('dataset-report-100', undefined, undefined, true);
      expect(triggerBrowserDownload).toHaveBeenCalledWith(dummyBlob, 'financials.xlsx');
    });

    expect(
      await screen.findByText(/Excel workbook exported successfully: financials.xlsx/i)
    ).toBeInTheDocument();
  });

  it('allows deselecting and selecting individual columns for tabular export', async () => {
    const dummyBlob = new Blob(['transaction_id\n1001'], { type: 'text/csv' });
    vi.mocked(api.exportDatasetCsv).mockResolvedValue({
      blob: dummyBlob,
      filename: 'filtered.csv',
    });

    renderWithContext();

    // Toggle Deselect All
    const selectAllButton = screen.getByText('Deselect All');
    fireEvent.click(selectAllButton);

    expect(screen.getByText('Select Columns (0/4)')).toBeInTheDocument();

    // Select only 'transaction_id'
    const transactionCheckbox = screen.getByLabelText(/transaction_id/i);
    fireEvent.click(transactionCheckbox);

    expect(screen.getByText('Select Columns (1/4)')).toBeInTheDocument();

    const exportCsvButton = screen.getByRole('button', {
      name: /Export Dataset as CSV/i,
    });
    fireEvent.click(exportCsvButton);

    await waitFor(() => {
      expect(api.exportDatasetCsv).toHaveBeenCalledWith(
        'dataset-report-100',
        ['transaction_id'],
        undefined
      );
    });
  });

  it('exports custom schema table as CSV and Excel', async () => {
    const dummyBlob = new Blob(['schema csv content'], { type: 'text/csv' });
    vi.mocked(api.exportCustomTable).mockResolvedValue({
      blob: dummyBlob,
      filename: 'schema.csv',
    });

    renderWithContext();

    const exportSchemaButton = screen.getByRole('button', {
      name: /Export Schema CSV/i,
    });
    fireEvent.click(exportSchemaButton);

    await waitFor(() => {
      expect(api.exportCustomTable).toHaveBeenCalledWith(
        expect.objectContaining({
          format: 'csv',
          title: 'Financial Audit 2026 - Column Schema Audit',
        })
      );
      expect(triggerBrowserDownload).toHaveBeenCalledWith(dummyBlob, 'schema.csv');
    });

    expect(
      await screen.findByText(/Schema table exported successfully as schema.csv/i)
    ).toBeInTheDocument();
  });

  it('displays error feedback banner when PDF export fails', async () => {
    vi.mocked(api.exportDatasetPdf).mockRejectedValue(new Error('PDF compilation failed'));

    renderWithContext();

    const generatePdfButton = screen.getByRole('button', {
      name: /Download Executive PDF Report/i,
    });
    fireEvent.click(generatePdfButton);

    expect(await screen.findByText('PDF compilation failed')).toBeInTheDocument();
    expect(screen.getByText('Code: EXPORT_ERROR')).toBeInTheDocument();
  });
});
