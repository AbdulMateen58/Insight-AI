import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';
import { DatasetContext } from '../context/DatasetContextDefinition';
import type { DatasetContextType } from '../context/DatasetContextDefinition';
import { NLQueryPage } from './NLQueryPage';
import { api, parseApiError } from '../services/api';
import type { DatasetMeta, NLQueryResponse, QuerySuggestionsResponse, AIStatusResponse } from '../types/api';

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
    getAIStatus: vi.fn(),
    getQuerySuggestions: vi.fn(),
    sendNLQuery: vi.fn(),
  },
  parseApiError: vi.fn((err) => ({
    code: 'QUERY_ERROR',
    message: err instanceof Error ? err.message : 'Calculation failed',
  })),
}));

// Mock ResizeObserver & scrollIntoView for jsdom
window.ResizeObserver = class ResizeObserver {
  observe() {}
  unobserve() {}
  disconnect() {}
};
window.HTMLElement.prototype.scrollIntoView = vi.fn();

const mockDataset: DatasetMeta = {
  id: 'dataset-nlq-101',
  session_id: 'session-xyz',
  name: 'Retail Transactions',
  original_filename: 'retail.csv',
  file_type: 'csv',
  size_bytes: 42000,
  created_at: '2026-01-01T00:00:00Z',
  active_sheet: null,
  sheets: [],
  row_count: 500,
  column_count: 4,
  columns: [
    { name: 'order_date', inferred_type: 'datetime', null_count: 0, sample_values: ['2023-01-01'] },
    { name: 'region', inferred_type: 'string', null_count: 0, sample_values: ['North'] },
    { name: 'sales', inferred_type: 'float', null_count: 0, sample_values: [150.0] },
    { name: 'category', inferred_type: 'string', null_count: 0, sample_values: ['Electronics'] },
  ],
};

const mockSuggestions: QuerySuggestionsResponse = {
  dataset_id: 'dataset-nlq-101',
  suggestions: [
    'Which category has the highest total sales?',
    'Show monthly sales over time.',
    'Create a chart comparing sales by region.',
  ],
};

const mockAiStatus: AIStatusResponse = {
  provider: 'mock',
  is_external: false,
  model_name: 'deterministic-rules',
  is_active: true,
};

const mockSuccessResponse: NLQueryResponse = {
  query_id: 'query-test-01',
  question: 'Which category has the highest total sales?',
  intent: 'aggregation_by_category',
  status: 'success',
  answer: "The category with the highest total sales is 'Electronics' with a total of $2,800.00 across 4 records.",
  sql_query: 'SELECT category, sum(sales) AS metric_val FROM read_parquet(...) GROUP BY category ORDER BY metric_val DESC',
  columns_used: ['category', 'sales'],
  aggregation_used: 'sum',
  table_data: {
    columns: ['category', 'SUM of sales'],
    column_types: ['string', 'float'],
    rows: [
      ['Electronics', 2800.0],
      ['Furniture', 470.0],
    ],
    total_rows: 2,
  },
  chart: {
    dataset_id: 'dataset-nlq-101',
    chart_type: 'bar',
    title: 'Sum of sales by category',
    x_label: 'category',
    y_label: 'Sum of sales',
    series: [
      {
        type: 'bar',
        name: 'sales',
        x: ['Electronics', 'Furniture'],
        y: [2800.0, 470.0],
      },
    ],
    metadata: { points_returned: 2, aggregation: 'sum' },
  },
  assumptions: ["Grouped by categorical column 'category' and summed 'sales'."],
  limitations: ['Excluded null records from calculation.'],
  follow_up_suggestions: ['Show monthly sales over time.'],
};

const mockAmbiguousResponse: NLQueryResponse = {
  query_id: 'query-test-02',
  question: 'Tell me about it',
  intent: 'ambiguous',
  status: 'ambiguous',
  answer: "Could you please clarify your question? I couldn't identify specific columns to analyze from your question.",
  sql_query: null,
  columns_used: [],
  aggregation_used: null,
  table_data: null,
  chart: null,
  assumptions: [],
  limitations: ['Question was ambiguous or missing required column references.'],
  follow_up_suggestions: ['Which category has the highest total sales?'],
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
        <NLQueryPage />
      </BrowserRouter>
    </DatasetContext.Provider>
  );
}

