import React, { useState, useEffect, useCallback } from 'react';
import { useParams, Link } from 'react-router-dom';
import { api } from '../services/api';
import type {
  SharedDashboardView,
  FilterDefinition,
  DashboardFilterOptionsResponse,
  DashboardRenderDataResponse,
  KPIDefinition,
  DashboardChartSpec,
} from '../types/api';
import { Card } from '../components/common/Card';
import { Badge } from '../components/common/Badge';
import { Button } from '../components/common/Button';
import { DashboardFilterBar } from '../components/dashboard/DashboardFilterBar';
import { DashboardGrid } from '../components/dashboard/DashboardGrid';
import { Sparkles, Eye, ShieldCheck, AlertCircle, RefreshCw } from 'lucide-react';

export const SharedDashboardPage: React.FC = () => {
  const { shareToken } = useParams<{ shareToken: string }>();

  const [dashboard, setDashboard] = useState<SharedDashboardView | null>(null);
  const [filterOptions, setFilterOptions] = useState<DashboardFilterOptionsResponse | null>(null);
  const [activeFilters, setActiveFilters] = useState<FilterDefinition[]>([]);
  const [renderedKpis, setRenderedKpis] = useState<KPIDefinition[]>([]);
  const [renderedCharts, setRenderedCharts] = useState<DashboardChartSpec[]>([]);
  const [filteredRows, setFilteredRows] = useState<number | null>(null);
  const [totalRows, setTotalRows] = useState<number>(0);
  const [loading, setLoading] = useState<boolean>(true);
  const [filtering, setFiltering] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  // Load shared dashboard and available filter options on mount
  useEffect(() => {
    if (!shareToken) return;

    let isMounted = true;
    queueMicrotask(() => {
      if (isMounted) {
        setLoading(true);
        setError(null);
      }
    });

    Promise.all([
      api.getSharedDashboard(shareToken),
      api.getSharedDashboardFilterOptions(shareToken).catch(() => null),
    ])
      .then(([dash, opts]) => {
        if (!isMounted) return;
        setDashboard(dash);
        setRenderedKpis(dash.kpis || []);
        setRenderedCharts(dash.charts || []);
        setTotalRows(dash.total_rows || 0);
        setFilteredRows(dash.total_rows || 0);
        if (opts) setFilterOptions(opts);
        setLoading(false);
      })
      .catch((err) => {
        if (!isMounted) return;
        const msg =
          err.response?.data?.error?.message ||
          'This shared dashboard link is invalid, expired, or has been revoked by the owner.';
        setError(msg);
        setLoading(false);
      });

    return () => {
      isMounted = false;
    };
  }, [shareToken]);

  // Execute batch DuckDB render when filters change
  const applyFilters = useCallback(
    async (filters: FilterDefinition[]) => {
      if (!shareToken) return;
      setFiltering(true);
      try {
        const renderRes: DashboardRenderDataResponse = await api.renderSharedDashboardData(
          shareToken,
          filters
        );
        setRenderedKpis(renderRes.kpis || []);
        setFilteredRows(renderRes.filtered_rows);
        setTotalRows(renderRes.total_rows);

        // Update chart data specs
        if (dashboard && renderRes.charts) {
          const updatedCharts = dashboard.charts.map((c) => {
            const chartSeries = renderRes.charts[c.id];
            if (chartSeries) {
              return {
                ...c,
                chart_data: chartSeries as DashboardChartSpec['chart_data'],
              };
            }
            return c;
          });
          setRenderedCharts(updatedCharts);
        }
      } catch (err: unknown) {
        console.error('Failed to batch render shared dashboard:', err);
      } finally {
        setFiltering(false);
      }
    },
    [shareToken, dashboard]
  );

  const handleFilterChange = (newFilters: FilterDefinition[]) => {
    setActiveFilters(newFilters);
    applyFilters(newFilters);
  };

  const handleClearFilters = () => {
    setActiveFilters([]);
    applyFilters([]);
  };

  const handleChartClick = (column: string, value: string) => {
    const existingIdx = activeFilters.findIndex((f) => f.column === column);
    let next: FilterDefinition[];
    if (existingIdx >= 0) {
      if (activeFilters[existingIdx].value === value) {
        next = activeFilters.filter((_, i) => i !== existingIdx);
      } else {
        next = activeFilters.map((f, i) => (i === existingIdx ? { ...f, value } : f));
      }
    } else {
      next = [...activeFilters, { column, operator: 'equals', value }];
    }
    handleFilterChange(next);
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-slate-900 text-slate-100 p-8 flex flex-col items-center justify-center">
        <div className="flex items-center gap-3 text-indigo-400">
          <RefreshCw className="w-8 h-8 animate-spin" />
          <span className="text-xl font-medium tracking-tight">Loading shared presentation...</span>
        </div>
      </div>
    );
  }

  if (error || !dashboard) {
    return (
      <div className="min-h-screen bg-slate-900 text-slate-100 flex items-center justify-center p-6">
        <Card className="max-w-md w-full p-8 text-center bg-slate-800/80 border border-slate-700/80 shadow-2xl backdrop-blur-sm">
          <div className="w-14 h-14 rounded-2xl bg-rose-500/10 border border-rose-500/20 text-rose-400 flex items-center justify-center mx-auto mb-5">
            <AlertCircle className="w-7 h-7" />
          </div>
          <h2 className="text-2xl font-bold tracking-tight text-white mb-2">Dashboard Unavailable</h2>
          <p className="text-slate-400 text-sm mb-6 leading-relaxed">
            {error || 'This shared dashboard link has expired or access was revoked by the owner.'}
          </p>
          <Link to="/">
            <Button variant="primary" className="w-full">
              Explore InsightAI
            </Button>
          </Link>
        </Card>
      </div>
    );
  }

  const isEmptyResult = filteredRows === 0;

  return (
    <div className="min-h-screen bg-slate-900 text-slate-100 flex flex-col">
      {/* Top Banner Header */}
      <header className="border-b border-slate-800/80 bg-slate-950/70 backdrop-blur-md px-6 py-4 sticky top-0 z-30 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-xl bg-indigo-600/20 border border-indigo-500/30 flex items-center justify-center text-indigo-400">
            <Sparkles className="w-5 h-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="text-xs font-semibold tracking-wider uppercase text-indigo-400">
                InsightAI Presentation
              </span>
              <Badge variant="success" size="sm">
                <ShieldCheck className="w-3 h-3 mr-1 inline" />
                Read-Only
              </Badge>
            </div>
            <h1 className="text-xl font-bold text-white tracking-tight leading-snug">
              {dashboard.title}
            </h1>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <Badge variant="indigo" size="sm">
            <Eye className="w-3.5 h-3.5 mr-1 inline" />
            Shared Presentation View
          </Badge>
        </div>
      </header>

      {/* Main Content Area */}
      <main className="flex-1 max-w-7xl w-full mx-auto p-6 md:p-8 space-y-6">
        {/* Filter Ribbon */}
        {filterOptions && (
          <DashboardFilterBar
            filterOptions={filterOptions}
            activeFilters={activeFilters}
            onFilterChange={handleFilterChange}
            onClearFilters={handleClearFilters}
            totalRows={totalRows}
            filteredRows={filteredRows ?? totalRows}
            isLoading={filtering}
          />
        )}

        {/* Empty Filter Result State */}
        {isEmptyResult ? (
          <Card className="p-12 text-center bg-slate-800/40 border border-slate-700/60 rounded-2xl">
            <div className="w-12 h-12 rounded-xl bg-amber-500/10 border border-amber-500/20 text-amber-400 flex items-center justify-center mx-auto mb-4">
              <AlertCircle className="w-6 h-6" />
            </div>
            <h3 className="text-lg font-semibold text-white mb-2">No Matching Records</h3>
            <p className="text-sm text-slate-400 max-w-md mx-auto mb-6">
              The active filter combination matched 0 observations in this dataset. Clear or adjust your filters to view metrics.
            </p>
            <Button variant="secondary" onClick={handleClearFilters}>
              Reset All Filters
            </Button>
          </Card>
        ) : (
          /* Dashboard Grid Canvas */
          <DashboardGrid
            dashboard={{
              id: dashboard.dashboard_id,
              session_id: 'shared',
              dataset_id: 'shared',
              title: dashboard.title,
              description: dashboard.description,
              use_cleaned_data: true,
              active_version: 'cleaned',
              created_at: dashboard.created_at,
              updated_at: dashboard.updated_at,
              kpis: renderedKpis,
              charts: renderedCharts,
              global_filters: activeFilters,
              layout_version: 1,
              is_shared: true,
            }}
            onChartClick={handleChartClick}
          />
        )}
      </main>

      {/* Unobtrusive Footer */}
      <footer className="border-t border-slate-800/80 py-4 px-6 text-center text-xs text-slate-500">
        Powered by InsightAI Autonomous Data Intelligence • Interactive Read-Only View
      </footer>
    </div>
  );
};
