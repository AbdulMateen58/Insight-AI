import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { SharedDashboardPage } from './SharedDashboardPage';
import type { SharedDashboardView, DashboardFilterOptionsResponse } from '../types/api';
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

window.ResizeObserver = class ResizeObserver {
  observe() {}
  unobserve() {}
  disconnect() {}
};

const mockSharedDashboard: SharedDashboardView = {
  dashboard_id: 'dash_shared_123',
  title: 'Public Financial Summary',
  description: 'Shared executive report',
  created_at: '2026-01-01T12:00:00Z',
  updated_at: '2026-01-01T12:00:00Z',
  kpis: [
    {
      id: 'kpi_rev',
      label: 'Gross Revenue',
      metric_column: 'sales',
      aggregation: 'sum',
      format: 'currency',
      prefix: '$',
      precision: 0,
      value: 850000.0,
      formatted_value: '$850k',
    },
  ],
  charts: [
    {
      id: 'chart_share_line',
      title: 'Monthly Run Rate',
      chart_type: 'line',
      x_column: 'month',
      y_column: 'sales',
      grid_position: { x: 0, y: 0, w: 12, h: 5 },
      chart_data: {
        dataset_id: 'dataset-123',
        chart_type: 'line',
        title: 'Monthly Run Rate',
        series: [{ type: 'scatter', name: 'sales', x: ['Jan', 'Feb'], y: [100, 200] }],
        metadata: { total_points: 2 },
      },
    },
  ],
  is_shared: true,
  total_rows: 1500,
};

const mockSharedFilterOptions: DashboardFilterOptionsResponse = {
  dashboard_id: 'dash_shared_123',
  dataset_id: 'dataset-123',
  date_filters: [],
  category_filters: [{ column: 'region', cardinality: 2, sample_values: ['North', 'South'] }],
  numeric_filters: [],
};

describe('SharedDashboardPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders read-only shared presentation view with title, KPIs, and filter ribbon', async () => {
    vi.spyOn(apiModule.api, 'getSharedDashboard').mockResolvedValue(mockSharedDashboard);
    vi.spyOn(apiModule.api, 'getSharedDashboardFilterOptions').mockResolvedValue(mockSharedFilterOptions);

    render(
      <MemoryRouter initialEntries={['/d/shared/token_test123']}>
        <Routes>
          <Route path="/d/shared/:shareToken" element={<SharedDashboardPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Public Financial Summary')).toBeInTheDocument();
      expect(screen.getByText('Gross Revenue')).toBeInTheDocument();
      expect(screen.getByText('$850k')).toBeInTheDocument();
      expect(screen.getByText('Monthly Run Rate')).toBeInTheDocument();
      expect(screen.getByText('Read-Only')).toBeInTheDocument();
      expect(screen.getByText('Shared Presentation View')).toBeInTheDocument();
    });
  });

  it('renders error state when token is invalid or revoked', async () => {
    const error = {
      response: {
        status: 404,
        data: { error: { message: 'Shared dashboard access has been revoked.' } },
      },
    };
    vi.spyOn(apiModule.api, 'getSharedDashboard').mockRejectedValue(error);

    render(
      <MemoryRouter initialEntries={['/d/shared/revoked_token']}>
        <Routes>
          <Route path="/d/shared/:shareToken" element={<SharedDashboardPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Dashboard Unavailable')).toBeInTheDocument();
      expect(screen.getByText('Shared dashboard access has been revoked.')).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /Explore InsightAI/i })).toBeInTheDocument();
    });
  });
});

