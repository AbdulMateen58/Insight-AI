import React from 'react';
import type { ColumnProfile } from '../../types/api';
import { Badge } from '../common/Badge';
import { AlertTriangle, AlertCircle, Info, BarChart2, Calendar, Hash, Type } from 'lucide-react';

interface ColumnProfileDetailProps {
  column: ColumnProfile;
}

export const ColumnProfileDetail: React.FC<ColumnProfileDetailProps> = ({ column }) => {
  const { numeric_stats, categorical_stats, datetime_stats, warnings } = column;

  return (
    <div className="bg-slate-50/80 p-5 rounded-xl border border-slate-200/80 space-y-6">
      {/* Column Quality Alerts */}
      {warnings.length > 0 && (
        <div className="space-y-2">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Column Quality Warnings
          </h4>
          <div className="flex flex-wrap gap-2">
            {warnings.map((warn, i) => {
              const icon =
                warn.level === 'critical' ? (
                  <AlertCircle className="w-3.5 h-3.5 text-red-500" />
                ) : warn.level === 'warning' ? (
                  <AlertTriangle className="w-3.5 h-3.5 text-amber-500" />
                ) : (
                  <Info className="w-3.5 h-3.5 text-blue-500" />
                );

              const badgeVariant =
                warn.level === 'critical' ? 'error' : warn.level === 'warning' ? 'warning' : 'info';

              return (
                <div
                  key={i}
                  className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border text-xs bg-white shadow-xs"
                >
                  {icon}
                  <Badge variant={badgeVariant} size="sm">
                    {warn.code}
                  </Badge>
                  <span className="text-slate-700">{warn.message}</span>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Numeric Profile Details */}
      {numeric_stats && (
        <div className="space-y-4">
          <div className="flex items-center gap-2">
            <Hash className="w-4 h-4 text-indigo-600" />
            <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-700">
              Descriptive Statistics & Five-Number Summary
            </h4>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-3">
            <StatCard label="Mean" value={numeric_stats.mean?.toLocaleString()} />
            <StatCard label="Median (Q2)" value={numeric_stats.median?.toLocaleString()} />
            <StatCard label="Std Dev" value={numeric_stats.std?.toLocaleString()} />
            <StatCard label="Min" value={numeric_stats.min?.toLocaleString()} />
            <StatCard label="Max" value={numeric_stats.max?.toLocaleString()} />
            <StatCard label="IQR (Q3 - Q1)" value={numeric_stats.iqr?.toLocaleString()} />
            <StatCard label="Q1 (25th %)" value={numeric_stats.q25?.toLocaleString()} />
            <StatCard label="Q3 (75th %)" value={numeric_stats.q75?.toLocaleString()} />
            <StatCard label="Skewness" value={numeric_stats.skewness?.toLocaleString()} />
            <StatCard
              label="Outliers (1.5× IQR)"
              value={`${numeric_stats.outliers_count} (${numeric_stats.outliers_percentage}%)`}
              alert={numeric_stats.outliers_percentage > 5}
            />
            <StatCard
              label="Zero Values"
              value={`${numeric_stats.zeros_count} (${numeric_stats.zeros_percentage}%)`}
            />
            <StatCard
              label="Negative Values"
              value={`${numeric_stats.negatives_count} (${numeric_stats.negatives_percentage}%)`}
            />
          </div>

          {/* Histogram distribution */}
          {numeric_stats.histogram && numeric_stats.histogram.length > 0 && (
            <div className="mt-4 p-4 bg-white rounded-xl border border-slate-200">
              <div className="flex items-center justify-between mb-3">
                <div className="flex items-center gap-2">
                  <BarChart2 className="w-4 h-4 text-indigo-500" />
                  <span className="text-xs font-semibold text-slate-700">
                    Distribution Histogram (10 Bins)
                  </span>
                </div>
                <span className="text-xs text-slate-400">
                  Range: {numeric_stats.min} → {numeric_stats.max}
                </span>
              </div>

              {/* Render CSS-based histogram bars */}
              <div className="flex items-end gap-1.5 h-32 pt-4 px-2 border-b border-slate-200">
                {(() => {
                  const maxCount = Math.max(
                    ...numeric_stats.histogram.map((b) => b.count),
                    1
                  );
                  return numeric_stats.histogram.map((bin, idx) => {
                    const heightPercent = Math.max(4, Math.round((bin.count / maxCount) * 100));
                    return (
                      <div
                        key={idx}
                        className="flex-1 flex flex-col items-center h-full justify-end group relative"
                      >
                        {/* Tooltip */}
                        <div className="absolute -top-10 opacity-0 group-hover:opacity-100 transition-opacity duration-150 pointer-events-none bg-slate-900 text-white text-[10px] px-2 py-1 rounded shadow-lg whitespace-nowrap z-20">
                          Range: [{bin.bin_start} - {bin.bin_end}]
                          <br />
                          Count: {bin.count.toLocaleString()}
                        </div>

                        {/* Bar */}
                        <div
                          style={{ height: `${heightPercent}%` }}
                          className="w-full bg-indigo-500 hover:bg-indigo-600 rounded-t transition-all duration-150 cursor-pointer"
                        />
                      </div>
                    );
                  });
                })()}
              </div>

              {/* Bin range axis labels */}
              <div className="flex justify-between items-center text-[10px] text-slate-400 mt-1 px-1">
                <span>{numeric_stats.histogram[0]?.bin_start}</span>
                <span>
                  {numeric_stats.histogram[Math.floor(numeric_stats.histogram.length / 2)]?.bin_start}
                </span>
                <span>
                  {numeric_stats.histogram[numeric_stats.histogram.length - 1]?.bin_end}
                </span>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Categorical Profile Details */}
      {categorical_stats && (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Type className="w-4 h-4 text-purple-600" />
              <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-700">
                Top Frequent Categories ({categorical_stats.distinct_count} distinct values)
              </h4>
            </div>
            <span className="text-xs text-slate-500">
              Unique Ratio: {(categorical_stats.unique_ratio * 100).toFixed(1)}%
            </span>
          </div>

          <div className="bg-white rounded-xl border border-slate-200 overflow-hidden divide-y divide-slate-100">
            {categorical_stats.top_values.map((item, idx) => (
              <div key={idx} className="p-3 flex items-center justify-between gap-4 text-xs">
                <div className="flex items-center gap-2.5 min-w-0 max-w-[50%]">
                  <span className="text-slate-400 font-mono text-[11px] w-5 shrink-0 text-right">
                    #{idx + 1}
                  </span>
                  <span className="font-medium text-slate-800 truncate" title={item.value}>
                    {item.value === '' ? (
                      <em className="text-slate-400">(empty string)</em>
                    ) : (
                      item.value
                    )}
                  </span>
                </div>

                <div className="flex items-center gap-3 flex-1 max-w-[45%] justify-end">
                  <div className="w-32 bg-slate-100 h-2 rounded-full overflow-hidden shrink-0">
                    <div
                      className="bg-purple-500 h-full rounded-full transition-all duration-300"
                      style={{ width: `${Math.min(100, item.percentage)}%` }}
                    />
                  </div>
                  <span className="font-mono text-slate-600 w-12 text-right">
                    {item.count.toLocaleString()}
                  </span>
                  <Badge variant="indigo" size="sm" className="w-14 justify-center">
                    {item.percentage}%
                  </Badge>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Datetime Profile Details */}
      {datetime_stats && (
        <div className="space-y-4">
          <div className="flex items-center gap-2">
            <Calendar className="w-4 h-4 text-emerald-600" />
            <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-700">
              Temporal Range & Timestamp Overview
            </h4>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <StatCard label="Earliest Timestamp (Min)" value={datetime_stats.min_date || 'N/A'} />
            <StatCard label="Latest Timestamp (Max)" value={datetime_stats.max_date || 'N/A'} />
            <StatCard
              label="Time Span"
              value={
                datetime_stats.duration_days !== null && datetime_stats.duration_days !== undefined
                  ? `${datetime_stats.duration_days.toLocaleString()} days`
                  : 'N/A'
              }
            />
            <StatCard
              label="Distinct Dates"
              value={datetime_stats.distinct_count.toLocaleString()}
            />
          </div>
        </div>
      )}
    </div>
  );
};

interface StatCardProps {
  label: string;
  value?: string | number | null;
  alert?: boolean;
}

const StatCard: React.FC<StatCardProps> = ({ label, value, alert }) => (
  <div
    className={`p-3 rounded-lg border bg-white ${
      alert ? 'border-amber-300 bg-amber-50/30' : 'border-slate-200/90'
    }`}
  >
    <div className="text-[11px] text-slate-500 font-medium truncate">{label}</div>
    <div className={`text-sm font-semibold mt-0.5 truncate ${alert ? 'text-amber-700' : 'text-slate-900'}`}>
      {value ?? '—'}
    </div>
  </div>
);
