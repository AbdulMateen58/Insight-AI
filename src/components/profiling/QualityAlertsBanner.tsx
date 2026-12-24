import React from 'react';
import type { QualityWarning } from '../../types/api';
import { AlertCircle, AlertTriangle, Info } from 'lucide-react';
import { Badge } from '../common/Badge';

interface QualityAlertsBannerProps {
  warnings: QualityWarning[];
}

export const QualityAlertsBanner: React.FC<QualityAlertsBannerProps> = ({ warnings }) => {
  if (!warnings || warnings.length === 0) return null;

  return (
    <div className="space-y-3">
      <div className="flex items-center gap-2">
        <AlertTriangle className="w-4 h-4 text-amber-500" />
        <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-700">
          Data Quality & Integrity Insights ({warnings.length})
        </h3>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        {warnings.map((warn, i) => {
          const isCritical = warn.level === 'critical';
          const isWarning = warn.level === 'warning';

          const icon = isCritical ? (
            <AlertCircle className="w-5 h-5 text-red-500 shrink-0 mt-0.5" />
          ) : isWarning ? (
            <AlertTriangle className="w-5 h-5 text-amber-500 shrink-0 mt-0.5" />
          ) : (
            <Info className="w-5 h-5 text-blue-500 shrink-0 mt-0.5" />
          );

          const borderStyle = isCritical
            ? 'border-red-200 bg-red-50/40'
            : isWarning
            ? 'border-amber-200 bg-amber-50/40'
            : 'border-blue-200 bg-blue-50/40';

          return (
            <div
              key={i}
              className={`p-3.5 rounded-xl border flex items-start gap-3 text-xs ${borderStyle}`}
            >
              {icon}
              <div className="space-y-1.5 flex-1 min-w-0">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-slate-900">{warn.title}</span>
                  <Badge
                    variant={isCritical ? 'error' : isWarning ? 'warning' : 'info'}
                    size="sm"
                  >
                    {warn.code}
                  </Badge>
                </div>
                <p className="text-slate-600 leading-relaxed">{warn.message}</p>
                {warn.affected_columns.length > 0 && (
                  <div className="flex flex-wrap items-center gap-1 pt-1">
                    <span className="text-[11px] text-slate-500">Affected columns:</span>
                    {warn.affected_columns.map((col) => (
                      <span
                        key={col}
                        className="px-1.5 py-0.5 bg-white border border-slate-200 rounded font-mono text-[10px] text-slate-700"
                      >
                        {col}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
