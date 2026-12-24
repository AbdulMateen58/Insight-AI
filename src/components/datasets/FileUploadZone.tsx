import React, { useState, useRef } from 'react';
import { UploadCloud, FileSpreadsheet, AlertCircle, CheckCircle2 } from 'lucide-react';
import { Button } from '../common/Button';
import { api, parseApiError } from '../../services/api';
import type { DatasetMeta } from '../../types/api';

const MAX_FILE_SIZE_MB = 50;
const MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024;
const ALLOWED_EXTENSIONS = ['.csv', '.tsv', '.xlsx', '.xls'];

interface FileUploadZoneProps {
  onUploadSuccess: (dataset: DatasetMeta) => void;
  className?: string;
}

export const FileUploadZone: React.FC<FileUploadZoneProps> = ({
  onUploadSuccess,
  className = '',
}) => {
  const [isDragging, setIsDragging] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [successFilename, setSuccessFilename] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const validateFile = (file: File): string | null => {
    const ext = '.' + file.name.split('.').pop()?.toLowerCase();
    if (!ALLOWED_EXTENSIONS.includes(ext)) {
      return `Unsupported format '${ext}'. Please upload a CSV, TSV, or Excel file (.xlsx, .xls).`;
    }
    if (file.size > MAX_FILE_SIZE_BYTES) {
      return `File size (${(file.size / (1024 * 1024)).toFixed(1)} MB) exceeds the maximum limit of ${MAX_FILE_SIZE_MB} MB.`;
    }
    if (file.size === 0) {
      return 'The selected file is empty (0 bytes).';
    }
    return null;
  };

  const handleFileUpload = async (file: File) => {
    setUploadError(null);
    setSuccessFilename(null);

    const error = validateFile(file);
    if (error) {
      setUploadError(error);
      return;
    }

    setIsUploading(true);
    setUploadProgress(0);

    try {
      const dataset = await api.uploadDataset(file, (progress) => {
        setUploadProgress(progress);
      });
      setSuccessFilename(file.name);
      onUploadSuccess(dataset);
    } catch (err) {
      const formatted = parseApiError(err);
      setUploadError(formatted.message);
    } finally {
      setIsUploading(false);
      setUploadProgress(0);
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
    }
  };

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(true);
  };

  const handleDragLeave = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);

    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      handleFileUpload(e.dataTransfer.files[0]);
    }
  };

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files.length > 0) {
      handleFileUpload(e.target.files[0]);
    }
  };

  return (
    <div className={`space-y-3 ${className}`}>
      {/* Drop Target Box */}
      <div
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        onClick={() => !isUploading && fileInputRef.current?.click()}
        className={`relative flex flex-col items-center justify-center p-8 rounded-xl border-2 border-dashed transition-all cursor-pointer select-none text-center ${
          isDragging
            ? 'border-indigo-500 bg-indigo-50/60 ring-4 ring-indigo-100'
            : isUploading
            ? 'border-slate-300 bg-slate-50 cursor-wait'
            : 'border-slate-300 hover:border-indigo-400 bg-white hover:bg-slate-50/70 shadow-xs'
        }`}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept=".csv,.tsv,.xlsx,.xls"
          onChange={handleInputChange}
          className="hidden"
          disabled={isUploading}
        />

        <div
          className={`w-12 h-12 rounded-full flex items-center justify-center mb-3 transition-colors ${
            isDragging
              ? 'bg-indigo-600 text-white'
              : 'bg-indigo-50 text-indigo-600 ring-8 ring-indigo-50/50'
          }`}
        >
          {isUploading ? (
            <FileSpreadsheet className="w-6 h-6 animate-pulse" />
          ) : (
            <UploadCloud className="w-6 h-6" />
          )}
        </div>

        <h3 className="text-sm font-semibold text-slate-800">
          {isUploading ? 'Ingesting and parsing dataset...' : 'Drop your data file here, or browse'}
        </h3>

        <p className="text-xs text-slate-500 max-w-sm mt-1">
          Supports CSV, TSV, and Excel (.xlsx, .xls) files up to {MAX_FILE_SIZE_MB} MB.
          Data is converted to Apache Parquet for high-speed analysis.
        </p>

        {isUploading && (
          <div className="w-full max-w-xs mt-4 space-y-1.5">
            <div className="flex items-center justify-between text-[11px] font-medium text-slate-600">
              <span>Streaming upload</span>
              <span>{uploadProgress}%</span>
            </div>
            <div className="w-full h-1.5 bg-slate-200 rounded-full overflow-hidden">
              <div
                className="h-full bg-indigo-600 rounded-full transition-all duration-150"
                style={{ width: `${uploadProgress}%` }}
              />
            </div>
          </div>
        )}

        {!isUploading && (
          <div className="mt-4">
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={(e) => {
                e.stopPropagation();
                fileInputRef.current?.click();
              }}
            >
              Browse Files
            </Button>
          </div>
        )}
      </div>

      {/* Error Alert */}
      {uploadError && (
        <div className="flex items-center gap-2 p-3 rounded-lg bg-red-50 border border-red-200 text-xs text-red-800">
          <AlertCircle className="w-4 h-4 text-red-600 shrink-0" />
          <span className="flex-1">{uploadError}</span>
          <button
            onClick={() => setUploadError(null)}
            className="text-red-600 hover:text-red-900 font-semibold"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Success Alert */}
      {successFilename && (
        <div className="flex items-center gap-2 p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-xs text-emerald-800">
          <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
          <span className="flex-1 font-medium">
            Successfully uploaded and processed &quot;{successFilename}&quot;!
          </span>
          <button
            onClick={() => setSuccessFilename(null)}
            className="text-emerald-700 hover:text-emerald-900 font-semibold"
          >
            Dismiss
          </button>
        </div>
      )}
    </div>
  );
};
