import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useDatasetContext } from '../context/useDatasetContext';
import { api, parseApiError, triggerBrowserDownload } from '../services/api';
import type { FormattedError } from '../services/api';
import type { ReportMetadataResponse } from '../types/api';
import { Card } from '../components/common/Card';
import { Badge } from '../components/common/Badge';
import { Button } from '../components/common/Button';
import { StateEmpty } from '../components/common/StateEmpty';
import { StateLoading } from '../components/common/StateLoading';
import {
  FileText,
  FileSpreadsheet,
  Download,
  CheckCircle2,
  AlertTriangle,
  Database,
  Layers,
  ShieldCheck,
  Table as TableIcon,
  X,
  Sparkles,
} from 'lucide-react';

export const ReportsPage: React.FC = () => {
  const navigate = useNavigate();
  const { activeDataset, setActiveDataset, datasets, isLoadingDatasets } = useDatasetContext();
  const currentDataset = activeDataset || (datasets.length > 0 ? datasets[0] : null);

  // Metadata state
  const [reportMetadata, setReportMetadata] = useState<ReportMetadataResponse | null>(null);

  // PDF Report configuration state
  const [pdfTitle, setPdfTitle] = useState<string>('Executive Data Analysis & Quality Audit');
  const [includeSummary, setIncludeSummary] = useState<boolean>(true);
  const [includeProfiling, setIncludeProfiling] = useState<boolean>(true);
  const [includeCorrelations, setIncludeCorrelations] = useState<boolean>(true);
  const [includeWarnings, setIncludeWarnings] = useState<boolean>(true);
  const [isGeneratingPdf, setIsGeneratingPdf] = useState<boolean>(false);

  // Tabular Data Export configuration state
  const [exportFormat, setExportFormat] = useState<'csv' | 'xlsx'>('csv');
  const [deselectedColumns, setDeselectedColumns] = useState<Set<string>>(new Set());
  const [rowLimit, setRowLimit] = useState<string>('all');
  const [includeExcelSummary, setIncludeExcelSummary] = useState<boolean>(true);
  const [isExportingData, setIsExportingData] = useState<boolean>(false);

  // Custom Table Export state
  const [isExportingTable, setIsExportingTable] = useState<boolean>(false);

  // Feedback notifications
  const [feedbackSuccess, setFeedbackSuccess] = useState<string | null>(null);
  const [feedbackError, setFeedbackError] = useState<FormattedError | null>(null);

  const selectedColumns = (currentDataset?.columns || [])
    .map((c) => c.name)
    .filter((name) => !deselectedColumns.has(name));

  // Fetch report preview metadata
  useEffect(() => {
    const datasetId = currentDataset?.id;
    if (!datasetId) {
      return;
    }

    let isMounted = true;
    queueMicrotask(() => {
      if (isMounted) {
        setReportMetadata(null);
      }
    });

    api
      .getReportMetadata(datasetId)
      .then((meta) => {
        if (isMounted) {
          setReportMetadata(meta);
        }
      })
      .catch(() => {
        // Non-blocking metadata preview fallback
      });

    return () => {
      isMounted = false;
    };
  }, [currentDataset?.id]);

  // Handle PDF Generation
  const handleGeneratePdf = async () => {
    if (!currentDataset) return;
    setIsGeneratingPdf(true);
    setFeedbackError(null);
    setFeedbackSuccess(null);

    try {
      const { blob, filename } = await api.exportDatasetPdf(currentDataset.id, {
        title: pdfTitle.trim() || 'Executive Data Analysis & Quality Audit',
        include_summary: includeSummary,
        include_profiling: includeProfiling,
        include_correlations: includeCorrelations,
        include_quality_warnings: includeWarnings,
        selected_columns:
          selectedColumns.length > 0 && selectedColumns.length < currentDataset.columns.length
            ? selectedColumns
            : undefined,
      });

      triggerBrowserDownload(blob, filename);
      setFeedbackSuccess(`PDF report generated successfully: ${filename}`);
    } catch (err) {
      setFeedbackError(parseApiError(err));
    } finally {
      setIsGeneratingPdf(false);
    }
  };

  // Handle Tabular Data Export (CSV or Excel)
  const handleExportData = async () => {
    if (!currentDataset) return;
    setIsExportingData(true);
    setFeedbackError(null);
    setFeedbackSuccess(null);

    const limitNum = rowLimit === 'all' ? undefined : parseInt(rowLimit, 10);
    const colsToExport =
      selectedColumns.length > 0 && selectedColumns.length < currentDataset.columns.length
        ? selectedColumns
        : undefined;

    try {
      if (exportFormat === 'csv') {
        const { blob, filename } = await api.exportDatasetCsv(
          currentDataset.id,
          colsToExport,
          limitNum
        );
        triggerBrowserDownload(blob, filename);
        setFeedbackSuccess(`CSV dataset exported successfully: ${filename}`);
      } else {
        const { blob, filename } = await api.exportDatasetExcel(
          currentDataset.id,
          colsToExport,
          limitNum,
          includeExcelSummary
        );
        triggerBrowserDownload(blob, filename);
        setFeedbackSuccess(`Excel workbook exported successfully: ${filename}`);
      }
    } catch (err) {
      setFeedbackError(parseApiError(err));
    } finally {
      setIsExportingData(false);
    }
  };

  // Handle Column Schema Table Export
  const handleExportSchemaTable = async (format: 'csv' | 'xlsx') => {
    if (!currentDataset) return;
    setIsExportingTable(true);
    setFeedbackError(null);
    setFeedbackSuccess(null);

    const columns = ['Column Name', 'Inferred Type', 'Null Count', 'Null %', 'Sample Values'];
    const rows = currentDataset.columns.map((c) => {
      const nullPct =
        currentDataset.row_count > 0
          ? ((c.null_count / currentDataset.row_count) * 100).toFixed(1) + '%'
          : '0%';
      const samplePreview = (c.sample_values || []).slice(0, 3).join(', ');
      return [c.name, c.inferred_type, c.null_count, nullPct, samplePreview];
    });

    try {
      const { blob, filename } = await api.exportCustomTable({
        format,
        title: `${currentDataset.name} - Column Schema Audit`,
        columns,
        rows,
        filename: `${currentDataset.name}_schema_audit`,
      });
      triggerBrowserDownload(blob, filename);
      setFeedbackSuccess(`Schema table exported successfully as ${filename}`);
    } catch (err) {
      setFeedbackError(parseApiError(err));
    } finally {
      setIsExportingTable(false);
    }
  };

  // Toggle single column selection
  const handleToggleColumn = (colName: string) => {
    setDeselectedColumns((prev) => {
      const next = new Set(prev);
      if (next.has(colName)) {
        next.delete(colName);
      } else {
        next.add(colName);
      }
      return next;
    });
  };

  // Toggle all columns
  const handleSelectAllColumns = () => {
    if (!currentDataset) return;
    if (deselectedColumns.size === 0) {
      setDeselectedColumns(new Set(currentDataset.columns.map((c) => c.name)));
    } else {
      setDeselectedColumns(new Set());
    }
  };

  if (isLoadingDatasets) {
    return (
      <StateLoading
        title="Loading Export Engine"
        subtitle="Retrieving datasets and export capabilities..."
      />
    );
  }

  if (datasets.length === 0 || !currentDataset) {
    return (
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pb-2 border-b border-slate-200">
          <div>
            <h1 className="text-2xl font-bold text-slate-900 tracking-tight">Reports & Exports</h1>
            <p className="text-sm text-slate-500 mt-1">
              Download clean CSV data, styled Excel workbooks, and publication-ready PDF analysis reports.
            </p>
          </div>
          <Badge variant="indigo" size="md">
            Phase 7 Active
          </Badge>
        </div>

        <Card>
          <StateEmpty
            icon={<FileSpreadsheet className="w-8 h-8 text-indigo-500" />}
            title="No Datasets Available for Export"
            description="Upload or select a dataset first to generate executive PDF reports, CSV streams, or Excel workbooks."
            actionLabel="Go to Datasets"
            onAction={() => navigate('/datasets')}
          />
        </Card>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pb-2 border-b border-slate-200">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight">Reports & Exports</h1>
          <p className="text-sm text-slate-500 mt-1">
            Generate executive summaries, export clean datasets in CSV or Excel, and download analysis tables.
          </p>
        </div>

        {/* Dataset Switcher & Status */}
        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-2 bg-white border border-slate-200 rounded-lg px-3 py-1.5 shadow-sm">
            <Database className="w-4 h-4 text-indigo-600" />
            <select
              aria-label="Active Dataset for Export"
              value={currentDataset.id}
              onChange={(e) => {
                const found = datasets.find((d) => d.id === e.target.value);
                if (found) setActiveDataset(found);
              }}
              className="text-sm font-medium text-slate-700 bg-transparent border-none focus:outline-none focus:ring-0 cursor-pointer pr-4"
            >
              {datasets.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name} ({d.row_count.toLocaleString()} rows)
                </option>
              ))}
            </select>
          </div>

          <Badge variant="success" size="md" icon={<ShieldCheck className="w-3.5 h-3.5" />}>
            Verified Export
          </Badge>
        </div>
      </div>

      {/* Feedback Alerts */}
      {feedbackSuccess && (
        <div className="bg-emerald-50 border border-emerald-200 rounded-lg p-4 flex items-center justify-between shadow-sm animate-fade-in">
          <div className="flex items-center gap-3">
            <CheckCircle2 className="w-5 h-5 text-emerald-600 flex-shrink-0" />
            <p className="text-sm font-medium text-emerald-800">{feedbackSuccess}</p>
          </div>
          <button
            onClick={() => setFeedbackSuccess(null)}
            className="text-emerald-500 hover:text-emerald-700 p-1"
            aria-label="Dismiss success message"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {feedbackError && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-4 flex items-center justify-between shadow-sm animate-fade-in">
          <div className="flex items-center gap-3">
            <AlertTriangle className="w-5 h-5 text-red-600 flex-shrink-0" />
            <div>
              <p className="text-sm font-medium text-red-800">{feedbackError.message}</p>
              <p className="text-xs text-red-600 mt-0.5">Code: {feedbackError.code}</p>
            </div>
          </div>
          <button
            onClick={() => setFeedbackError(null)}
            className="text-red-500 hover:text-red-700 p-1"
            aria-label="Dismiss error message"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* Dataset Overview KPI Banner */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Total Observations
            </span>
            <Layers className="w-4 h-4 text-indigo-500" />
          </div>
          <p className="text-2xl font-bold text-slate-900 mt-2">
            {currentDataset.row_count.toLocaleString()}
          </p>
          <span className="text-xs text-slate-400">Validated Parquet rows</span>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Attributes / Schema
            </span>
            <TableIcon className="w-4 h-4 text-emerald-500" />
          </div>
          <p className="text-2xl font-bold text-slate-900 mt-2">{currentDataset.column_count}</p>
          <span className="text-xs text-slate-400">Clean inferred columns</span>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Health Quality Index
            </span>
            <ShieldCheck className="w-4 h-4 text-amber-500" />
          </div>
          <p className="text-2xl font-bold text-slate-900 mt-2">
            {reportMetadata ? `${reportMetadata.health_score.toFixed(0)}/100` : '—'}
          </p>
          <span className="text-xs text-slate-400">
            {reportMetadata ? `${reportMetadata.completeness_percentage.toFixed(1)}% complete` : 'Profiling cache'}
          </span>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Raw File Size
            </span>
            <Database className="w-4 h-4 text-blue-500" />
          </div>
          <p className="text-2xl font-bold text-slate-900 mt-2">
            {(currentDataset.size_bytes / (1024 * 1024)).toFixed(2)} MB
          </p>
          <span className="text-xs text-slate-400">{currentDataset.file_type.toUpperCase()} Source</span>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Card 1: Executive PDF Analysis Report */}
        <Card
          title={
            <div className="flex items-center gap-2">
              <FileText className="w-5 h-5 text-indigo-600" />
              <span>Executive PDF Analysis Report</span>
            </div>
          }
          subtitle="Generate a publication-ready PDF with executive KPIs, profiling, quality warnings, and correlations."
        >
          <div className="space-y-4">
            <div>
              <label htmlFor="pdf-title-input" className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1">
                Report Document Title
              </label>
              <input
                id="pdf-title-input"
                type="text"
                value={pdfTitle}
                onChange={(e) => setPdfTitle(e.target.value)}
                placeholder="Executive Data Analysis & Quality Audit"
                className="w-full text-sm border border-slate-300 rounded-lg px-3 py-2 text-slate-800 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
            </div>

            <div>
              <span className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-2">
                Report Sections to Include
              </span>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-sm text-slate-700">
                <label className="flex items-center gap-2 p-2 rounded-lg border border-slate-200 bg-slate-50/50 hover:bg-slate-50 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={includeSummary}
                    onChange={(e) => setIncludeSummary(e.target.checked)}
                    className="rounded text-indigo-600 focus:ring-indigo-500"
                  />
                  <span>Executive KPI Summary</span>
                </label>

                <label className="flex items-center gap-2 p-2 rounded-lg border border-slate-200 bg-slate-50/50 hover:bg-slate-50 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={includeProfiling}
                    onChange={(e) => setIncludeProfiling(e.target.checked)}
                    className="rounded text-indigo-600 focus:ring-indigo-500"
                  />
                  <span>Schema Profiling Audit</span>
                </label>

                <label className="flex items-center gap-2 p-2 rounded-lg border border-slate-200 bg-slate-50/50 hover:bg-slate-50 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={includeCorrelations}
                    onChange={(e) => setIncludeCorrelations(e.target.checked)}
                    className="rounded text-indigo-600 focus:ring-indigo-500"
                  />
                  <span>Top Correlation Pairs</span>
                </label>

                <label className="flex items-center gap-2 p-2 rounded-lg border border-slate-200 bg-slate-50/50 hover:bg-slate-50 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={includeWarnings}
                    onChange={(e) => setIncludeWarnings(e.target.checked)}
                    className="rounded text-indigo-600 focus:ring-indigo-500"
                  />
                  <span>Data Quality Warnings</span>
                </label>
              </div>
            </div>

            <div className="bg-indigo-50/60 border border-indigo-100 rounded-lg p-3 text-xs text-indigo-900 space-y-1">
              <div className="flex items-center gap-1.5 font-semibold text-indigo-800">
                <Sparkles className="w-3.5 h-3.5 text-indigo-600" />
                <span>Publication Quality Guarantees</span>
              </div>
              <p>
                Dynamic two-pass running page numbers (Page X of Y), header breadcrumbs,
                strict cell wrapping without text clipping, and formal analytical limitation notices.
              </p>
            </div>

            <div className="pt-2">
              <Button
                variant="primary"
                onClick={handleGeneratePdf}
                isLoading={isGeneratingPdf}
                disabled={isGeneratingPdf}
                icon={<Download className="w-4 h-4" />}
                className="w-full"
              >
                {isGeneratingPdf ? 'Compiling PDF Report...' : 'Download Executive PDF Report'}
              </Button>
            </div>
          </div>
        </Card>

        {/* Card 2: Tabular Dataset Exporter (CSV & Excel) */}
        <Card
          title={
            <div className="flex items-center gap-2">
              <FileSpreadsheet className="w-5 h-5 text-emerald-600" />
              <span>Tabular Dataset Export</span>
            </div>
          }
          subtitle="Export clean tabular datasets directly from verified Parquet storage into CSV or formatted Excel workbooks."
        >
          <div className="space-y-4">
            {/* Format Selector */}
            <div>
              <span className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-2">
                Export Target Format
              </span>
              <div className="grid grid-cols-2 gap-3">
                <button
                  type="button"
                  onClick={() => setExportFormat('csv')}
                  className={`flex flex-col items-start p-3 rounded-xl border text-left transition-all ${
                    exportFormat === 'csv'
                      ? 'border-indigo-600 bg-indigo-50/50 ring-1 ring-indigo-600'
                      : 'border-slate-200 bg-white hover:bg-slate-50'
                  }`}
                >
                  <span className="text-sm font-semibold text-slate-900">CSV (.csv)</span>
                  <span className="text-xs text-slate-500 mt-1">
                    RFC 4180 standard UTF-8 stream. Ideal for pandas, R, and databases.
                  </span>
                </button>

                <button
                  type="button"
                  onClick={() => setExportFormat('xlsx')}
                  className={`flex flex-col items-start p-3 rounded-xl border text-left transition-all ${
                    exportFormat === 'xlsx'
                      ? 'border-emerald-600 bg-emerald-50/50 ring-1 ring-emerald-600'
                      : 'border-slate-200 bg-white hover:bg-slate-50'
                  }`}
                >
                  <span className="text-sm font-semibold text-slate-900">Excel (.xlsx)</span>
                  <span className="text-xs text-slate-500 mt-1">
                    Multi-sheet openpyxl workbook with audit sheet and freeze panes.
                  </span>
                </button>
              </div>
            </div>

            {/* Row Limit & Excel Options */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label htmlFor="row-limit-select" className="block text-xs font-semibold uppercase tracking-wider text-slate-600 mb-1">
                  Row Export Limit
                </label>
                <select
                  id="row-limit-select"
                  value={rowLimit}
                  onChange={(e) => setRowLimit(e.target.value)}
                  className="w-full text-sm border border-slate-300 rounded-lg px-3 py-2 text-slate-800 bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
                >
                  <option value="all">All Rows ({currentDataset.row_count.toLocaleString()})</option>
                  <option value="1000">Top 1,000 rows</option>
                  <option value="5000">Top 5,000 rows</option>
                  <option value="10000">Top 10,000 rows</option>
                  <option value="25000">Top 25,000 rows</option>
                  <option value="50000">Top 50,000 rows</option>
                </select>
              </div>

              {exportFormat === 'xlsx' && (
                <div className="flex items-end">
                  <label className="flex items-center gap-2 p-2 rounded-lg border border-slate-200 bg-slate-50 text-xs text-slate-700 w-full cursor-pointer">
                    <input
                      type="checkbox"
                      checked={includeExcelSummary}
                      onChange={(e) => setIncludeExcelSummary(e.target.checked)}
                      className="rounded text-emerald-600 focus:ring-emerald-500"
                    />
                    <span>Include "Summary & Profile" Sheet</span>
                  </label>
                </div>
              )}
            </div>

            {/* Column Selector */}
            <div>
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-600">
                  Select Columns ({selectedColumns.length}/{currentDataset.columns.length})
                </span>
                <button
                  type="button"
                  onClick={handleSelectAllColumns}
                  className="text-xs text-indigo-600 hover:text-indigo-800 font-medium"
                >
                  {selectedColumns.length === currentDataset.columns.length
                    ? 'Deselect All'
                    : 'Select All'}
                </button>
              </div>

              <div className="max-h-36 overflow-y-auto border border-slate-200 rounded-lg p-2.5 space-y-1 bg-slate-50/50">
                {currentDataset.columns.map((col) => (
                  <label
                    key={col.name}
                    className="flex items-center gap-2 text-xs text-slate-700 hover:bg-slate-100 p-1 rounded cursor-pointer"
                  >
                    <input
                      type="checkbox"
                      checked={selectedColumns.includes(col.name)}
                      onChange={() => handleToggleColumn(col.name)}
                      className="rounded text-indigo-600 focus:ring-indigo-500"
                    />
                    <span className="font-mono text-slate-900">{col.name}</span>
                    <span className="text-[10px] text-slate-400">({col.inferred_type})</span>
                  </label>
                ))}
              </div>
            </div>

            <div className="pt-2">
              <Button
                variant="primary"
                onClick={handleExportData}
                isLoading={isExportingData}
                disabled={isExportingData || selectedColumns.length === 0}
                icon={<Download className="w-4 h-4" />}
                className="w-full"
              >
                {isExportingData
                  ? 'Streaming Export...'
                  : `Export Dataset as ${exportFormat.toUpperCase()}`}
              </Button>
            </div>
          </div>
        </Card>
      </div>

      {/* Card 3: Quick Analysis Table Exporter */}
      <Card
        title={
          <div className="flex items-center gap-2">
            <TableIcon className="w-5 h-5 text-indigo-600" />
            <span>Column Schema & Quality Audit Table</span>
          </div>
        }
        subtitle="Export the computed column audit schema as an instant standalone table."
        action={
          <div className="flex items-center gap-2">
            <Button
              variant="secondary"
              size="sm"
              onClick={() => handleExportSchemaTable('csv')}
              isLoading={isExportingTable}
              disabled={isExportingTable}
              icon={<Download className="w-3.5 h-3.5" />}
            >
              Export Schema CSV
            </Button>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => handleExportSchemaTable('xlsx')}
              isLoading={isExportingTable}
              disabled={isExportingTable}
              icon={<Download className="w-3.5 h-3.5" />}
            >
              Export Schema Excel
            </Button>
          </div>
        }
      >
        <div className="overflow-x-auto border border-slate-200 rounded-lg">
          <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
            <thead className="bg-slate-50 font-semibold text-slate-700">
              <tr>
                <th className="py-2.5 px-3">Column Name</th>
                <th className="py-2.5 px-3">Type</th>
                <th className="py-2.5 px-3">Missing Values</th>
                <th className="py-2.5 px-3">Missing %</th>
                <th className="py-2.5 px-3">Sample Preview</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-slate-600 bg-white">
              {currentDataset.columns.slice(0, 8).map((col) => {
                const nullPct =
                  currentDataset.row_count > 0
                    ? ((col.null_count / currentDataset.row_count) * 100).toFixed(1) + '%'
                    : '0%';
                return (
                  <tr key={col.name} className="hover:bg-slate-50">
                    <td className="py-2 px-3 font-mono text-slate-900 font-medium">{col.name}</td>
                    <td className="py-2 px-3">
                      <span className="inline-flex items-center px-2 py-0.5 rounded text-[11px] font-medium bg-slate-100 text-slate-700">
                        {col.inferred_type}
                      </span>
                    </td>
                    <td className="py-2 px-3">{col.null_count.toLocaleString()}</td>
                    <td className="py-2 px-3">{nullPct}</td>
                    <td className="py-2 px-3 text-slate-400 font-mono truncate max-w-xs">
                      {(col.sample_values || []).slice(0, 3).join(', ') || '—'}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          {currentDataset.columns.length > 8 && (
            <div className="p-2 text-center text-xs text-slate-400 bg-slate-50 border-t border-slate-100">
              Showing 8 of {currentDataset.columns.length} columns. Full set included in export.
            </div>
          )}
        </div>
      </Card>
    </div>
  );
};
