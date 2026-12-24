import React, { useState, useEffect, useCallback, useMemo, useRef } from 'react';
import { useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { useDatasetContext } from '../context/useDatasetContext';
import { Card } from '../components/common/Card';
import { Badge } from '../components/common/Badge';
import { Button } from '../components/common/Button';
import { StateEmpty } from '../components/common/StateEmpty';
import { DashboardGrid } from '../components/dashboard/DashboardGrid';
import { DashboardFilterBar } from '../components/dashboard/DashboardFilterBar';
import { ChartboardDrawer } from '../components/dashboard/ChartboardDrawer';
import { api, parseApiError } from '../services/api';
import type {
  DashboardConfig,
  DashboardFilterOptionsResponse,
  FilterDefinition,
  DashboardShareResponse,
} from '../types/api';
import {
  Database,
  BarChart2,
  PieChart,
  MessageSquare,
  TrendingUp,
  FileText,
  Server,
  ShieldCheck,
  HardDrive,
  Cpu,
  ArrowRight,
  Sparkles,
  RotateCw,
  LayoutDashboard,
  AlertTriangle,
  FilterX,
  Share2,
  Check,
  Copy,
  Edit2,
  X,
} from 'lucide-react';

export const DashboardPage: React.FC = () => {
  const navigate = useNavigate();
  const { idOrSlug } = useParams<{ idOrSlug?: string }>();
  const [searchParams, setSearchParams] = useSearchParams();

  const {
    isBackendOnline,
    backendHealth,
    activeDataset,
    setActiveDataset,
    datasets,
    activeDataVersion,
    datasetQualityScore,
  } = useDatasetContext();

  const [dashboard, setDashboard] = useState<DashboardConfig | null>(null);
  const [sessionDashboards, setSessionDashboards] = useState<DashboardConfig[]>([]);
  const [isLoadingDashboard, setIsLoadingDashboard] = useState<boolean>(false);
  const [isGenerating, setIsGenerating] = useState<boolean>(false);
  const [dashboardError, setDashboardError] = useState<string | null>(null);
  const [notFound, setNotFound] = useState<boolean>(false);

  // Phase D/E: Cross-filtering & Chartboard Drawer
  const [isChartboardOpen, setIsChartboardOpen] = useState<boolean>(false);
  const [filterOptions, setFilterOptions] = useState<DashboardFilterOptionsResponse | null>(null);
  const [activeFilters, setActiveFilters] = useState<FilterDefinition[]>([]);
  const [totalRows, setTotalRows] = useState<number>(0);
  const [filteredRows, setFilteredRows] = useState<number>(0);
  const [isFiltering, setIsFiltering] = useState<boolean>(false);

  // Phase E: Renaming & Sharing modal states
  const [isRenaming, setIsRenaming] = useState<boolean>(false);
  const [renameValue, setRenameValue] = useState<string>('');
  const [isShareModalOpen, setIsShareModalOpen] = useState<boolean>(false);
  const [shareData, setShareData] = useState<DashboardShareResponse | null>(null);
  const [isSharingLoading, setIsSharingLoading] = useState<boolean>(false);
  const [copiedLink, setCopiedLink] = useState<boolean>(false);
  const isHydratingFilters = useRef(false);

  // Fetch list of session dashboards
  const refreshDashboardsList = useCallback(() => {
    api.listDashboards()
      .then((res) => setSessionDashboards(res.dashboards))
      .catch(() => {});
  }, []);

  useEffect(() => {
    refreshDashboardsList();
  }, [refreshDashboardsList]);

  // Load dashboard based on route parameter (:idOrSlug) or active dataset fallback
  useEffect(() => {
    let isMounted = true;
    queueMicrotask(() => {
      if (isMounted) {
        setNotFound(false);
        setDashboardError(null);
      }
    });

    if (idOrSlug) {
      // Direct load via clean slug or ID
      queueMicrotask(() => {
        if (isMounted) setIsLoadingDashboard(true);
      });
      api.getDashboard(idOrSlug)
        .then(async (dash) => {
          if (!isMounted) return;
          setDashboard(dash);
          setRenameValue(dash.title);
          // Set active dataset in context if matched
          const dsMatch = datasets.find((d) => d.id === dash.dataset_id);
          if (dsMatch && activeDataset?.id !== dsMatch.id) {
            setActiveDataset(dsMatch);
          }

          // Fetch filter options
          try {
            const opts = await api.getDashboardFilterOptions(dash.id);
            if (isMounted) setFilterOptions(opts);
          } catch {
            // Ignore filter options failure
          }

          // Update URL to clean slug if loaded by ID and slug exists
          if (dash.slug && idOrSlug !== dash.slug) {
            navigate(`/dashboards/${dash.slug}`, { replace: true });
          }
        })
        .catch((err) => {
          if (!isMounted) return;
          if (err.response?.status === 404) {
            setNotFound(true);
          } else {
            const parsed = parseApiError(err);
            setDashboardError(parsed.message);
          }
          setDashboard(null);
        })
        .finally(() => {
          if (isMounted) setIsLoadingDashboard(false);
        });
      return;
    }

    // Default route (no slug in URL): match dashboard for active dataset
    if (!activeDataset) {
      queueMicrotask(() => {
        if (isMounted) {
          setDashboard(null);
          setFilterOptions(null);
        }
      });
      return;
    }

    queueMicrotask(() => {
      if (isMounted) setIsLoadingDashboard(true);
    });
    api.listDashboards()
      .then(async (res) => {
        if (!isMounted) return;
        setSessionDashboards(res.dashboards);
        const match = res.dashboards.find((d) => d.dataset_id === activeDataset.id);
        if (match) {
          const fullDash = await api.getDashboard(match.id);
          if (!isMounted) return;
          setDashboard(fullDash);
          setRenameValue(fullDash.title);
          setTotalRows(activeDataset.row_count);
          setFilteredRows(activeDataset.row_count);

          api.getDashboardFilterOptions(match.id).then((opts) => {
            if (isMounted) setFilterOptions(opts);
          }).catch(() => {});

          // Navigate cleanly to dashboard slug
          if (fullDash.slug) {
            navigate(`/dashboards/${fullDash.slug}`, { replace: true });
          }
        } else {
          setDashboard(null);
          setFilterOptions(null);
        }
      })
      .catch((err) => {
        if (!isMounted) return;
        const parsed = parseApiError(err);
        setDashboardError(parsed.message);
      })
      .finally(() => {
        if (isMounted) setIsLoadingDashboard(false);
      });

    return () => {
      isMounted = false;
    };
  }, [idOrSlug, activeDataset, datasets, setActiveDataset, navigate]);

  // Synchronize URL search params to active filters on initial load / change
  useEffect(() => {
    if (!filterOptions || isHydratingFilters.current) return;

    const validatedFilters: FilterDefinition[] = [];
    const validCols = new Set([
      ...filterOptions.category_filters.map((c) => c.column),
      ...filterOptions.numeric_filters.map((n) => n.column),
      ...filterOptions.date_filters.map((d) => d.column),
    ]);

    searchParams.forEach((value, key) => {
      if (validCols.has(key)) {
        // Safe validation: strip dangerous characters
        const sanitizedVal = value.replace(/[^\w\s.,-]/g, '').trim();
        if (sanitizedVal) {
          if (sanitizedVal.includes(',')) {
            const vals = sanitizedVal.split(',').map((v) => v.trim()).filter(Boolean);
            validatedFilters.push({ column: key, operator: 'in', value: vals });
          } else {
            validatedFilters.push({ column: key, operator: 'equals', value: sanitizedVal });
          }
        }
      }
    });

    if (validatedFilters.length > 0) {
      isHydratingFilters.current = true;
      queueMicrotask(() => {
        setActiveFilters(validatedFilters);
      });
      if (dashboard) {
        api.renderDashboardData(dashboard.id, validatedFilters)
          .then((renderRes) => {
            setTotalRows(renderRes.total_rows);
            setFilteredRows(renderRes.filtered_rows);
            setDashboard((prev) => {
              if (!prev) return null;
              return {
                ...prev,
                kpis: renderRes.kpis,
                charts: prev.charts.map((c) => ({
                  ...c,
                  chart_data: (renderRes.charts[c.id] as Record<string, unknown>) || c.chart_data,
                })),
                global_filters: validatedFilters,
              };
            });
          })
          .catch(() => {})
          .finally(() => {
            isHydratingFilters.current = false;
          });
      } else {
        isHydratingFilters.current = false;
      }
    }
  }, [filterOptions, searchParams, dashboard]);

  // Execute batch DuckDB render when filters change & update URL query string
  const handleFilterChange = useCallback(
    async (nextFilters: FilterDefinition[]) => {
      if (!dashboard) return;
      setActiveFilters(nextFilters);
      setIsFiltering(true);

      // Reflect in safe URL search params
      const newParams = new URLSearchParams();
      nextFilters.forEach((f) => {
        if (Array.isArray(f.value)) {
          newParams.set(f.column, f.value.join(','));
        } else if (f.value !== null && f.value !== undefined) {
          newParams.set(f.column, String(f.value));
        }
      });
      setSearchParams(newParams, { replace: true });

      try {
        const renderRes = await api.renderDashboardData(dashboard.id, nextFilters);
        setTotalRows(renderRes.total_rows);
        setFilteredRows(renderRes.filtered_rows);

        setDashboard((prev) => {
          if (!prev) return null;
          return {
            ...prev,
            kpis: renderRes.kpis,
            charts: prev.charts.map((c) => {
              const freshData = renderRes.charts[c.id];
              return {
                ...c,
                chart_data: (freshData as Record<string, unknown>) || c.chart_data,
              };
            }),
            global_filters: nextFilters,
          };
        });
      } catch (err) {
        const formatted = parseApiError(err);
        setDashboardError(formatted.message);
      } finally {
        setIsFiltering(false);
      }
    },
    [dashboard, setSearchParams]
  );

  // Handle chart click interaction
  const handleChartClick = (column: string, value: string) => {
    const existing = activeFilters.find((f) => f.column === column && f.operator === 'in');
    let nextFilters: FilterDefinition[];

    if (!existing) {
      nextFilters = [
        ...activeFilters,
        { column, operator: 'in', value: [value], source_chart_id: null },
      ];
    } else {
      const vals: string[] = Array.isArray(existing.value)
        ? existing.value
        : [String(existing.value)];
      if (vals.includes(value)) {
        const rem = vals.filter((v) => v !== value);
        if (rem.length === 0) {
          nextFilters = activeFilters.filter(
            (f) => !(f.column === column && f.operator === 'in')
          );
        } else {
          nextFilters = activeFilters.map((f) =>
            f.column === column && f.operator === 'in' ? { ...f, value: rem } : f
          );
        }
      } else {
        nextFilters = activeFilters.map((f) =>
          f.column === column && f.operator === 'in'
            ? { ...f, value: [...vals, value] }
            : f
        );
      }
    }
    handleFilterChange(nextFilters);
  };

  const handleClearFilters = () => {
    handleFilterChange([]);
  };

  // Generate analytical dashboard
  const handleGenerateDashboard = async () => {
    if (!activeDataset) return;
    setIsGenerating(true);
    setDashboardError(null);
    try {
      const newDash = await api.generateDashboard(
        activeDataset.id,
        `${activeDataset.name} Dashboard`,
        activeDataVersion === 'cleaned'
      );
      setDashboard(newDash);
      setRenameValue(newDash.title);
      setActiveFilters([]);
      setTotalRows(activeDataset.row_count);
      setFilteredRows(activeDataset.row_count);
      refreshDashboardsList();

      api.getDashboardFilterOptions(newDash.id).then((opts) => setFilterOptions(opts)).catch(() => {});

      if (newDash.slug) {
        navigate(`/dashboards/${newDash.slug}`, { replace: true });
      }
    } catch (err) {
      const formatted = parseApiError(err);
      setDashboardError(formatted.message);
    } finally {
      setIsGenerating(false);
    }
  };

  // Rename dashboard and sync URL slug
  const handleRenameSubmit = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!dashboard || !renameValue.trim() || renameValue === dashboard.title) {
      setIsRenaming(false);
      return;
    }

    try {
      const updated = await api.updateDashboard(dashboard.id, { title: renameValue.trim() });
      setDashboard(updated);
      setIsRenaming(false);
      refreshDashboardsList();
      if (updated.slug) {
        navigate(`/dashboards/${updated.slug}`, { replace: true });
      }
    } catch (err) {
      const formatted = parseApiError(err);
      setDashboardError(formatted.message);
    }
  };

  // Open sharing modal and fetch active token
  const handleOpenShare = async () => {
    if (!dashboard) return;
    setIsShareModalOpen(true);
    setIsSharingLoading(true);
    setCopiedLink(false);
    try {
      const res = await api.shareDashboard(dashboard.id);
      setShareData(res);
    } catch (err) {
      const formatted = parseApiError(err);
      setDashboardError(formatted.message);
    } finally {
      setIsSharingLoading(false);
    }
  };

  // Revoke sharing
  const handleRevokeShare = async () => {
    if (!dashboard) return;
    setIsSharingLoading(true);
    try {
      await api.revokeDashboardShare(dashboard.id);
      setShareData(null);
      setDashboard((prev) => (prev ? { ...prev, is_shared: false, share_token: null } : null));
    } catch (err) {
      const formatted = parseApiError(err);
      setDashboardError(formatted.message);
    } finally {
      setIsSharingLoading(false);
    }
  };

  // Copy share URL
  const shareFullUrl = useMemo(() => {
    if (!shareData?.share_token) return '';
    return `${window.location.origin}/d/shared/${shareData.share_token}`;
  }, [shareData]);

  const handleCopyShareLink = () => {
    if (!shareFullUrl) return;
    navigator.clipboard.writeText(shareFullUrl).then(() => {
      setCopiedLink(true);
      setTimeout(() => setCopiedLink(false), 2500);
    });
  };

  const phaseCards = [
    {
      title: 'Dataset Ingestion & Storage',
      phase: 'Phase 2',
      status: 'Operational',
      desc: 'Drag-and-drop CSV and Excel uploads up to 50MB, high-performance Apache Parquet conversion, and row preview.',
      icon: <Database className="w-5 h-5 text-indigo-600" />,
      path: '/datasets',
    },
    {
      title: 'Safe Automatic Data Cleaning',
      phase: 'Phase B',
      status: 'Operational',
      desc: 'Data-quality score, whitespace trimming, blank normalization, deduplication, casing standardization, and candidate outlier review.',
      icon: <Sparkles className="w-5 h-5 text-emerald-600" />,
      path: '/datasets',
    },
    {
      title: 'Automated Profiling & EDA',
      phase: 'Phase 3',
      status: 'Operational',
      desc: 'Completeness scores, duplicate detection, numerical distributions (mean, median, IQR), and categorical frequencies.',
      icon: <BarChart2 className="w-5 h-5 text-indigo-600" />,
      path: '/profiling',
    },
    {
      title: 'Interactive Visualizations',
      phase: 'Phase 4',
      status: 'Operational',
      desc: 'Plotly.js charting engine with smart type recommendations (scatter, bar, line, box plot, histogram, heatmap).',
      icon: <PieChart className="w-5 h-5 text-indigo-600" />,
      path: '/visualizations',
    },
    {
      title: 'Natural Language Querying (NLQ)',
      phase: 'Phase 5',
      status: 'Operational',
      desc: 'DuckDB-powered analytical SQL sandbox with privacy-preserving prompt engine and offline deterministic fallback.',
      icon: <MessageSquare className="w-5 h-5 text-indigo-600" />,
      path: '/query',
    },
    {
      title: 'Statistical Trends & Forecasting',
      phase: 'Phase 6',
      status: 'Operational',
      desc: 'Pearson/Spearman correlation matrices, OLS trend slopes, outlier detection, and time-series forward projections.',
      icon: <TrendingUp className="w-5 h-5 text-indigo-600" />,
      path: '/analysis',
    },
    {
      title: 'Executive Reports & Exports',
      phase: 'Phase 7',
      status: 'Operational',
      desc: 'Print-ready executive summary reports in Markdown, PDF, and high-resolution chart downloads.',
      icon: <FileText className="w-5 h-5 text-indigo-600" />,
      path: '/reports',
    },
  ];

  return (
    <div className="space-y-6">
      {/* Workspace Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pb-2 border-b border-slate-200">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight">
            Analytics Workspace
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Enterprise-grade autonomous data analysis, clean URL dashboarding, and query engine.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Badge variant={isBackendOnline ? 'success' : 'error'} size="md">
            {isBackendOnline ? 'FastAPI Engine Active' : 'Backend Offline'}
          </Badge>
          <Button
            variant="primary"
            size="md"
            icon={<Database className="w-4 h-4" />}
            onClick={() => navigate('/datasets')}
          >
            Manage Datasets
          </Button>
        </div>
      </div>

      {dashboardError && (
        <div className="p-4 bg-rose-50 border border-rose-200 rounded-xl text-sm text-rose-700 flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <span>{dashboardError}</span>
        </div>
      )}

      {/* Not Found Screen if explicit slug/ID was requested but not found */}
      {notFound ? (
        <Card className="p-12 text-center bg-white border border-slate-200 rounded-2xl shadow-xs">
          <div className="w-14 h-14 rounded-2xl bg-amber-500/10 border border-amber-500/20 text-amber-600 flex items-center justify-center mx-auto mb-4">
            <LayoutDashboard className="w-7 h-7" />
          </div>
          <h2 className="text-xl font-bold text-slate-900 mb-2">Dashboard Not Found</h2>
          <p className="text-sm text-slate-500 max-w-md mx-auto mb-6">
            The dashboard route <code className="bg-slate-100 px-1.5 py-0.5 rounded text-indigo-600 font-mono text-xs">/dashboards/{idOrSlug}</code> does not exist or may have been deleted.
          </p>
          <div className="flex justify-center gap-3">
            <Button variant="secondary" onClick={() => navigate('/dashboards')}>
              View Available Dashboards
            </Button>
            {activeDataset && (
              <Button variant="primary" onClick={handleGenerateDashboard}>
                Generate New Dashboard
              </Button>
            )}
          </div>
        </Card>
      ) : isLoadingDashboard ? (
        /* Loading Skeleton */
        <div className="p-8 bg-white rounded-xl border border-slate-200 shadow-sm space-y-6">
          <div className="flex items-center justify-between">
            <div className="space-y-2">
              <div className="h-6 w-56 bg-slate-200 animate-pulse rounded" />
              <div className="h-4 w-80 bg-slate-100 animate-pulse rounded" />
            </div>
            <div className="flex gap-2">
              <div className="h-9 w-24 bg-slate-200 animate-pulse rounded-lg" />
              <div className="h-9 w-32 bg-slate-200 animate-pulse rounded-lg" />
            </div>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
            {[1, 2, 3, 4].map((i) => (
              <div key={i} className="h-24 bg-slate-100 animate-pulse rounded-xl" />
            ))}
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="h-72 bg-slate-100 animate-pulse rounded-xl" />
            <div className="h-72 bg-slate-100 animate-pulse rounded-xl" />
          </div>
        </div>
      ) : dashboard ? (
        <div className="space-y-4">
          {/* Dashboard Header Bar with Rename, Switcher, and Share Actions */}
          <div className="p-5 bg-white rounded-xl border border-slate-200 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4">
            <div className="space-y-1">
              <div className="flex items-center gap-2.5 flex-wrap">
                <LayoutDashboard className="w-5 h-5 text-indigo-600" />

                {isRenaming ? (
                  <form onSubmit={handleRenameSubmit} className="flex items-center gap-2">
                    <input
                      type="text"
                      value={renameValue}
                      onChange={(e) => setRenameValue(e.target.value)}
                      className="px-2.5 py-1 text-base font-bold text-slate-900 border border-indigo-400 rounded-lg focus:outline-hidden focus:ring-2 focus:ring-indigo-500/20"
                      autoFocus
                    />
                    <Button variant="primary" size="sm" type="submit">
                      Save
                    </Button>
                    <button
                      type="button"
                      onClick={() => {
                        setIsRenaming(false);
                        setRenameValue(dashboard.title);
                      }}
                      className="text-slate-400 hover:text-slate-600 p-1"
                    >
                      <X className="w-4 h-4" />
                    </button>
                  </form>
                ) : (
                  <div className="flex items-center gap-2 group">
                    <h2 className="text-lg font-bold text-slate-900 tracking-tight">
                      {dashboard.title}
                    </h2>
                    <button
                      onClick={() => setIsRenaming(true)}
                      className="text-slate-400 hover:text-indigo-600 p-1 rounded opacity-0 group-hover:opacity-100 transition-opacity"
                      title="Rename Dashboard"
                    >
                      <Edit2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                )}

                {/* Dashboard Switcher Pill if multiple dashboards exist */}
                {sessionDashboards.length > 1 && (
                  <div className="relative inline-block text-left">
                    <select
                      value={dashboard.slug || dashboard.id}
                      onChange={(e) => navigate(`/dashboards/${e.target.value}`)}
                      aria-label="Switch dashboard"
                      className="text-xs bg-slate-50 border border-slate-200 text-slate-600 rounded-lg px-2 py-1 pr-6 cursor-pointer hover:bg-slate-100 transition-colors"
                    >
                      {sessionDashboards.map((d) => (
                        <option key={d.id} value={d.slug || d.id}>
                          {d.title}
                        </option>
                      ))}
                    </select>
                  </div>
                )}

                {activeDataVersion === 'cleaned' ? (
                  <Badge variant="success" size="sm" className="flex items-center gap-1">
                    <Sparkles className="w-3 h-3 text-emerald-600" />
                    Cleaned Data
                  </Badge>
                ) : (
                  <Badge variant="neutral" size="sm">
                    Raw Data
                  </Badge>
                )}

                {datasetQualityScore !== null && (
                  <Badge
                    variant={
                      datasetQualityScore >= 85
                        ? 'success'
                        : datasetQualityScore >= 60
                        ? 'warning'
                        : 'error'
                    }
                    size="sm"
                  >
                    Quality: {datasetQualityScore}%
                  </Badge>
                )}

                {dashboard.is_shared && (
                  <Badge variant="indigo" size="sm" className="flex items-center gap-1">
                    <Share2 className="w-3 h-3 text-indigo-600" />
                    Publicly Shared
                  </Badge>
                )}
              </div>

              <p className="text-xs text-slate-500">
                URL route:{' '}
                <code className="text-indigo-600 bg-indigo-50/70 px-1.5 py-0.5 rounded font-mono">
                  /dashboards/{dashboard.slug || dashboard.id}
                </code>{' '}
                • {dashboard.kpis.length} KPIs • {dashboard.charts.length} visual cards
              </p>
            </div>

            <div className="flex items-center gap-2.5 shrink-0 flex-wrap">
              <Button
                variant="secondary"
                size="sm"
                onClick={handleOpenShare}
                icon={<Share2 className="w-3.5 h-3.5" />}
              >
                Share
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={handleGenerateDashboard}
                isLoading={isGenerating}
                icon={<RotateCw className="w-3.5 h-3.5" />}
              >
                Regenerate
              </Button>
              <Button
                variant="primary"
                size="sm"
                onClick={() => setIsChartboardOpen(true)}
                icon={<Sparkles className="w-3.5 h-3.5" />}
                className="bg-indigo-600 hover:bg-indigo-700 text-white gap-1.5"
              >
                Chartboard Editor
              </Button>
            </div>
          </div>

          {/* Interactive Cross-Filtering Bar */}
          <DashboardFilterBar
            filterOptions={filterOptions}
            activeFilters={activeFilters}
            totalRows={totalRows}
            filteredRows={filteredRows}
            onFilterChange={handleFilterChange}
            onClearFilters={handleClearFilters}
            isLoading={isFiltering}
          />

          {/* Empty Filter State or Grid */}
          {filteredRows === 0 && activeFilters.length > 0 ? (
            <div className="p-12 text-center bg-white rounded-2xl border border-slate-200 shadow-xs space-y-3">
              <div className="w-12 h-12 rounded-full bg-slate-100 flex items-center justify-center mx-auto text-slate-400">
                <FilterX className="w-6 h-6" />
              </div>
              <h3 className="text-base font-bold text-slate-800">
                No records match the current filter combination
              </h3>
              <p className="text-xs text-slate-500 max-w-md mx-auto">
                Your active cross-filters produced an empty result set. Reset or adjust your filter selection to restore metric and chart data.
              </p>
              <Button variant="primary" size="sm" onClick={handleClearFilters} className="mt-2">
                Reset All Filters
              </Button>
            </div>
          ) : (
            <DashboardGrid
              dashboard={dashboard}
              onChartClick={handleChartClick}
            />
          )}

          {/* Dedicated Chartboard Side Drawer */}
          {isChartboardOpen && activeDataset && (
            <ChartboardDrawer
              isOpen={isChartboardOpen}
              onClose={() => setIsChartboardOpen(false)}
              dashboard={dashboard}
              dataset={activeDataset}
              onDashboardUpdated={(updated) => {
                setDashboard(updated);
                handleFilterChange(activeFilters);
              }}
            />
          )}

          {/* Opt-in Public Sharing Modal */}
          {isShareModalOpen && (
            <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 backdrop-blur-xs p-4">
              <div className="bg-white rounded-2xl border border-slate-200 shadow-2xl max-w-lg w-full p-6 space-y-5 animate-in fade-in zoom-in-95 duration-150">
                <div className="flex items-center justify-between pb-3 border-b border-slate-100">
                  <div className="flex items-center gap-2.5">
                    <div className="w-9 h-9 rounded-xl bg-indigo-50 border border-indigo-100 flex items-center justify-center text-indigo-600">
                      <Share2 className="w-5 h-5" />
                    </div>
                    <div>
                      <h3 className="text-base font-bold text-slate-900">Share Dashboard</h3>
                      <p className="text-xs text-slate-500">Opt-in unguessable public presentation link</p>
                    </div>
                  </div>
                  <button
                    onClick={() => setIsShareModalOpen(false)}
                    className="text-slate-400 hover:text-slate-600 p-1.5 rounded-lg hover:bg-slate-50 transition-colors"
                  >
                    <X className="w-5 h-5" />
                  </button>
                </div>

                {isSharingLoading ? (
                  <div className="py-8 text-center text-slate-500 text-sm">
                    Configuring sharing permissions...
                  </div>
                ) : shareData?.is_active ? (
                  <div className="space-y-4">
                    <div className="p-3.5 bg-slate-50 border border-slate-200 rounded-xl space-y-2">
                      <span className="text-xs font-semibold text-slate-700 block">
                        Public Read-Only Presentation URL:
                      </span>
                      <div className="flex items-center gap-2">
                        <input
                          type="text"
                          readOnly
                          value={shareFullUrl}
                          className="w-full text-xs font-mono bg-white border border-slate-200 rounded-lg px-2.5 py-1.5 text-slate-700 focus:outline-hidden"
                        />
                        <Button
                          variant={copiedLink ? 'primary' : 'secondary'}
                          size="sm"
                          onClick={handleCopyShareLink}
                          icon={copiedLink ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
                        >
                          {copiedLink ? 'Copied' : 'Copy'}
                        </Button>
                      </div>
                    </div>

                    <div className="p-3 bg-indigo-50/70 border border-indigo-100 rounded-xl text-xs text-indigo-800 space-y-1">
                      <div className="font-semibold flex items-center gap-1.5">
                        <ShieldCheck className="w-4 h-4 text-indigo-600" />
                        Explicit Security Boundaries Active:
                      </div>
                      <p className="text-indigo-700 leading-relaxed">
                        Anyone with this link can interactively cross-filter and view visuals. Chartboard AI edits, dataset deletion, and raw CSV/Excel downloads are strictly blocked.
                      </p>
                    </div>

                    <div className="flex items-center justify-between pt-2">
                      <Button
                        variant="danger"
                        size="sm"
                        onClick={handleRevokeShare}
                        isLoading={isSharingLoading}
                      >
                        Revoke Access
                      </Button>
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => setIsShareModalOpen(false)}
                      >
                        Done
                      </Button>
                    </div>
                  </div>
                ) : (
                  <div className="space-y-4 text-center py-4">
                    <p className="text-sm text-slate-600">
                      Public sharing is currently disabled for this dashboard.
                    </p>
                    <Button
                      variant="primary"
                      onClick={handleOpenShare}
                      isLoading={isSharingLoading}
                      icon={<Share2 className="w-4 h-4" />}
                    >
                      Enable Public Sharing
                    </Button>
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      ) : activeDataset ? (
        /* Empty Dashboard Callout Banner: One-Click Generator */
        <div className="p-8 bg-gradient-to-br from-indigo-50/80 via-white to-slate-50 rounded-2xl border border-indigo-100 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div className="space-y-2 max-w-xl">
            <div className="flex items-center gap-2">
              <div className="w-8 h-8 rounded-lg bg-indigo-600 flex items-center justify-center text-white shadow-sm">
                <Sparkles className="w-4 h-4" />
              </div>
              <h3 className="text-lg font-bold text-slate-900">
                Generate Executive Dashboard in One Click
              </h3>
            </div>
            <p className="text-sm text-slate-600 leading-relaxed">
              Synthesize 3–4 executive KPIs, period-over-period comparisons, time-series trends,
              and category breakdowns tailored specifically to{' '}
              <strong className="text-slate-800">{activeDataset.name}</strong>.
            </p>
            <div className="flex items-center gap-2 text-xs text-slate-500 pt-1">
              <span>{activeDataset.row_count.toLocaleString()} rows</span>
              <span>•</span>
              <span>{activeDataset.column_count} columns</span>
              <span>•</span>
              <span className="font-medium text-emerald-700">Parquet Engine Ready</span>
            </div>
          </div>

          <div className="shrink-0 flex flex-col sm:flex-row items-stretch sm:items-center gap-3">
            <Button
              variant="primary"
              size="lg"
              onClick={handleGenerateDashboard}
              isLoading={isGenerating}
              icon={<Sparkles className="w-4 h-4" />}
              className="bg-indigo-600 hover:bg-indigo-700 text-white shadow-md shadow-indigo-100"
            >
              Generate Dashboard Now
            </Button>
          </div>
        </div>
      ) : null}

      {/* Backend Infrastructure Health Banner */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <Card padding="sm">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-lg bg-indigo-50 border border-indigo-100 flex items-center justify-center text-indigo-600 shrink-0">
              <Server className="w-5 h-5" />
            </div>
            <div className="min-w-0">
              <span className="text-[11px] font-medium text-slate-400 uppercase tracking-wider block">
                API Version
              </span>
              <span className="text-sm font-semibold text-slate-900 truncate block">
                {backendHealth?.version ? `v${backendHealth.version}` : 'Connecting...'}
              </span>
            </div>
          </div>
        </Card>

        <Card padding="sm">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-lg bg-emerald-50 border border-emerald-100 flex items-center justify-center text-emerald-600 shrink-0">
              <Cpu className="w-5 h-5" />
            </div>
            <div className="min-w-0">
              <span className="text-[11px] font-medium text-slate-400 uppercase tracking-wider block">
                Python Runtime
              </span>
              <span className="text-sm font-semibold text-slate-900 truncate block">
                {backendHealth?.python_version ? `Python ${backendHealth.python_version}` : 'Python 3.13+'}
              </span>
            </div>
          </div>
        </Card>

        <Card padding="sm">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-lg bg-blue-50 border border-blue-100 flex items-center justify-center text-blue-600 shrink-0">
              <HardDrive className="w-5 h-5" />
            </div>
            <div className="min-w-0">
              <span className="text-[11px] font-medium text-slate-400 uppercase tracking-wider block">
                Storage Lifecycle
              </span>
              <span className="text-sm font-semibold text-slate-900 truncate block">
                24h Ephemeral
              </span>
            </div>
          </div>
        </Card>

        <Card padding="sm">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-lg bg-amber-50 border border-amber-100 flex items-center justify-center text-amber-600 shrink-0">
              <ShieldCheck className="w-5 h-5" />
            </div>
            <div className="min-w-0">
              <span className="text-[11px] font-medium text-slate-400 uppercase tracking-wider block">
                Privacy Model
              </span>
              <span className="text-sm font-semibold text-slate-900 truncate block">
                Local Sandboxed
              </span>
            </div>
          </div>
        </Card>
      </div>

      {/* Active Dataset Inspection Shell (when no dataset is active) */}
      {!activeDataset && (
        <Card
          title="Active Dataset Status"
          subtitle="Current session working dataset used across profiling, visualization, and querying"
        >
          <StateEmpty
            icon={<Database className="w-6 h-6 text-slate-400" />}
            title="No Active Dataset"
            description="InsightAI requires an active dataset to perform profiling and analytics. Upload a CSV or Excel file to begin."
            actionLabel="Go to Ingestion Portal"
            onAction={() => navigate('/datasets')}
          />
        </Card>
      )}

      {/* Core Analytic Capabilities Grid */}
      <div className="space-y-3">
        <h3 className="text-base font-bold text-slate-900 tracking-tight">
          Analytical Platform Capabilities
        </h3>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {phaseCards.map((card) => (
            <Card
              key={card.phase}
              className="hover:border-indigo-200 transition-all cursor-pointer group"
              onClick={() => navigate(card.path)}
            >
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <div className="p-2 rounded-lg bg-slate-50 border border-slate-100 group-hover:bg-indigo-50 group-hover:border-indigo-100 transition-colors">
                    {card.icon}
                  </div>
                  <Badge variant="neutral" size="sm">
                    {card.phase}
                  </Badge>
                </div>
                <div>
                  <h4 className="text-sm font-bold text-slate-900 group-hover:text-indigo-600 transition-colors flex items-center justify-between">
                    <span>{card.title}</span>
                    <ArrowRight className="w-4 h-4 opacity-0 group-hover:opacity-100 -translate-x-1 group-hover:translate-x-0 transition-all text-indigo-600" />
                  </h4>
                  <p className="text-xs text-slate-500 mt-1 leading-relaxed">
                    {card.desc}
                  </p>
                </div>
              </div>
            </Card>
          ))}
        </div>
      </div>
    </div>
  );
};
