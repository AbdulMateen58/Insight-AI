import React, { useEffect, useState, useMemo, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { useDatasetContext } from '../context/useDatasetContext';
import { api, parseApiError } from '../services/api';
import type { FormattedError } from '../services/api';
import type { DatasetProfileResponse, ColumnProfile } from '../types/api';
import { Card } from '../components/common/Card';
import { Badge } from '../components/common/Badge';
import { Button } from '../components/common/Button';
import { StateLoading } from '../components/common/StateLoading';
import { StateEmpty } from '../components/common/StateEmpty';
import { StateError } from '../components/common/StateError';
import { QualityAlertsBanner } from '../components/profiling/QualityAlertsBanner';
import { ColumnProfileDetail } from '../components/profiling/ColumnProfileDetail';
import {
  RefreshCw,
  Search,
  ChevronDown,
  ChevronRight,
  Database,
  Layers,
  FileSpreadsheet,
  AlertCircle,
  CheckCircle2,
  TrendingUp,
  HardDrive,
  ExternalLink,
} from 'lucide-react';

export const ProfilingPage: React.FC = () => {
  const navigate = useNavigate();
  const { activeDataset, setActiveDataset, datasets, isLoadingDatasets } =
    useDatasetContext();

  const currentDataset = activeDataset || (datasets.length > 0 ? datasets[0] : null);

  const [profile, setProfile] = useState<DatasetProfileResponse | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [isRefreshing, setIsRefreshing] = useState<boolean>(false);
  const [error, setError] = useState<FormattedError | null>(null);

  // Filters & Search
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [typeFilter, setTypeFilter] = useState<string>('all');
  const [expandedColumns, setExpandedColumns] = useState<Set<string>>(new Set());

  // Load profile whenever active dataset changes
  useEffect(() => {
    if (!currentDataset?.id) {
      return;
    }

    let isMounted = true;
    queueMicrotask(() => {
      if (isMounted) {
        setIsLoading(true);
        setError(null);
      }
    });

    api
      .getDatasetProfile(currentDataset.id, false)
      .then((data) => {
        if (isMounted) {
          setProfile(data);
          setIsLoading(false);
        }
      })
      .catch((err) => {
        if (isMounted) {
          setError(parseApiError(err));
          setIsLoading(false);
        }
      });

    return () => {
      isMounted = false;
    };
  }, [currentDataset?.id]);

  const handleRefresh = useCallback(async () => {
    if (!currentDataset?.id) return;
    setIsRefreshing(true);
    setError(null);
    try {
      const data = await api.getDatasetProfile(currentDataset.id, true);
      setProfile(data);
    } catch (err) {
      setError(parseApiError(err));
    } finally {
      setIsRefreshing(false);
    }
  }, [currentDataset]);

  // Toggle single column expansion
  const toggleColumnExpand = (colName: string) => {
    setExpandedColumns((prev) => {
      const next = new Set(prev);
      if (next.has(colName)) {
        next.delete(colName);
      } else {
        next.add(colName);
      }
      return next;
    });
  };

  // Expand / Collapse all
  const toggleAllColumns = (expand: boolean) => {
    if (expand && profile) {
      setExpandedColumns(new Set(profile.columns.map((c) => c.name)));
    } else {
      setExpandedColumns(new Set());
    }
  };

  // Filter columns based on search and type pill
  const filteredColumns = useMemo(() => {
    if (!profile) return [];
    return profile.columns.filter((col) => {
      const matchesSearch = col.name.toLowerCase().includes(searchQuery.toLowerCase());
      if (!matchesSearch) return false;

      if (typeFilter === 'all') return true;
      if (typeFilter === 'numeric') return col.semantic_type === 'numeric' || col.semantic_type === 'id';
      if (typeFilter === 'categorical') return col.semantic_type === 'categorical' || col.semantic_type === 'text';
      if (typeFilter === 'datetime') return col.semantic_type === 'datetime';
      if (typeFilter === 'boolean') return col.semantic_type === 'boolean';
      if (typeFilter === 'warnings') return col.warnings.length > 0;
      return true;
    });
  }, [profile, searchQuery, typeFilter]);

  // If initial datasets are loading
  if (isLoadingDatasets && !profile) {
    return (
      <div className="py-16">
        <StateLoading
          title="Loading Workspace Datasets"
          subtitle="Retrieving dataset registry from local session storage..."
        />
      </div>
    );
  }

  // If no datasets exist
  if (!currentDataset && datasets.length === 0) {
    return (
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pb-2 border-b border-slate-200">
          <div>
            <h1 className="text-2xl font-bold text-slate-900 tracking-tight">
              Automated Data Profiling & EDA
            </h1>
            <p className="text-sm text-slate-500 mt-1">
              Descriptive statistics, data completeness, and distribution analysis.
            </p>
          </div>
          <Badge variant="indigo" size="md">
            Phase 3 Ready
          </Badge>
        </div>

        <Card title="Dataset Ingestion Required">
          <StateEmpty
            icon={<FileSpreadsheet className="w-8 h-8 text-indigo-500" />}
            title="No Datasets Available for Profiling"
            description="To generate comprehensive statistical profiles, distribution histograms, and data health scores, please upload a CSV or Excel dataset first."
            actionLabel="Go to Dataset Management"
            onAction={() => navigate('/datasets')}
          />
        </Card>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header & Controls */}
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4 pb-4 border-b border-slate-200">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-bold text-slate-900 tracking-tight">
              Data Profiling & Exploratory Analysis
            </h1>
            <Badge variant="indigo" size="md">
              Phase 3 Live
            </Badge>
          </div>
          <p className="text-sm text-slate-500 mt-1">
            Instant statistical distributions, missingness profiling, and data-quality inspection.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {currentDataset && (
            <Button
              variant="secondary"
              size="sm"
              icon={
                <RefreshCw
                  className={`w-3.5 h-3.5 ${isRefreshing ? 'animate-spin text-indigo-600' : ''}`}
                />
              }
              isLoading={isRefreshing}
              onClick={handleRefresh}
              title="Force recalculation of profile statistics"
            >
              Recompute Profile
            </Button>
          )}

          <Button
            variant="ghost"
            size="sm"
            icon={<ExternalLink className="w-3.5 h-3.5" />}
            onClick={() => navigate('/datasets')}
          >
            Explore Data Table
          </Button>
        </div>
      </div>

      {/* Multi-dataset selector pills if more than 1 dataset uploaded */}
      {datasets.length > 1 && (
        <div className="flex items-center gap-2 overflow-x-auto pb-1">
          <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider shrink-0 mr-1">
            Active Dataset:
          </span>
          {datasets.map((d) => {
            const isSelected = activeDataset?.id === d.id;
            return (
              <button
                key={d.id}
                onClick={() => setActiveDataset(d)}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-all duration-150 flex items-center gap-2 shrink-0 ${
                  isSelected
                    ? 'bg-indigo-600 text-white shadow-xs'
                    : 'bg-white text-slate-600 border border-slate-200 hover:bg-slate-50'
                }`}
              >
                <Database className="w-3.5 h-3.5" />
                <span className="truncate max-w-[140px]">{d.name}</span>
                <span className="opacity-75 font-mono text-[10px]">
                  ({d.row_count.toLocaleString()} rows)
                </span>
              </button>
            );
          })}
        </div>
      )}

      {/* Loading state */}
      {isLoading && !profile && (
        <div className="py-16">
          <StateLoading
            title="Computing Statistical Profile..."
            subtitle="Reading Parquet store, calculating five-number summaries, outlier detection, and distribution histogram bins..."
          />
        </div>
      )}

      {/* Error state */}
      {error && !isLoading && (
        <StateError
          title={error.code}
          message={error.message}
          onRetry={handleRefresh}
        />
      )}

      {/* Profile Overview and Content */}
      {profile && !isLoading && (
        <>
          {/* Health Score & Overview Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
            {/* Health Score Card */}
            <div className="p-4 rounded-xl border border-slate-200 bg-white shadow-xs flex items-center gap-4">
              <div
                className={`w-14 h-14 rounded-2xl flex items-center justify-center font-bold text-xl shrink-0 ${
                  profile.health_score >= 85
                    ? 'bg-emerald-50 text-emerald-600 border border-emerald-200'
                    : profile.health_score >= 60
                    ? 'bg-amber-50 text-amber-600 border border-amber-200'
                    : 'bg-red-50 text-red-600 border border-red-200'
                }`}
              >
                {profile.health_score}%
              </div>
              <div className="space-y-0.5">
                <span className="text-xs font-medium text-slate-500 uppercase tracking-wider">
                  Health Score
                </span>
                <div className="text-sm font-bold text-slate-900">
                  {profile.health_score >= 85
                    ? 'High Quality'
                    : profile.health_score >= 60
                    ? 'Moderate Quality'
                    : 'Action Needed'}
                </div>
                <div className="text-[11px] text-slate-500">
                  {profile.warnings.length === 0 ? 'No critical flaws' : `${profile.warnings.length} warning(s)`}
                </div>
              </div>
            </div>

            {/* Total Records */}
            <div className="p-4 rounded-xl border border-slate-200 bg-white shadow-xs space-y-1">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-500 uppercase tracking-wider">
                  Dimensions
                </span>
                <Layers className="w-4 h-4 text-indigo-500" />
              </div>
              <div className="text-xl font-bold text-slate-900">
                {profile.row_count.toLocaleString()}
                <span className="text-xs font-normal text-slate-500 ml-1.5">
                  × {profile.column_count} cols
                </span>
              </div>
              <div className="text-[11px] text-slate-500">
                {profile.total_cells.toLocaleString()} total data cells
              </div>
            </div>

            {/* Missing Values & Completeness */}
            <div className="p-4 rounded-xl border border-slate-200 bg-white shadow-xs space-y-1">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-500 uppercase tracking-wider">
                  Completeness
                </span>
                {profile.completeness_percentage >= 95 ? (
                  <CheckCircle2 className="w-4 h-4 text-emerald-500" />
                ) : (
                  <AlertCircle className="w-4 h-4 text-amber-500" />
                )}
              </div>
              <div className="text-xl font-bold text-slate-900">
                {profile.completeness_percentage}%
              </div>
              <div className="text-[11px] text-slate-500">
                {profile.total_missing_cells === 0
                  ? 'Zero missing values'
                  : `${profile.total_missing_cells.toLocaleString()} empty cells`}
              </div>
            </div>

            {/* Duplicates */}
            <div className="p-4 rounded-xl border border-slate-200 bg-white shadow-xs space-y-1">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-500 uppercase tracking-wider">
                  Duplicate Rows
                </span>
                <TrendingUp className="w-4 h-4 text-slate-400" />
              </div>
              <div className="text-xl font-bold text-slate-900">
                {profile.duplicate_rows_count.toLocaleString()}
                <span className="text-xs font-normal text-slate-500 ml-1.5">
                  ({profile.duplicate_rows_percentage}%)
                </span>
              </div>
              <div className="text-[11px] text-slate-500">
                {profile.duplicate_rows_count === 0 ? 'All rows are unique' : 'Redundant records'}
              </div>
            </div>

            {/* Memory & Storage */}
            <div className="p-4 rounded-xl border border-slate-200 bg-white shadow-xs space-y-1">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-500 uppercase tracking-wider">
                  Memory Footprint
                </span>
                <HardDrive className="w-4 h-4 text-slate-400" />
              </div>
              <div className="text-xl font-bold text-slate-900">
                {profile.memory_footprint_human}
              </div>
              <div className="text-[11px] text-slate-500">
                Parquet: {(profile.file_size_bytes / 1024).toFixed(1)} KB on disk
              </div>
            </div>
          </div>

          {/* Quality Alerts Banner */}
          <QualityAlertsBanner warnings={profile.warnings} />

          {/* Column Profiles Table Section */}
          <Card
            title={`Column Schema & Distributions (${profile.columns.length})`}
            subtitle="Click any column row to inspect detailed five-number summary, outliers, or category frequencies"
            action={
              <div className="flex items-center gap-2">
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => toggleAllColumns(true)}
                  className="text-xs"
                >
                  Expand All
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => toggleAllColumns(false)}
                  className="text-xs"
                >
                  Collapse All
                </Button>
              </div>
            }
          >
            {/* Search & Filter Toolbar */}
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 pb-4 border-b border-slate-100">
              {/* Search */}
              <div className="relative flex-1 max-w-sm">
                <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                <input
                  type="text"
                  placeholder="Filter columns by name..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="w-full pl-9 pr-3 py-1.5 text-xs bg-slate-50/80 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:bg-white transition-all"
                />
              </div>

              {/* Type Filter Pills */}
              <div className="flex flex-wrap items-center gap-1.5">
                {[
                  { id: 'all', label: 'All Columns' },
                  { id: 'numeric', label: 'Numeric' },
                  { id: 'categorical', label: 'Categorical' },
                  { id: 'datetime', label: 'Datetime' },
                  { id: 'boolean', label: 'Boolean' },
                  { id: 'warnings', label: 'With Warnings' },
                ].map((tab) => (
                  <button
                    key={tab.id}
                    onClick={() => setTypeFilter(tab.id)}
                    className={`px-2.5 py-1 text-xs rounded-md font-medium transition-colors ${
                      typeFilter === tab.id
                        ? 'bg-slate-900 text-white shadow-xs'
                        : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                    }`}
                  >
                    {tab.label}
                  </button>
                ))}
              </div>
            </div>

            {/* Table */}
            {filteredColumns.length === 0 ? (
              <div className="py-12">
                <StateEmpty
                  icon={<Search className="w-6 h-6 text-slate-400" />}
                  title="No Matching Columns"
                  description="No columns found matching your search filter. Clear filters to view all attributes."
                  actionLabel="Clear Filter"
                  onAction={() => {
                    setSearchQuery('');
                    setTypeFilter('all');
                  }}
                />
              </div>
            ) : (
              <div className="overflow-x-auto -mx-6">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="border-b border-slate-200 bg-slate-50/60 text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
                      <th className="py-3 pl-6 pr-2 w-8"></th>
                      <th className="py-3 px-3">Column Name</th>
                      <th className="py-3 px-3">Classification</th>
                      <th className="py-3 px-3">Valid Values</th>
                      <th className="py-3 px-3">Missing Rate</th>
                      <th className="py-3 px-3">Distinct Values</th>
                      <th className="py-3 px-3">Quick Metric Snapshot</th>
                      <th className="py-3 pr-6 pl-3 text-right">Quality</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 text-xs">
                    {filteredColumns.map((col) => {
                      const isExpanded = expandedColumns.has(col.name);
                      return (
                        <React.Fragment key={col.name}>
                          <tr
                            onClick={() => toggleColumnExpand(col.name)}
                            className={`hover:bg-slate-50/80 cursor-pointer transition-colors ${
                              isExpanded ? 'bg-indigo-50/30' : ''
                            }`}
                          >
                            {/* Expand toggle */}
                            <td className="py-3.5 pl-6 pr-2 text-slate-400">
                              {isExpanded ? (
                                <ChevronDown className="w-4 h-4 text-indigo-600" />
                              ) : (
                                <ChevronRight className="w-4 h-4 hover:text-slate-600" />
                              )}
                            </td>

                            {/* Column Name */}
                            <td className="py-3.5 px-3">
                              <div className="font-semibold text-slate-900 flex items-center gap-1.5">
                                <span>{col.name}</span>
                                {col.is_heuristic && (
                                  <span
                                    title="Semantic classification derived via content heuristics"
                                    className="text-[10px] text-amber-600 font-mono bg-amber-50 px-1 rounded border border-amber-200"
                                  >
                                    heuristic
                                  </span>
                                )}
                              </div>
                              <span className="text-[10px] text-slate-400 font-mono">
                                {col.inferred_type}
                              </span>
                            </td>

                            {/* Classification */}
                            <td className="py-3.5 px-3">
                              <TypeBadge type={col.semantic_type} />
                            </td>

                            {/* Non-Null Count */}
                            <td className="py-3.5 px-3 font-mono text-slate-700">
                              {col.non_null_count.toLocaleString()}{' '}
                              <span className="text-[11px] text-slate-400">
                                / {col.row_count.toLocaleString()}
                              </span>
                            </td>

                            {/* Missing Rate */}
                            <td className="py-3.5 px-3">
                              <div className="flex items-center gap-2">
                                <div className="w-16 bg-slate-100 h-1.5 rounded-full overflow-hidden shrink-0">
                                  <div
                                    className={`h-full rounded-full ${
                                      col.null_percentage === 0
                                        ? 'bg-emerald-500'
                                        : col.null_percentage > 20
                                        ? 'bg-red-500'
                                        : 'bg-amber-500'
                                    }`}
                                    style={{ width: `${Math.min(100, col.null_percentage)}%` }}
                                  />
                                </div>
                                <span
                                  className={`font-mono text-[11px] ${
                                    col.null_percentage > 0 ? 'text-amber-600 font-medium' : 'text-slate-500'
                                  }`}
                                >
                                  {col.null_percentage}%
                                </span>
                              </div>
                            </td>

                            {/* Distinct Count */}
                            <td className="py-3.5 px-3">
                              <div className="font-mono text-slate-800">
                                {col.distinct_count.toLocaleString()}
                              </div>
                              <div className="text-[10px] text-slate-400">
                                {(col.unique_ratio * 100).toFixed(1)}% unique
                              </div>
                            </td>

                            {/* Metric Snapshot */}
                            <td className="py-3.5 px-3 text-slate-600 max-w-xs truncate">
                              <MetricSnapshot col={col} />
                            </td>

                            {/* Quality Flags */}
                            <td className="py-3.5 pr-6 pl-3 text-right">
                              {col.warnings.length === 0 ? (
                                <Badge variant="success" size="sm">
                                  Valid
                                </Badge>
                              ) : (
                                <Badge
                                  variant={
                                    col.warnings.some((w) => w.level === 'critical')
                                      ? 'error'
                                      : 'warning'
                                  }
                                  size="sm"
                                >
                                  {col.warnings.length} warning{col.warnings.length > 1 ? 's' : ''}
                                </Badge>
                              )}
                            </td>
                          </tr>

                          {/* Expanded Detail Drawer */}
                          {isExpanded && (
                            <tr>
                              <td colSpan={8} className="p-0 border-b border-slate-200">
                                <div className="p-4 bg-slate-50/50">
                                  <ColumnProfileDetail column={col} />
                                </div>
                              </td>
                            </tr>
                          )}
                        </React.Fragment>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </>
      )}
    </div>
  );
};

const TypeBadge: React.FC<{ type: string }> = ({ type }) => {
  switch (type) {
    case 'numeric':
      return <Badge variant="indigo" size="sm">numeric</Badge>;
    case 'id':
      return <Badge variant="neutral" size="sm">key / id</Badge>;
    case 'categorical':
      return <Badge variant="info" size="sm">categorical</Badge>;
    case 'datetime':
      return <Badge variant="warning" size="sm">datetime</Badge>;
    case 'boolean':
      return <Badge variant="success" size="sm">boolean</Badge>;
    case 'text':
      return <Badge variant="neutral" size="sm">text</Badge>;
    default:
      return <Badge variant="neutral" size="sm">{type}</Badge>;
  }
};

const MetricSnapshot: React.FC<{ col: ColumnProfile }> = ({ col }) => {
  if (col.numeric_stats) {
    const { mean, median, min, max } = col.numeric_stats;
    return (
      <span className="font-mono text-[11px] text-slate-700">
        μ: {mean !== null && mean !== undefined ? mean : '—'} | M: {median !== null && median !== undefined ? median : '—'} [
        {min} → {max}]
      </span>
    );
  }

  if (col.categorical_stats && col.categorical_stats.top_values.length > 0) {
    const top = col.categorical_stats.top_values[0];
    return (
      <span className="text-[11px] text-slate-700">
        Top: <strong className="font-medium text-slate-900">"{top.value}"</strong> ({top.percentage}%)
      </span>
    );
  }

  if (col.datetime_stats) {
    const { min_date, max_date } = col.datetime_stats;
    return (
      <span className="font-mono text-[11px] text-slate-700">
        {min_date ? min_date.split('T')[0] : '—'} → {max_date ? max_date.split('T')[0] : '—'}
      </span>
    );
  }

  return <span className="text-slate-400">—</span>;
};
