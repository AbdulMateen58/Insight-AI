import React, { useMemo } from 'react';
import type { ChartConfigRequest, ChartType, ColumnMeta } from '../../types/api';
import { Card } from '../common/Card';
import {
  BarChart3,
  LineChart,
  ScatterChart,
  Grid,
  PieChart,
  Box,
  AlertCircle,
} from 'lucide-react';

interface ChartConfiguratorProps {
  columns: ColumnMeta[];
  config: ChartConfigRequest;
  onChange: (updated: ChartConfigRequest) => void;
  isLoading?: boolean;
}

export const ChartConfigurator: React.FC<ChartConfiguratorProps> = ({
  columns,
  config,
  onChange,
  isLoading = false,
}) => {
  const chartTypes: { type: ChartType; label: string; icon: React.ReactNode }[] = [
    { type: 'bar', label: 'Bar', icon: <BarChart3 className="w-4 h-4" /> },
    { type: 'line', label: 'Line', icon: <LineChart className="w-4 h-4" /> },
    { type: 'scatter', label: 'Scatter', icon: <ScatterChart className="w-4 h-4" /> },
    { type: 'histogram', label: 'Histogram', icon: <BarChart3 className="w-4 h-4" /> },
    { type: 'box', label: 'Box Plot', icon: <Box className="w-4 h-4" /> },
    { type: 'heatmap', label: 'Heatmap', icon: <Grid className="w-4 h-4" /> },
    { type: 'pie', label: 'Pie', icon: <PieChart className="w-4 h-4" /> },
  ];

  const numericCols = useMemo(
    () => columns.filter((c) => ['integer', 'float'].includes(c.inferred_type.toLowerCase())),
    [columns]
  );

  const categoricalCols = useMemo(
    () => columns.filter((c) => !['integer', 'float'].includes(c.inferred_type.toLowerCase())),
    [columns]
  );

  const isHeatmap = config.chart_type === 'heatmap';
  const isHistogram = config.chart_type === 'histogram';
  const isScatter = config.chart_type === 'scatter';
  const isBox = config.chart_type === 'box';
  const isPie = config.chart_type === 'pie';
  const isLine = config.chart_type === 'line';

  // Validation warning messages
  const validationWarning = useMemo(() => {
    if (isScatter) {
      const isXNum = numericCols.some((c) => c.name === config.x_column);
      const isYNum = numericCols.some((c) => c.name === config.y_column);
      if (config.x_column && !isXNum) return 'Scatter plot requires a numeric column on the X-axis.';
      if (config.y_column && !isYNum) return 'Scatter plot requires a numeric column on the Y-axis.';
    }
    if (isHistogram && config.x_column) {
      const isXNum = numericCols.some((c) => c.name === config.x_column);
      if (!isXNum) return 'Histogram requires a numeric column on the X-axis.';
    }
    if (isBox && config.y_column) {
      const isYNum = numericCols.some((c) => c.name === config.y_column);
      if (!isYNum) return 'Box plot requires a numeric column on the Y-axis.';
    }
    if (isHeatmap && numericCols.length < 2) {
      return 'Correlation heatmap requires at least 2 numeric columns in this dataset.';
    }
    if (isPie && config.x_column) {
      const colMeta = columns.find((c) => c.name === config.x_column);
      if (colMeta && colMeta.null_count !== undefined && colMeta.sample_values) {
        // Pie chart readability advisory
      }
    }
    return null;
  }, [isScatter, isHistogram, isBox, isHeatmap, isPie, config.x_column, config.y_column, numericCols, columns]);

  return (
    <Card
      title="Chart Builder"
      subtitle="Select chart type and map attributes"
      className="h-full"
    >
      <div className="space-y-5 text-xs">
        {/* Chart Type Selector */}
        <div>
          <label className="block font-semibold text-slate-700 uppercase tracking-wider text-[11px] mb-2">
            Chart Type
          </label>
          <div className="grid grid-cols-4 gap-1.5">
            {chartTypes.map((item) => {
              const isSelected = config.chart_type === item.type;
              return (
                <button
                  key={item.type}
                  type="button"
                  onClick={() => {
                    const newConfig: ChartConfigRequest = {
                      ...config,
                      chart_type: item.type,
                    };
                    // Set sensible default columns if none selected
                    if (item.type === 'histogram' && numericCols.length > 0) {
                      newConfig.x_column = newConfig.x_column || numericCols[0].name;
                      newConfig.y_column = null;
                      newConfig.aggregation = 'none';
                    } else if (item.type === 'box' && numericCols.length > 0) {
                      newConfig.y_column = newConfig.y_column || numericCols[0].name;
                      newConfig.aggregation = 'none';
                    } else if (item.type === 'scatter' && numericCols.length >= 2) {
                      newConfig.x_column = newConfig.x_column || numericCols[0].name;
                      newConfig.y_column = newConfig.y_column || numericCols[1].name;
                      newConfig.aggregation = 'none';
                    }
                    onChange(newConfig);
                  }}
                  className={`flex flex-col items-center justify-center p-2 rounded-lg border transition-all text-[11px] font-medium gap-1 ${
                    isSelected
                      ? 'border-indigo-600 bg-indigo-50/70 text-indigo-700 shadow-xs ring-1 ring-indigo-600'
                      : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
                  }`}
                >
                  {item.icon}
                  <span className="truncate">{item.label}</span>
                </button>
              );
            })}
          </div>
        </div>

        {/* Validation Warning Alert */}
        {validationWarning && (
          <div className="p-3 rounded-lg bg-amber-50 border border-amber-200 text-amber-800 text-xs flex items-start gap-2">
            <AlertCircle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
            <span>{validationWarning}</span>
          </div>
        )}

        {/* Column Mappings */}
        {!isHeatmap && (
          <div className="space-y-3.5 pt-1 border-t border-slate-100">
            {/* X-Axis */}
            <div>
              <label className="block font-semibold text-slate-700 mb-1 text-[11px]">
                {isPie ? 'Category Dimension (Labels)' : isBox ? 'Category Segment (Optional X)' : 'X-Axis Column'}
              </label>
              <select
                value={config.x_column || ''}
                onChange={(e) => onChange({ ...config, x_column: e.target.value || null })}
                disabled={isLoading}
                className="w-full px-3 py-2 bg-slate-50/70 border border-slate-200 rounded-lg text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:bg-white"
              >
                <option value="">{isBox ? '(Entire Dataset / Unsegmented)' : 'Select X Column...'}</option>
                <optgroup label="Categorical & Dates">
                  {categoricalCols.map((c) => (
                    <option key={c.name} value={c.name}>
                      {c.name} ({c.inferred_type})
                    </option>
                  ))}
                </optgroup>
                <optgroup label="Numeric Columns">
                  {numericCols.map((c) => (
                    <option key={c.name} value={c.name}>
                      {c.name} ({c.inferred_type})
                    </option>
                  ))}
                </optgroup>
              </select>
            </div>

            {/* Y-Axis */}
            {!isHistogram && (
              <div>
                <label className="block font-semibold text-slate-700 mb-1 text-[11px]">
                  {isPie ? 'Metric Value (Optional Y)' : 'Y-Axis Metric'}
                </label>
                <select
                  value={config.y_column || ''}
                  onChange={(e) => onChange({ ...config, y_column: e.target.value || null })}
                  disabled={isLoading}
                  className="w-full px-3 py-2 bg-slate-50/70 border border-slate-200 rounded-lg text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:bg-white"
                >
                  <option value="">{isPie ? '(Record Count)' : 'Select Y Column...'}</option>
                  <optgroup label="Numeric Metrics (Recommended)">
                    {numericCols.map((c) => (
                      <option key={c.name} value={c.name}>
                        {c.name} ({c.inferred_type})
                      </option>
                    ))}
                  </optgroup>
                  {!isScatter && !isBox && (
                    <optgroup label="Other Columns">
                      {categoricalCols.map((c) => (
                        <option key={c.name} value={c.name}>
                          {c.name} ({c.inferred_type})
                        </option>
                      ))}
                    </optgroup>
                  )}
                </select>
              </div>
            )}

            {/* Aggregation Method */}
            {!isScatter && !isHistogram && !isBox && (
              <div>
                <label className="block font-semibold text-slate-700 mb-1 text-[11px]">
                  Aggregation Function
                </label>
                <select
                  value={config.aggregation || 'none'}
                  onChange={(e) => onChange({ ...config, aggregation: e.target.value })}
                  disabled={isLoading}
                  className="w-full px-3 py-2 bg-slate-50/70 border border-slate-200 rounded-lg text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:bg-white"
                >
                  <option value="none">None (Raw Observations)</option>
                  <option value="count">Count (*)</option>
                  <option value="sum">Sum</option>
                  <option value="avg">Average / Mean</option>
                  <option value="min">Minimum</option>
                  <option value="max">Maximum</option>
                  <option value="median">Median</option>
                </select>
              </div>
            )}

            {/* Group Column for Line / Box */}
            {isLine && (
              <div>
                <label className="block font-semibold text-slate-700 mb-1 text-[11px]">
                  Multi-Series Grouping (Optional)
                </label>
                <select
                  value={config.group_column || ''}
                  onChange={(e) => onChange({ ...config, group_column: e.target.value || null })}
                  disabled={isLoading}
                  className="w-full px-3 py-2 bg-slate-50/70 border border-slate-200 rounded-lg text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:bg-white"
                >
                  <option value="">(None - Single Series)</option>
                  {categoricalCols.map((c) => (
                    <option key={c.name} value={c.name}>
                      {c.name} ({c.inferred_type})
                    </option>
                  ))}
                </select>
              </div>
            )}

            {/* Histogram Bins */}
            {isHistogram && (
              <div>
                <div className="flex justify-between items-center mb-1">
                  <label className="font-semibold text-slate-700 text-[11px]">
                    Histogram Bins: {config.bins || 20}
                  </label>
                </div>
                <input
                  type="range"
                  min="5"
                  max="60"
                  step="5"
                  value={config.bins || 20}
                  onChange={(e) => onChange({ ...config, bins: parseInt(e.target.value, 10) })}
                  className="w-full accent-indigo-600 cursor-pointer"
                />
              </div>
            )}
          </div>
        )}

        {/* Custom Title */}
        <div className="pt-2 border-t border-slate-100">
          <label className="block font-semibold text-slate-700 mb-1 text-[11px]">
            Custom Chart Title
          </label>
          <input
            type="text"
            placeholder={isHeatmap ? 'Correlation Matrix' : `${config.chart_type.toUpperCase()} Chart`}
            value={config.title || ''}
            onChange={(e) => onChange({ ...config, title: e.target.value })}
            className="w-full px-3 py-2 bg-slate-50/70 border border-slate-200 rounded-lg text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:bg-white"
          />
        </div>
      </div>
    </Card>
  );
};
