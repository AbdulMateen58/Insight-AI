import React from 'react';
import { TrendingUp, TrendingDown, Minus, Hash, DollarSign, Percent, Database } from 'lucide-react';
import type { KPIDefinition } from '../../types/api';

interface KPICardProps {
  kpi: KPIDefinition;
}

export const KPICard: React.FC<KPICardProps> = ({ kpi }) => {
  const getIcon = () => {
    if (kpi.format === 'currency' || kpi.prefix === '$') {
      return <DollarSign className="w-4 h-4 text-emerald-600" />;
    }
    if (kpi.format === 'percentage' || kpi.suffix === '%') {
      return <Percent className="w-4 h-4 text-indigo-600" />;
    }
    if (kpi.aggregation === 'count_distinct') {
      return <Database className="w-4 h-4 text-blue-600" />;
    }
    return <Hash className="w-4 h-4 text-slate-600" />;
  };

  const getAggregationBadge = () => {
    switch (kpi.aggregation.toLowerCase()) {
      case 'sum':
        return 'SUM';
      case 'avg':
        return 'AVERAGE';
      case 'count_distinct':
        return 'DISTINCT';
      case 'median':
        return 'MEDIAN';
      case 'count':
        return 'COUNT';
      default:
        return kpi.aggregation.toUpperCase();
    }
  };

  const comp = kpi.comparison;

  return (
    <div className="p-4 bg-white rounded-xl border border-slate-200 shadow-sm flex flex-col justify-between hover:border-slate-300 transition-all">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider truncate">
          {kpi.label}
        </span>
        <div className="flex items-center gap-1.5 shrink-0">
          <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-slate-100 text-slate-600 font-mono">
            {getAggregationBadge()}
          </span>
          <div className="w-6 h-6 rounded-md bg-slate-50 border border-slate-100 flex items-center justify-center">
            {getIcon()}
          </div>
        </div>
      </div>

      <div className="mt-2 mb-1">
        <span className="text-2xl lg:text-3xl font-extrabold text-slate-900 tracking-tight block">
          {kpi.formatted_value || (kpi.value !== null && kpi.value !== undefined ? kpi.value.toLocaleString() : '—')}
        </span>
      </div>

      <div className="flex items-center justify-between text-xs pt-1 border-t border-slate-50 text-slate-400">
        <span className="font-mono text-[11px] truncate" title={`Column: ${kpi.metric_column}`}>
          {kpi.metric_column}
        </span>

        {comp && comp.percentage_change !== null && comp.percentage_change !== undefined ? (
          <div
            className={`flex items-center gap-1 text-[11px] font-bold ${
              comp.percentage_change > 0
                ? 'text-emerald-700'
                : comp.percentage_change < 0
                ? 'text-rose-700'
                : 'text-slate-500'
            }`}
          >
            {comp.percentage_change > 0 ? (
              <TrendingUp className="w-3 h-3 text-emerald-600" />
            ) : comp.percentage_change < 0 ? (
              <TrendingDown className="w-3 h-3 text-rose-600" />
            ) : (
              <Minus className="w-3 h-3 text-slate-400" />
            )}
            <span>
              {comp.percentage_change > 0 ? '+' : ''}
              {comp.percentage_change}%
            </span>
          </div>
        ) : (
          <span className="text-[10px] text-slate-400">Total aggregation</span>
        )}
      </div>
    </div>
  );
};