describe('NLQueryPage Component', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(parseApiError).mockImplementation((err: unknown) => ({
      code: 'QUERY_ERROR',
      message: err instanceof Error ? err.message : 'Calculation failed',
    }));
    vi.mocked(api.getAIStatus).mockResolvedValue(mockAiStatus);
    vi.mocked(api.getQuerySuggestions).mockResolvedValue(mockSuggestions);
  });

  it('renders empty state when no datasets are uploaded', () => {
    renderWithContext({
      activeDataset: null,
      datasets: [],
    });

    expect(
      screen.getByText(/no datasets available for analysis/i)
    ).toBeInTheDocument();
    expect(
      screen.getByRole('button', { name: /go to dataset management/i })
    ).toBeInTheDocument();
  });

  it('loads and displays dynamic suggestions and AI status badge', async () => {
    renderWithContext();

    expect(screen.getByText('Natural-Language Data Analyst')).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText(/deterministic engine/i)).toBeInTheDocument();
      expect(screen.getByText('Which category has the highest total sales?')).toBeInTheDocument();
      expect(screen.getByText('Show monthly sales over time.')).toBeInTheDocument();
    });
  });

  it('submits a question and displays verified analyst findings and table data', async () => {
    vi.mocked(api.sendNLQuery).mockResolvedValue(mockSuccessResponse);

    renderWithContext();

    const input = screen.getByPlaceholderText(/ask a question about retail transactions/i);
    fireEvent.change(input, { target: { value: 'Which category has the highest total sales?' } });

    const submitBtn = screen.getByRole('button', { name: /ask/i });
    fireEvent.click(submitBtn);

    await waitFor(() => {
      // User message rendered (also present in suggestion bar)
      expect(screen.getAllByText('Which category has the highest total sales?').length).toBeGreaterThanOrEqual(1);
      // Analyst answer rendered
      expect(screen.getByText(/the category with the highest total sales is 'electronics'/i)).toBeInTheDocument();
      // Status badge
      expect(screen.getByText('Computation Verified')).toBeInTheDocument();
      // Tabular data rendered
      expect(screen.getByText('Electronics')).toBeInTheDocument();
      expect(screen.getByText('2,800')).toBeInTheDocument();
    });

    // View SQL Query toggle
    const sqlToggle = screen.getByText(/view verified sql query/i);
    fireEvent.click(sqlToggle);
    expect(screen.getByText(/read_parquet/i)).toBeInTheDocument();
  });

  it('handles ambiguous questions with clarification guidance', async () => {
    vi.mocked(api.sendNLQuery).mockResolvedValue(mockAmbiguousResponse);

    renderWithContext();

    const input = screen.getByPlaceholderText(/ask a question about retail transactions/i);
    fireEvent.change(input, { target: { value: 'Tell me about it' } });

    const submitBtn = screen.getByRole('button', { name: /ask/i });
    fireEvent.click(submitBtn);

    await waitFor(() => {
      expect(screen.getByText('Clarification Needed')).toBeInTheDocument();
      expect(screen.getByText(/could you please clarify your question/i)).toBeInTheDocument();
    });
  });

  it('resets conversation history when Reset Conversation is clicked', async () => {
    vi.mocked(api.sendNLQuery).mockResolvedValue(mockSuccessResponse);

    renderWithContext();

    const input = screen.getByPlaceholderText(/ask a question about retail transactions/i);
    fireEvent.change(input, { target: { value: 'Which category has the highest total sales?' } });
    fireEvent.click(screen.getByRole('button', { name: /ask/i }));

    await waitFor(() => {
      expect(screen.getByText('Computation Verified')).toBeInTheDocument();
    });

    const resetBtn = screen.getByRole('button', { name: /reset conversation/i });
    fireEvent.click(resetBtn);

    expect(screen.queryByText('Computation Verified')).not.toBeInTheDocument();
  });

  it('handles query API failure and displays error state', async () => {
    vi.mocked(api.sendNLQuery).mockRejectedValue(new Error('Network timeout talking to analytical database'));

    renderWithContext();

    const input = screen.getByPlaceholderText(/ask a question about retail transactions/i);
    fireEvent.change(input, { target: { value: 'Show monthly revenue' } });
    fireEvent.click(screen.getByRole('button', { name: /ask/i }));

    await waitFor(() => {
      expect(screen.getByText(/calculation error/i)).toBeInTheDocument();
      expect(screen.getAllByText(/network timeout/i).length).toBeGreaterThanOrEqual(1);
    });
  });

  it('triggers query execution when clicking a suggestion chip', async () => {
    vi.mocked(api.sendNLQuery).mockResolvedValue(mockSuccessResponse);

    renderWithContext();

    await waitFor(() => {
      expect(screen.getByText('Which category has the highest total sales?')).toBeInTheDocument();
    });

    // Click the suggestion chip button
    const suggestionBtn = screen.getByRole('button', { name: 'Which category has the highest total sales?' });
    fireEvent.click(suggestionBtn);

    await waitFor(() => {
      expect(api.sendNLQuery).toHaveBeenCalledWith(
        'dataset-nlq-101',
        { question: 'Which category has the highest total sales?' }
      );
      expect(screen.getByText('Computation Verified')).toBeInTheDocument();
    });
  });
});

