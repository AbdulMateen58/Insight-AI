import React, { useState } from 'react';
import { PlotlyChart } from '../visualizations/PlotlyChart';
import { KPICard } from './KPICard';
import { DashboardTableCard } from './DashboardTableCard';
import { Badge } from '../common/Badge';
import type { DashboardConfig, ChartSeries, ChartDataResponse } from '../../types/api';
import { BarChart3, LineChart, PieChart, ScatterChart, HelpCircle, Box, Eye } from 'lucide-react';

interface DashboardGridProps {
  dashboard: DashboardConfig;
  onChartClick?: (column: string, value: string) => void;
}

export const DashboardGrid: React.FC<DashboardGridProps> = ({
  dashboard,
  onChartClick,
}) => {
  // Track accessible 2D toggle for 3D charts: chart_id -> boolean (true = show 2D fallback)
  const [show2DView, setShow2DView] = useState<Record<string, boolean>>({});

  const toggle2DView = (chartId: string) => {
    setShow2DView((prev) => ({
      ...prev,
      [chartId]: !prev[chartId],
    }));
  };

  const getChartIcon = (type: string) => {
    switch (type.toLowerCase()) {
      case 'scatter3d':
        return <Box className="w-3.5 h-3.5 text-indigo-600" />;
      case 'line':
        return <LineChart className="w-3.5 h-3.5 text-indigo-600" />;
      case 'bar':
        return <BarChart3 className="w-3.5 h-3.5 text-emerald-600" />;
      case 'pie':
        return <PieChart className="w-3.5 h-3.5 text-amber-600" />;
      case 'scatter':
        return <ScatterChart className="w-3.5 h-3.5 text-rose-600" />;
      default:
        return <BarChart3 className="w-3.5 h-3.5 text-slate-500" />;
    }
  };

  const getColSpanClass = (w: number) => {
    if (w >= 12) return 'col-span-12';
    if (w >= 8) return 'col-span-12 lg:col-span-8';
    if (w >= 6) return 'col-span-12 lg:col-span-6';
    if (w >= 4) return 'col-span-12 sm:col-span-6 lg:col-span-4';
    return 'col-span-12 sm:col-span-6 lg:col-span-3';
  };

  return (
    <div className="space-y-6">
      {/* 1. Top KPI Metric Cards Row */}
      {dashboard.kpis && dashboard.kpis.length > 0 && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {dashboard.kpis.map((kpi) => (
            <KPICard key={kpi.id} kpi={kpi} />
          ))}
        </div>
      )}

      {/* 2. Visualizations & Tables Grid Canvas */}
      {dashboard.charts && dashboard.charts.length > 0 ? (
        <div className="grid grid-cols-12 gap-5 items-stretch">
          {dashboard.charts.map((chart) => {
            const colSpan = getColSpanClass(chart.grid_position?.w ?? 6);
            const is3D = chart.chart_type === 'scatter3d';
            const renderAs2D = is3D && show2DView[chart.id];

            // Table Card
            if (chart.chart_type === 'table') {
              const tablePayload = chart.chart_data as
                | { rows?: Record<string, unknown>[]; columns?: string[]; total_rows?: number }
                | undefined;
              const rows = tablePayload?.rows || [];
              const cols = tablePayload?.columns || chart.table_columns || [];
              const totalRows = tablePayload?.total_rows;

              return (
                <div key={chart.id} className={colSpan}>
                  <DashboardTableCard
                    title={chart.title}
                    columns={cols}
                    rows={rows}
                    totalRows={totalRows}
                  />
                </div>
              );
            }

            // Extract Plotly series
            const chartData = chart.chart_data as ChartDataResponse | undefined;
            let series: ChartSeries[] = chartData?.series || [];

            // If user toggled 3D -> 2D accessible fallback view
            if (renderAs2D && series.length > 0) {
              series = series.map((s) => ({
                ...s,
                type: 'scatter',
                mode: 'markers',
              }));
            }

            return (
              <div key={chart.id} className={colSpan}>
                <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden flex flex-col h-full hover:border-slate-300 transition-all">
                  {/* Card Header */}
                  <div className="p-4 border-b border-slate-100 flex items-center justify-between gap-3 bg-white">
                    <div className="flex items-center gap-2 min-w-0">
                      {getChartIcon(chart.chart_type)}
                      <h4 className="text-sm font-bold text-slate-900 truncate" title={chart.title}>
                        {chart.title}
                      </h4>
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      {/* Accessible 2D/3D Toggle Button */}
                      {is3D && (
                        <button
                          type="button"
                          onClick={() => toggle2DView(chart.id)}
                          className="inline-flex items-center gap-1 text-[11px] font-medium text-indigo-600 hover:text-indigo-800 bg-indigo-50 hover:bg-indigo-100 px-2 py-0.5 rounded-md transition-colors cursor-pointer"
                          title="Toggle between 3D orbital space and accessible 2D plane"
                        >
                          <Eye className="w-3 h-3" />
                          <span>{renderAs2D ? 'View in 3D' : 'Accessible 2D'}</span>
                        </button>
                      )}

                      <Badge variant="neutral" size="sm" className="capitalize text-[10px] font-mono">
                        {renderAs2D ? '2D Scatter' : chart.chart_type}
                      </Badge>
                      {chart.aggregation && (
                        <span className="text-[10px] font-mono text-slate-400 uppercase">
                          {chart.aggregation}
                        </span>
                      )}
                    </div>
                  </div>

                  {/* Card Body: Plotly chart or graceful omission note */}
                  <div className="p-4 flex-1 flex flex-col justify-center min-h-[300px]">
                    {series.length > 0 ? (
                      <PlotlyChart
                        series={series}
                        chartType={renderAs2D ? 'scatter' : chart.chart_type}
                        title=""
                        xLabel={chart.x_column}
                        yLabel={chart.y_column}
                        zLabel={renderAs2D ? undefined : chart.z_column || undefined}
                        className="w-full h-full min-h-[280px]"
                        onPointClick={(pt) => {
                          if (onChartClick && chart.x_column && pt.val !== undefined) {
                            onChartClick(chart.x_column, String(pt.val));
                          }
                        }}
                      />
                    ) : (
                      <div className="flex flex-col items-center justify-center text-center p-6 space-y-2 text-slate-400">
                        <HelpCircle className="w-8 h-8 text-slate-300" />
                        <p className="text-xs font-medium text-slate-600">
                          {chart.omission_reason || 'No matching data points for active filters.'}
                        </p>
                      </div>
                    )}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      ) : (
        <div className="p-12 text-center bg-white rounded-xl border border-slate-200 text-slate-500 space-y-2">
          <p className="font-semibold text-slate-800">No chart cards configured.</p>
          <p className="text-xs text-slate-400">
            Click &quot;Regenerate Dashboard&quot; to synthesize complementary visualization cards.
          </p>
        </div>
      )}
    </div>
  );
};


