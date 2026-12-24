import React, { useEffect, useState, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { useDatasetContext } from '../context/useDatasetContext';
import { api, parseApiError } from '../services/api';
import type { FormattedError } from '../services/api';
import type {
  ChartConfigRequest,
  ChartDataResponse,
  ChartRecommendation,
} from '../types/api';
import { Card } from '../components/common/Card';
import { Badge } from '../components/common/Badge';
import { Button } from '../components/common/Button';
import { StateEmpty } from '../components/common/StateEmpty';
import { StateLoading } from '../components/common/StateLoading';
import { StateError } from '../components/common/StateError';
import { PlotlyChart } from '../components/visualizations/PlotlyChart';
import type { PlotlyChartRef } from '../components/visualizations/PlotlyChart';
import { ChartConfigurator } from '../components/visualizations/ChartConfigurator';
import { RecommendationCards } from '../components/visualizations/RecommendationCards';
import {
  Download,
  Database,
  FileSpreadsheet,
  Layers,
  Sparkles,
  ExternalLink,
} from 'lucide-react';

export const VisualizationPage: React.FC = () => {
  const navigate = useNavigate();
  const { activeDataset, setActiveDataset, datasets, isLoadingDatasets } = useDatasetContext();
  const currentDataset = activeDataset || (datasets.length > 0 ? datasets[0] : null);

  const chartRef = useRef<PlotlyChartRef>(null);

  // Recommendations state
  const [recommendations, setRecommendations] = useState<ChartRecommendation[]>([]);
  const [isLoadingRecommendations, setIsLoadingRecommendations] = useState<boolean>(false);

  // Active chart configuration
  const [config, setConfig] = useState<ChartConfigRequest>({
    chart_type: 'bar',
    x_column: null,
    y_column: null,
    aggregation: 'none',
    limit: 5000,
  });

  // Chart data state
  const [chartData, setChartData] = useState<ChartDataResponse | null>(null);
  const [isLoadingChart, setIsLoadingChart] = useState<boolean>(false);
  const [error, setError] = useState<FormattedError | null>(null);

  useEffect(() => {
    if (!currentDataset?.id) {
      return;
    }

    let isMounted = true;
    queueMicrotask(() => {
      if (isMounted) setIsLoadingRecommendations(true);
    });

    api
      .getChartRecommendations(currentDataset.id)
      .then((res) => {
        if (!isMounted) return;
        setRecommendations(res.recommendations);
        setIsLoadingRecommendations(false);

        // Auto-apply first recommendation if current config is unmapped
        if (res.recommendations.length > 0) {
          const top = res.recommendations[0];
          setConfig({
            chart_type: top.chart_type,
            x_column: top.x_column,
            y_column: top.y_column,
            aggregation: top.aggregation,
            title: top.title,
            limit: 5000,
          });
        }
      })
      .catch(() => {
        if (isMounted) setIsLoadingRecommendations(false);
      });

    return () => {
      isMounted = false;
    };
  }, [currentDataset]);

  // Fetch chart data when configuration or dataset changes
  useEffect(() => {
    if (!currentDataset?.id) return;

    // Don't query if primary required axis is not yet selected (except for heatmap)
    if (config.chart_type !== 'heatmap') {
      if (config.chart_type === 'box' && !config.y_column) return;
      if (config.chart_type !== 'box' && !config.x_column) return;
    }

    let isMounted = true;
    queueMicrotask(() => {
      if (isMounted) {
        setIsLoadingChart(true);
        setError(null);
      }
    });

    api
      .getChartData(currentDataset.id, config)
      .then((data) => {
        if (!isMounted) return;
        setChartData(data);
        setIsLoadingChart(false);
      })
      .catch((err) => {
        if (!isMounted) return;
        setError(parseApiError(err));
        setIsLoadingChart(false);
      });

    return () => {
      isMounted = false;
    };
  }, [config, currentDataset]);

  // Apply a recommendation
  const handleApplyRecommendation = (recConfig: Partial<ChartConfigRequest>) => {
    setConfig((prev) => ({
      ...prev,
      ...recConfig,
    }));
  };

  // If datasets are loading
  if (isLoadingDatasets && !currentDataset) {
    return (
      <div className="py-16">
        <StateLoading
          title="Loading Workspace Datasets"
          subtitle="Connecting to local session data store..."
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
              Interactive Visualizations & Chart Builder
            </h1>
            <p className="text-sm text-slate-500 mt-1">
              Plotly.js charting workspace with smart data-type recommendations.
            </p>
          </div>
          <Badge variant="indigo" size="md">
            Phase 4 Live
          </Badge>
        </div>

        <Card title="Dataset Ingestion Required">
          <StateEmpty
            icon={<FileSpreadsheet className="w-8 h-8 text-indigo-500" />}
            title="No Datasets Available for Visualization"
            description="To generate interactive bar charts, line graphs, scatter plots, box plots, and correlation heatmaps, please upload a CSV or Excel dataset first."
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
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4 pb-3 border-b border-slate-200">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-bold text-slate-900 tracking-tight">
              Interactive Data Visualizations
            </h1>
            <Badge variant="indigo" size="md">
              Phase 4 Live
            </Badge>
          </div>
          <p className="text-sm text-slate-500 mt-1">
            Build interactive multi-axis charts, explore distributions, and export publication-ready graphics.
          </p>
        </div>

        {/* Toolbar: Export buttons */}
        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="secondary"
            size="sm"
            onClick={() => chartRef.current?.downloadPng(`${chartData?.title || 'chart'}.png`)}
            disabled={!chartData || chartData.series.length === 0}
            icon={<Download className="w-3.5 h-3.5" />}
          >
            Export PNG
          </Button>

          <Button
            variant="secondary"
            size="sm"
            onClick={() => chartRef.current?.downloadSvg(`${chartData?.title || 'chart'}.svg`)}
            disabled={!chartData || chartData.series.length === 0}
            icon={<Download className="w-3.5 h-3.5" />}
          >
            Export SVG
          </Button>

          <Button
            variant="ghost"
            size="sm"
            onClick={() => navigate('/profiling')}
            icon={<ExternalLink className="w-3.5 h-3.5" />}
          >
            Data Profile
          </Button>
        </div>
      </div>

      {/* Dataset selector pills if multiple datasets exist */}
      {datasets.length > 1 && (
        <div className="flex items-center gap-2 overflow-x-auto pb-1">
          <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider shrink-0 mr-1">
            Active Dataset:
          </span>
          {datasets.map((d) => {
            const isSelected = currentDataset?.id === d.id;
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

      {/* Smart Recommendations Section */}
      {!isLoadingRecommendations && recommendations.length > 0 && (
        <RecommendationCards
          recommendations={recommendations}
          onApplyRecommendation={handleApplyRecommendation}
        />
      )}

      {/* Dual-Panel Visualization Workspace */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left Column: Configurator (4 columns) */}
        <div className="lg:col-span-4">
          <ChartConfigurator
            columns={currentDataset?.columns || []}
            config={config}
            onChange={setConfig}
            isLoading={isLoadingChart}
          />
        </div>

        {/* Right Column: Chart Viewport (8 columns) */}
        <div className="lg:col-span-8">
          <Card
            title={
              <div className="flex items-center gap-2">
                <span className="capitalize">{chartData?.title || `${config.chart_type} Chart`}</span>
                {chartData?.metadata?.aggregation && chartData.metadata.aggregation !== 'none' && (
                  <Badge variant="indigo" size="sm">
                    {chartData.metadata.aggregation}
                  </Badge>
                )}
              </div>
            }
            subtitle={
              chartData
                ? `Rendered via DuckDB query engine • ${chartData.metadata?.points_returned ?? chartData.metadata?.categories_count ?? 0} data records`
                : 'Interactive Plotly visualization canvas'
            }
            action={
              chartData?.metadata?.points_returned !== undefined && (
                <div className="flex items-center gap-1.5 text-xs text-slate-500 font-mono">
                  <Layers className="w-3.5 h-3.5 text-slate-400" />
                  <span>{chartData.metadata.points_returned.toLocaleString()} pts</span>
                </div>
              )
            }
            className="min-h-[520px]"
          >
            {/* Error State */}
            {error && (
              <div className="py-8">
                <StateError
                  title={error.code}
                  message={error.message}
                  onRetry={() => setConfig((prev) => ({ ...prev }))}
                />
              </div>
            )}

            {/* Unconfigured / Incomplete Selection State */}
            {!error && !chartData && !isLoadingChart && (
              <div className="py-24">
                <StateEmpty
                  icon={<Sparkles className="w-8 h-8 text-indigo-400" />}
                  title="Configure Chart Dimensions"
                  description="Select X-axis and Y-axis columns from the builder panel on the left, or apply one of the smart recommendations above."
                />
              </div>
            )}

            {/* Plotly Canvas */}
            {!error && chartData && (
              <div className="relative">
                {isLoadingChart && (
                  <div className="absolute inset-0 bg-white/60 backdrop-blur-xs z-10 flex items-center justify-center">
                    <div className="w-8 h-8 border-3 border-indigo-200 border-t-indigo-600 rounded-full animate-spin" />
                  </div>
                )}
                <PlotlyChart
                  ref={chartRef}
                  series={chartData.series}
                  title={chartData.title}
                  xLabel={chartData.x_label}
                  yLabel={chartData.y_label}
                  chartType={chartData.chart_type}
                />
              </div>
            )}
          </Card>
        </div>
      </div>
    </div>
  );
};
