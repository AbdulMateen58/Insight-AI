import React, { useState, useEffect, useCallback } from 'react';
import {
  Trash2,
  Edit2,
  Check,
  X,
  FileSpreadsheet,
  ChevronLeft,
  ChevronRight,
  Search,
  Calendar,
  AlertTriangle,
  RotateCw,
  Download,
  Sparkles,
  ShieldCheck,
} from 'lucide-react';
import { Badge } from '../common/Badge';
import { Button } from '../common/Button';
import { Modal } from '../common/Modal';
import { StateLoading } from '../common/StateLoading';
import { StateError } from '../common/StateError';
import { api, parseApiError, triggerBrowserDownload } from '../../services/api';
import type { DatasetMeta, DatasetPreviewResponse } from '../../types/api';
import { useDatasetContext } from '../../context/useDatasetContext';
import { DataQualityReview } from './DataQualityReview';
import { useNavigate } from 'react-router-dom';

interface DatasetExplorerProps {
  dataset: DatasetMeta;
  onDatasetUpdated: (updated: DatasetMeta) => void;
  onDatasetDeleted: (deletedId: string) => void;
}

export const DatasetExplorer: React.FC<DatasetExplorerProps> = ({
  dataset,
  onDatasetUpdated,
  onDatasetDeleted,
}) => {
  const {
    activeDataVersion,
    hasCleanedVersion,
    toggleActiveVersion,
    datasetQualityScore,
  } = useDatasetContext();

  const [activeTab, setActiveTab] = useState<'preview' | 'quality'>('preview');
  const navigate = useNavigate();

  // Preview state
  const [preview, setPreview] = useState<DatasetPreviewResponse | null>(null);
  const [currentPage, setCurrentPage] = useState(1);
  const [pageSize, setPageSize] = useState(50);
  const [isLoadingPreview, setIsLoadingPreview] = useState(false);
  const [previewError, setPreviewError] = useState<string | null>(null);

  // Column search filter
  const [columnSearch, setColumnSearch] = useState('');

  // Sheet switching state
  const [isSwitchingSheet, setIsSwitchingSheet] = useState(false);

  // Rename state
  const [isRenaming, setIsRenaming] = useState(false);
  const [editName, setEditName] = useState(dataset.name);
  const [isSavingName, setIsSavingName] = useState(false);

  // Delete modal state
  const [isDeleteModalOpen, setIsDeleteModalOpen] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);

  // Fetch paginated preview data
  const fetchPreview = useCallback(async (page: number, size: number) => {
    setIsLoadingPreview(true);
    setPreviewError(null);
    try {
      const data = await api.getDatasetPreview(dataset.id, page, size, activeDataVersion === 'cleaned');
      setPreview(data);
    } catch (err) {
      const formatted = parseApiError(err);
      setPreviewError(formatted.message);
    } finally {
      setIsLoadingPreview(false);
    }
  }, [dataset.id, activeDataVersion]);

  useEffect(() => {
    let isMounted = true;
    const loadPreview = async () => {
      try {
        const data = await api.getDatasetPreview(dataset.id, 1, pageSize, activeDataVersion === 'cleaned');
        if (isMounted) {
          setPreview(data);
          setCurrentPage(1);
        }
      } catch (err) {
        if (isMounted) {
          const formatted = parseApiError(err);
          setPreviewError(formatted.message);
        }
      }
    };
    loadPreview();
    return () => {
      isMounted = false;
    };
  }, [dataset.id, dataset.active_sheet, pageSize, activeDataVersion]);

  const handlePageChange = (newPage: number) => {
    setCurrentPage(newPage);
    fetchPreview(newPage, pageSize);
  };

  const handlePageSizeChange = (newSize: number) => {
    setPageSize(newSize);
    setCurrentPage(1);
    fetchPreview(1, newSize);
  };

  // Sheet Switch Handler
  const handleSheetChange = async (newSheet: string) => {
    if (newSheet === dataset.active_sheet) return;
    setIsSwitchingSheet(true);
    try {
      const updated = await api.selectWorksheet(dataset.id, newSheet);
      onDatasetUpdated(updated);
    } catch (err) {
      const formatted = parseApiError(err);
      alert(formatted.message);
    } finally {
      setIsSwitchingSheet(false);
    }
  };

  // Rename Handler
  const handleSaveRename = async () => {
    if (!editName.trim() || editName === dataset.name) {
      setIsRenaming(false);
      return;
    }
    setIsSavingName(true);
    try {
      const updated = await api.renameDataset(dataset.id, editName.trim());
      onDatasetUpdated(updated);
      setIsRenaming(false);
    } catch (err) {
      const formatted = parseApiError(err);
      alert(formatted.message);
    } finally {
      setIsSavingName(false);
    }
  };

  // Delete Handler
  const handleDeleteConfirm = async () => {
    setIsDeleting(true);
    try {
      await api.deleteDataset(dataset.id);
      setIsDeleteModalOpen(false);
      onDatasetDeleted(dataset.id);
    } catch (err) {
      const formatted = parseApiError(err);
      alert(formatted.message);
    } finally {
      setIsDeleting(false);
    }
  };

  // Filter columns based on search
  const visibleColumns = (preview?.columns || dataset.columns || []).filter((col) =>
    col.name.toLowerCase().includes(columnSearch.toLowerCase())
  );

  const getTypeBadgeVariant = (type: string) => {
    switch (type) {
      case 'integer':
      case 'float':
        return 'indigo';
      case 'datetime':
        return 'warning';
      case 'boolean':
        return 'success';
      default:
        return 'neutral';
    }
  };

  return (
    <div className="space-y-4">
      {/* Dataset Header Bar */}
      <div className="p-5 bg-white rounded-xl border border-slate-200 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4">
        {/* Left: Name and Sheet Selector */}
        <div className="space-y-1.5 flex-1 min-w-0">
          <div className="flex items-center gap-2">
            {isRenaming ? (
              <div className="flex items-center gap-2 max-w-md">
                <input
                  type="text"
                  value={editName}
                  onChange={(e) => setEditName(e.target.value)}
                  className="px-2.5 py-1 text-sm font-semibold text-slate-900 border border-indigo-400 rounded-md focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  autoFocus
                />
                <button
                  onClick={handleSaveRename}
                  disabled={isSavingName}
                  className="p-1 rounded-md text-emerald-600 hover:bg-emerald-50 transition-colors"
                  title="Save name"
                >
                  <Check className="w-4 h-4" />
                </button>
                <button
                  onClick={() => {
                    setIsRenaming(false);
                    setEditName(dataset.name);
                  }}
                  className="p-1 rounded-md text-slate-400 hover:bg-slate-100 transition-colors"
                  title="Cancel rename"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
            ) : (
              <div className="flex items-center gap-2 group flex-wrap">
                <h2 className="text-lg font-bold text-slate-900 tracking-tight truncate">
                  {dataset.name}
                </h2>
                {activeDataVersion === 'cleaned' ? (
                  <Badge variant="success" className="flex items-center gap-1">
                    <Sparkles className="w-3 h-3 text-emerald-600" />
                    Cleaned Data
                  </Badge>
                ) : (
                  <Badge variant="neutral">Raw Data</Badge>
                )}
                <button
                  onClick={() => setIsRenaming(true)}
                  className="opacity-0 group-hover:opacity-100 p-1 text-slate-400 hover:text-slate-700 hover:bg-slate-100 rounded transition-all"
                  title="Rename dataset"
                >
                  <Edit2 className="w-3.5 h-3.5" />
                </button>
              </div>
            )}
          </div>

          <div className="flex items-center gap-2 text-xs text-slate-500">
            <span>Original file: <code className="font-mono text-slate-700">{dataset.original_filename}</code></span>
            <span>•</span>
            <span className="flex items-center gap-1">
              <Calendar className="w-3 h-3 text-slate-400" />
              {new Date(dataset.created_at).toLocaleString()}
            </span>
          </div>
        </div>

        {/* Right: Worksheet Selector & Delete Control */}
        <div className="flex items-center gap-3 shrink-0">
          {/* Excel Sheet Dropdown */}
          {dataset.sheets && dataset.sheets.length > 1 && (
            <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-50 border border-slate-200 text-xs">
              <FileSpreadsheet className="w-4 h-4 text-emerald-600" />
              <span className="font-medium text-slate-600">Sheet:</span>
              <select
                value={dataset.active_sheet || ''}
                onChange={(e) => handleSheetChange(e.target.value)}
                disabled={isSwitchingSheet}
                className="bg-transparent font-semibold text-slate-800 focus:outline-none cursor-pointer"
              >
                {dataset.sheets.map((sheet) => (
                  <option key={sheet} value={sheet}>
                    {sheet}
                  </option>
                ))}
              </select>
              {isSwitchingSheet && <RotateCw className="w-3.5 h-3.5 animate-spin text-slate-400" />}
            </div>
          )}

          <Button
            variant="primary"
            size="sm"
            onClick={async () => {
              try {
                await api.generateDashboard(dataset.id, undefined, activeDataVersion === 'cleaned');
              } catch {
                // Ignore if already generated or error, navigate anyway
              }
              navigate('/');
            }}
            icon={<Sparkles className="w-3.5 h-3.5" />}
            className="bg-indigo-600 hover:bg-indigo-700 text-white"
          >
            Dashboard
          </Button>

          <Button
            variant="secondary"
            size="sm"
            onClick={async () => {
              try {
                const { blob, filename } = await api.exportDatasetCsv(dataset.id);
                triggerBrowserDownload(blob, filename);
              } catch (err) {
                console.error('Failed to export CSV:', err);
              }
            }}
            icon={<Download className="w-3.5 h-3.5" />}
          >
            Export CSV
          </Button>

          <Button
            variant="secondary"
            size="sm"
            onClick={async () => {
              try {
                const { blob, filename } = await api.exportDatasetExcel(dataset.id);
                triggerBrowserDownload(blob, filename);
              } catch (err) {
                console.error('Failed to export Excel:', err);
              }
            }}
            icon={<Download className="w-3.5 h-3.5" />}
          >
            Export Excel
          </Button>

          <Button
            variant="danger"
            size="sm"
            onClick={() => setIsDeleteModalOpen(true)}
            icon={<Trash2 className="w-4 h-4" />}
          >
            Delete
          </Button>
        </div>
      </div>

      {/* Metadata KPI Summary Bar */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
        <div className="p-3 bg-white rounded-lg border border-slate-200">
          <span className="text-[11px] font-medium text-slate-400 uppercase tracking-wider block">
            Total Rows
          </span>
          <span className="text-base font-bold text-slate-900 mt-0.5 block">
            {dataset.row_count.toLocaleString()}
          </span>
        </div>

        <div className="p-3 bg-white rounded-lg border border-slate-200">
          <span className="text-[11px] font-medium text-slate-400 uppercase tracking-wider block">
            Total Columns
          </span>
          <span className="text-base font-bold text-slate-900 mt-0.5 block">
            {dataset.column_count}
          </span>
        </div>

        <div className="p-3 bg-white rounded-lg border border-slate-200">
          <span className="text-[11px] font-medium text-slate-400 uppercase tracking-wider block">
            Quality Score
          </span>
          <span
            className={`text-base font-bold mt-0.5 block ${
              (datasetQualityScore ?? 100) >= 85
                ? 'text-emerald-700'
                : (datasetQualityScore ?? 100) >= 60
                ? 'text-amber-700'
                : 'text-rose-700'
            }`}
          >
            {datasetQualityScore !== null ? `${datasetQualityScore}/100` : '—'}
          </span>
        </div>

        <div className="p-3 bg-white rounded-lg border border-slate-200">
          <span className="text-[11px] font-medium text-slate-400 uppercase tracking-wider block">
            File Size
          </span>
          <span className="text-base font-bold text-slate-900 mt-0.5 block">
            {(dataset.size_bytes / 1024).toFixed(1)} KB
          </span>
        </div>

        <div className="p-3 bg-white rounded-lg border border-slate-200">
          <span className="text-[11px] font-medium text-slate-400 uppercase tracking-wider block">
            Format
          </span>
          <span className="text-base font-bold text-indigo-600 uppercase mt-0.5 block">
            {dataset.file_type}
          </span>
        </div>

        <div className="hidden lg:block p-3 bg-white rounded-lg border border-slate-200">
          <span className="text-[11px] font-medium text-slate-400 uppercase tracking-wider block">
            Storage Engine
          </span>
          <span className="text-xs font-semibold text-emerald-700 mt-1 block">
            Apache Parquet
          </span>
        </div>
      </div>

      {/* View Tabs: Preview vs Data Quality & Cleaning */}
      <div className="flex items-center gap-2 border-b border-slate-200 pt-1">
        <button
          onClick={() => setActiveTab('preview')}
          className={`flex items-center gap-2 px-4 py-2.5 text-sm font-semibold border-b-2 transition-all ${
            activeTab === 'preview'
              ? 'border-indigo-600 text-indigo-600'
              : 'border-transparent text-slate-500 hover:text-slate-900'
          }`}
        >
          <FileSpreadsheet className="w-4 h-4" />
          <span>Tabular Preview</span>
        </button>
        <button
          onClick={() => setActiveTab('quality')}
          className={`flex items-center gap-2 px-4 py-2.5 text-sm font-semibold border-b-2 transition-all ${
            activeTab === 'quality'
              ? 'border-indigo-600 text-indigo-600'
              : 'border-transparent text-slate-500 hover:text-slate-900'
          }`}
        >
          <ShieldCheck className="w-4 h-4" />
          <span>Data Quality & Safe Cleaning</span>
          {datasetQualityScore !== null && (
            <span
              className={`text-[11px] px-2 py-0.5 rounded-full font-bold ${
                datasetQualityScore >= 85
                  ? 'bg-emerald-100 text-emerald-800'
                  : datasetQualityScore >= 60
                  ? 'bg-amber-100 text-amber-800'
                  : 'bg-rose-100 text-rose-800'
              }`}
            >
              {datasetQualityScore}%
            </span>
          )}
        </button>
      </div>

      {activeTab === 'quality' ? (
        <DataQualityReview
          datasetId={dataset.id}
          datasetName={dataset.name}
          activeVersion={activeDataVersion}
          hasCleanedVersion={hasCleanedVersion}
          onVersionToggled={(newVer) => toggleActiveVersion(newVer)}
          onCleaningCompleted={() => fetchPreview(1, pageSize)}
        />
      ) : (
      /* Tabular Data Preview Table */
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden flex flex-col">
        {/* Table Controls Bar */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between p-4 border-b border-slate-100 gap-3">
          <div className="flex items-center gap-2">
            <h3 className="text-sm font-semibold text-slate-900">
              Data Preview
            </h3>
            <span className="text-xs text-slate-500">
              (Page {currentPage} of {preview?.total_pages || 1})
            </span>
          </div>

          <div className="flex items-center gap-3">
            {/* Search column input */}
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                placeholder="Filter columns..."
                value={columnSearch}
                onChange={(e) => setColumnSearch(e.target.value)}
                className="pl-8 pr-3 py-1.5 text-xs bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 w-44"
              />
            </div>

            {/* Page Size Selector */}
            <div className="flex items-center gap-1.5 text-xs text-slate-500">
              <span>Rows:</span>
              <select
                value={pageSize}
                onChange={(e) => handlePageSizeChange(Number(e.target.value))}
                className="bg-slate-50 border border-slate-200 rounded px-2 py-1 text-xs font-medium text-slate-700 focus:outline-none cursor-pointer"
              >
                <option value={25}>25</option>
                <option value={50}>50</option>
                <option value={100}>100</option>
              </select>
            </div>
          </div>
        </div>

        {/* Table Content */}
        {isLoadingPreview ? (
          <StateLoading title="Fetching paginated rows..." subtitle="Reading Parquet via DuckDB" />
        ) : previewError ? (
          <StateError message={previewError} onRetry={() => fetchPreview(currentPage, pageSize)} />
        ) : (
          <div className="overflow-x-auto max-h-[550px] relative">
            <table className="w-full text-left border-collapse text-xs">
              <thead className="bg-slate-50 sticky top-0 z-10 border-b border-slate-200 shadow-xs">
                <tr>
                  <th className="py-2.5 px-3 font-mono font-medium text-slate-400 w-12 text-center border-r border-slate-200">
                    #
                  </th>
                  {visibleColumns.map((col) => (
                    <th
                      key={col.name}
                      className="py-2.5 px-3 text-slate-700 font-semibold border-r border-slate-200 last:border-r-0 whitespace-nowrap"
                    >
                      <div className="flex items-center gap-2">
                        <span className="truncate max-w-[180px]" title={col.name}>
                          {col.name}
                        </span>
                        <Badge variant={getTypeBadgeVariant(col.inferred_type)} size="sm">
                          {col.inferred_type}
                        </Badge>
                      </div>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {preview?.rows && preview.rows.length > 0 ? (
                  preview.rows.map((row, rIdx) => {
                    const rowNumber = (currentPage - 1) * pageSize + rIdx + 1;
                    return (
                      <tr
                        key={rIdx}
                        className="hover:bg-slate-50/80 transition-colors"
                      >
                        <td className="py-2 px-3 text-center font-mono text-slate-400 border-r border-slate-100">
                          {rowNumber}
                        </td>
                        {visibleColumns.map((col) => {
                          const val = row[col.name];
                          const isNull = val === null || val === undefined;
                          const isNumeric = col.inferred_type === 'integer' || col.inferred_type === 'float';

                          return (
                            <td
                              key={col.name}
                              className={`py-2 px-3 border-r border-slate-100 last:border-r-0 whitespace-nowrap max-w-[240px] truncate ${
                                isNumeric ? 'text-right font-mono' : 'text-left'
                              }`}
                              title={isNull ? 'null' : String(val)}
                            >
                              {isNull ? (
                                <span className="text-slate-300 italic text-[11px]">null</span>
                              ) : (
                                String(val)
                              )}
                            </td>
                          );
                        })}
                      </tr>
                    );
                  })
                ) : (
                  <tr>
                    <td
                      colSpan={visibleColumns.length + 1}
                      className="py-8 text-center text-slate-400 italic"
                    >
                      No rows available in this worksheet.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}

        {/* Pagination Footer Bar */}
        <div className="flex items-center justify-between px-5 py-3.5 bg-slate-50/70 border-t border-slate-200 text-xs">
          <span className="text-slate-500">
            Showing{' '}
            <strong className="text-slate-800">
              {dataset.row_count === 0 ? 0 : (currentPage - 1) * pageSize + 1}
            </strong>{' '}
            to{' '}
            <strong className="text-slate-800">
              {Math.min(currentPage * pageSize, dataset.row_count)}
            </strong>{' '}
            of <strong className="text-slate-800">{dataset.row_count.toLocaleString()}</strong> rows
          </span>

          <div className="flex items-center gap-2">
            <Button
              variant="secondary"
              size="sm"
              disabled={currentPage <= 1 || isLoadingPreview}
              onClick={() => handlePageChange(currentPage - 1)}
              icon={<ChevronLeft className="w-3.5 h-3.5" />}
            >
              Previous
            </Button>

            <span className="px-2 font-medium text-slate-700">
              {currentPage} / {preview?.total_pages || 1}
            </span>

            <Button
              variant="secondary"
              size="sm"
              disabled={!preview || currentPage >= preview.total_pages || isLoadingPreview}
              onClick={() => handlePageChange(currentPage + 1)}
              icon={<ChevronRight className="w-3.5 h-3.5" />}
            >
              Next
            </Button>
          </div>
        </div>
      </div>
      )}

      {/* Delete Confirmation Modal */}
      <Modal
        isOpen={isDeleteModalOpen}
        onClose={() => !isDeleting && setIsDeleteModalOpen(false)}
        title="Delete Dataset"
        description="Permanently remove this dataset and its storage files"
        footer={
          <>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => setIsDeleteModalOpen(false)}
              disabled={isDeleting}
            >
              Cancel
            </Button>
            <Button
              variant="danger"
              size="sm"
              onClick={handleDeleteConfirm}
              isLoading={isDeleting}
              icon={<Trash2 className="w-3.5 h-3.5" />}
            >
              Confirm Deletion
            </Button>
          </>
        }
      >
        <div className="flex items-start gap-3">
          <div className="w-9 h-9 rounded-full bg-red-100 flex items-center justify-center text-red-600 shrink-0">
            <AlertTriangle className="w-5 h-5" />
          </div>
          <div className="text-xs text-slate-600 space-y-2">
            <p>
              Are you sure you want to delete <strong className="text-slate-900">&quot;{dataset.name}&quot;</strong>?
            </p>
            <p>
              This action will permanently purge the uploaded source file, Apache Parquet tables, and
              all extracted metadata from this session. This cannot be undone.
            </p>
          </div>
        </div>
      </Modal>
    </div>
  );
};
