import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { FileUploadZone } from './FileUploadZone';

describe('FileUploadZone Component', () => {
  it('renders upload prompt and file selection button', () => {
    const handleSuccess = vi.fn();
    render(<FileUploadZone onUploadSuccess={handleSuccess} />);

    expect(screen.getByText(/drop your data file here, or browse/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /browse files/i })).toBeInTheDocument();
  });

  it('rejects unsupported file extensions before making network calls', async () => {
    const handleSuccess = vi.fn();
    render(<FileUploadZone onUploadSuccess={handleSuccess} />);

    const fileInput = document.querySelector('input[type="file"]') as HTMLInputElement;
    const invalidFile = new File(['dummy content'], 'document.pdf', { type: 'application/pdf' });

    fireEvent.change(fileInput, { target: { files: [invalidFile] } });

    await waitFor(() => {
      expect(screen.getByText(/unsupported format/i)).toBeInTheDocument();
    });
    expect(handleSuccess).not.toHaveBeenCalled();
  });

  it('rejects oversized files exceeding 50MB before uploading', async () => {
    const handleSuccess = vi.fn();
    render(<FileUploadZone onUploadSuccess={handleSuccess} />);

    const fileInput = document.querySelector('input[type="file"]') as HTMLInputElement;
    // Create simulated file larger than 50MB
    const oversizedFile = new File([''], 'huge.csv', { type: 'text/csv' });
    Object.defineProperty(oversizedFile, 'size', { value: 55 * 1024 * 1024 });

    fireEvent.change(fileInput, { target: { files: [oversizedFile] } });

    await waitFor(() => {
      expect(screen.getByText(/exceeds the maximum limit of 50 MB/i)).toBeInTheDocument();
    });
    expect(handleSuccess).not.toHaveBeenCalled();
  });
});
