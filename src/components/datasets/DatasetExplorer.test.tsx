import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { DatasetExplorer } from './DatasetExplorer';
import { DatasetProvider } from '../../context/DatasetContext';
import type { DatasetMeta } from '../../types/api';

const mockDataset: DatasetMeta = {
  id: 'test-dataset-uuid-1234',
  session_id: 'session-test',
  name: 'Test Sales Dataset',
  original_filename: 'sales_q1.csv',
  file_type: 'csv',
  size_bytes: 20480,
  created_at: '2026-01-01T12:00:00Z',
  active_sheet: null,
  sheets: [],
  row_count: 1250,
  column_count: 4,
  columns: [
    { name: 'id', inferred_type: 'integer', null_count: 0, sample_values: [1, 2] },
    { name: 'product', inferred_type: 'string', null_count: 0, sample_values: ['Widget'] },
    { name: 'price', inferred_type: 'float', null_count: 2, sample_values: [19.99] },
    { name: 'active', inferred_type: 'boolean', null_count: 0, sample_values: [true] },
  ],
};

describe('DatasetExplorer Component', () => {
  it('renders dataset metadata, name, and KPI summary values', () => {
    const handleUpdate = vi.fn();
    const handleDelete = vi.fn();

    render(
      <MemoryRouter>
        <DatasetProvider>
          <DatasetExplorer
            dataset={mockDataset}
            onDatasetUpdated={handleUpdate}
            onDatasetDeleted={handleDelete}
          />
        </DatasetProvider>
      </MemoryRouter>
    );

    expect(screen.getByText('Test Sales Dataset')).toBeInTheDocument();
    expect(screen.getByText('sales_q1.csv')).toBeInTheDocument();
    expect(screen.getAllByText('1,250').length).toBeGreaterThan(0);
    expect(screen.getByText('4')).toBeInTheDocument(); // Column count
    expect(screen.getAllByText(/csv/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/Raw Data/i)).toBeInTheDocument();
  });

  it('opens delete confirmation modal when delete button is clicked', () => {
    const handleUpdate = vi.fn();
    const handleDelete = vi.fn();

    render(
      <MemoryRouter>
        <DatasetProvider>
          <DatasetExplorer
            dataset={mockDataset}
            onDatasetUpdated={handleUpdate}
            onDatasetDeleted={handleDelete}
          />
        </DatasetProvider>
      </MemoryRouter>
    );

    const deleteButton = screen.getByRole('button', { name: /delete/i });
    fireEvent.click(deleteButton);

    expect(screen.getByText(/permanently remove this dataset/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /confirm deletion/i })).toBeInTheDocument();
  });

  it('switches between Tabular Preview and Data Quality & Safe Cleaning tabs', async () => {
    const handleUpdate = vi.fn();
    const handleDelete = vi.fn();

    render(
      <MemoryRouter>
        <DatasetProvider>
          <DatasetExplorer
            dataset={mockDataset}
            onDatasetUpdated={handleUpdate}
            onDatasetDeleted={handleDelete}
          />
        </DatasetProvider>
      </MemoryRouter>
    );

    // Initial tab is Tabular Preview
    expect(screen.getByText('Tabular Preview')).toBeInTheDocument();
    expect(screen.getByText('Data Quality & Safe Cleaning')).toBeInTheDocument();

    // Click Data Quality tab
    const qualityTabButton = screen.getByRole('button', { name: /data quality & safe cleaning/i });
    fireEvent.click(qualityTabButton);

    // Verifies data quality review component loads
    await waitFor(() => {
      expect(
        screen.getByText(/evaluating dataset quality|data quality score/i)
      ).toBeInTheDocument();
    });
  });
});
