import React, { useState } from 'react';
import {
  User,
  Sparkles,
  Terminal,
  ChevronDown,
  ChevronUp,
  Table as TableIcon,
  AlertCircle,
  Copy,
  Check,
  Info,
} from 'lucide-react';
import type { ChatMessage } from '../../types/api';
import { Badge } from '../common/Badge';
import { PlotlyChart } from '../visualizations/PlotlyChart';

interface ChatMessageItemProps {
  message: ChatMessage;
  onSelectSuggestion?: (question: string) => void;
}

export const ChatMessageItem: React.FC<ChatMessageItemProps> = ({
  message,
  onSelectSuggestion,
}) => {
  const isUser = message.role === 'user';
  const response = message.response;

  const [showSql, setShowSql] = useState<boolean>(false);
  const [showTable, setShowTable] = useState<boolean>(true);
  const [copiedSql, setCopiedSql] = useState<boolean>(false);

  const handleCopySql = (sqlText: string) => {
    navigator.clipboard.writeText(sqlText);
    setCopiedSql(true);
    setTimeout(() => setCopiedSql(false), 2000);
  };

  if (isUser) {
    return (
      <div className="flex justify-end gap-3 items-start my-4">
        <div className="max-w-[85%] sm:max-w-[70%]">
          <div className="bg-indigo-600 text-white rounded-2xl rounded-tr-xs px-4 py-3 shadow-xs">
            <p className="text-sm font-medium leading-relaxed">{message.content}</p>
          </div>
          <div className="text-[11px] text-slate-400 text-right mt-1 font-mono">
            {message.timestamp}
          </div>
        </div>
        <div className="w-8 h-8 rounded-full bg-indigo-100 flex items-center justify-center text-indigo-600 shrink-0">
          <User className="w-4 h-4" />
        </div>
      </div>
    );
  }

  // Assistant Message
  return (
    <div className="flex gap-3 items-start my-4">
      <div className="w-8 h-8 rounded-full bg-gradient-to-tr from-indigo-600 to-violet-600 flex items-center justify-center text-white shadow-xs shrink-0 mt-1">
        <Sparkles className="w-4 h-4" />
      </div>

      <div className="flex-1 max-w-[95%] sm:max-w-[88%] bg-white rounded-2xl rounded-tl-xs border border-slate-200/90 shadow-xs p-5 space-y-4">
        {/* Status Header */}
        <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-slate-100">
          <div className="flex items-center gap-2">
            <span className="text-xs font-semibold text-slate-800 tracking-wide uppercase">
              InsightAI Analyst
            </span>
            {response && (
              <Badge
                variant={
                  response.status === 'success'
                    ? 'success'
                    : response.status === 'ambiguous'
                    ? 'warning'
                    : 'error'
                }
                size="sm"
              >
                {response.status === 'success'
                  ? 'Computation Verified'
                  : response.status === 'ambiguous'
                  ? 'Clarification Needed'
                  : 'Unsupported Request'}
              </Badge>
            )}
            {response?.aggregation_used && response.aggregation_used !== 'none' && (
              <Badge variant="indigo" size="sm">
                {response.aggregation_used.toUpperCase()}
              </Badge>
            )}
          </div>
          <span className="text-[11px] text-slate-400 font-mono">
            {message.timestamp}
          </span>
        </div>

        {/* Natural Language Explanation Text */}
        <div className="text-sm text-slate-800 leading-relaxed font-normal whitespace-pre-wrap">
          {message.content}
        </div>

        {/* Columns & Aggregation Context Pills */}
        {response && response.columns_used.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5 text-xs text-slate-500">
            <span className="text-slate-400 text-[11px] font-medium">Columns Used:</span>
            {response.columns_used.map((col) => (
              <span
                key={col}
                className="bg-slate-100 text-slate-700 px-2 py-0.5 rounded font-mono text-[11px] border border-slate-200"
              >
                {col}
              </span>
            ))}
          </div>
        )}

        {/* Embedded Interactive Chart (if provided) */}
        {response?.chart && (
          <div className="mt-4 pt-3 border-t border-slate-100">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-semibold text-slate-700">
                Visual Finding ({response.chart.chart_type.toUpperCase()})
              </span>
              <span className="text-[11px] text-slate-400 font-mono">
                Interactive Plotly Canvas
              </span>
            </div>
              <PlotlyChart
                series={response.chart.series}
                title={response.chart.title}
                xLabel={response.chart.x_label}
                yLabel={response.chart.y_label}
                chartType={response.chart.chart_type}
              />
          </div>
        )}

        {/* Tabular Result Dataset (if provided) */}
        {response?.table_data && response.table_data.rows.length > 0 && (
          <div className="mt-3 pt-3 border-t border-slate-100">
            <div className="flex items-center justify-between mb-2">
              <button
                onClick={() => setShowTable((prev) => !prev)}
                className="flex items-center gap-1.5 text-xs font-semibold text-slate-700 hover:text-indigo-600 transition-colors"
              >
                <TableIcon className="w-3.5 h-3.5" />
                <span>Computed Results ({response.table_data.total_rows} records)</span>
                {showTable ? (
                  <ChevronUp className="w-3.5 h-3.5" />
                ) : (
                  <ChevronDown className="w-3.5 h-3.5" />
                )}
              </button>
            </div>

            {showTable && (
              <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white shadow-xs max-h-60">
                <table className="w-full text-left text-xs border-collapse">
                  <thead className="bg-slate-50 text-slate-600 font-semibold border-b border-slate-200 sticky top-0">
                    <tr>
                      {response.table_data.columns.map((col, idx) => (
                        <th key={idx} className="px-3 py-2">
                          {col}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 text-slate-700">
                    {response.table_data.rows.map((row, rIdx) => (
                      <tr key={rIdx} className="hover:bg-slate-50/70">
                        {row.map((cell, cIdx) => (
                          <td key={cIdx} className="px-3 py-1.5 font-mono text-[11px]">
                            {typeof cell === 'number'
                              ? cell.toLocaleString(undefined, { maximumFractionDigits: 3 })
                              : cell !== null && cell !== undefined
                              ? String(cell)
                              : '—'}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}

        {/* Assumptions & Limitations Alerts */}
        {response && (response.assumptions.length > 0 || response.limitations.length > 0) && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-2 text-xs">
            {response.assumptions.length > 0 && (
              <div className="bg-indigo-50/60 border border-indigo-100 rounded-lg p-2.5 space-y-1">
                <div className="flex items-center gap-1.5 text-indigo-800 font-semibold text-[11px]">
                  <Info className="w-3.5 h-3.5 shrink-0" />
                  <span>Analytical Assumptions</span>
                </div>
                <ul className="list-disc list-inside text-indigo-900/80 space-y-0.5 text-[11px]">
                  {response.assumptions.map((item, idx) => (
                    <li key={idx} className="leading-tight">{item}</li>
                  ))}
                </ul>
              </div>
            )}

            {response.limitations.length > 0 && (
              <div className="bg-amber-50/60 border border-amber-100 rounded-lg p-2.5 space-y-1">
                <div className="flex items-center gap-1.5 text-amber-800 font-semibold text-[11px]">
                  <AlertCircle className="w-3.5 h-3.5 shrink-0" />
                  <span>Data Scope & Limitations</span>
                </div>
                <ul className="list-disc list-inside text-amber-900/80 space-y-0.5 text-[11px]">
                  {response.limitations.map((item, idx) => (
                    <li key={idx} className="leading-tight">{item}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}

        {/* Transparent SQL Audit Drawer */}
        {response?.sql_query && (
          <div className="pt-2 border-t border-slate-100">
            <div className="flex items-center justify-between">
              <button
                onClick={() => setShowSql((prev) => !prev)}
                className="flex items-center gap-1.5 text-[11px] font-medium text-slate-500 hover:text-slate-800 transition-colors"
              >
                <Terminal className="w-3.5 h-3.5 text-slate-400" />
                <span>{showSql ? 'Hide DuckDB Query' : 'View Verified SQL Query'}</span>
                {showSql ? (
                  <ChevronUp className="w-3 h-3" />
                ) : (
                  <ChevronDown className="w-3 h-3" />
                )}
              </button>

              {showSql && (
                <button
                  onClick={() => handleCopySql(response.sql_query || '')}
                  className="flex items-center gap-1 text-[11px] text-slate-500 hover:text-indigo-600 transition-colors"
                >
                  {copiedSql ? (
                    <>
                      <Check className="w-3 h-3 text-emerald-600" />
                      <span className="text-emerald-600 font-medium">Copied</span>
                    </>
                  ) : (
                    <>
                      <Copy className="w-3 h-3" />
                      <span>Copy SQL</span>
                    </>
                  )}
                </button>
              )}
            </div>

            {showSql && (
              <div className="mt-2 p-3 bg-slate-900 text-slate-100 rounded-lg font-mono text-xs overflow-x-auto shadow-inner leading-relaxed">
                <code>{response.sql_query}</code>
              </div>
            )}
          </div>
        )}

        {/* Follow-up Question Suggestions */}
        {response && response.follow_up_suggestions.length > 0 && onSelectSuggestion && (
          <div className="pt-3 border-t border-slate-100 space-y-1.5">
            <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wide">
              Suggested Next Steps
            </span>
            <div className="flex flex-wrap gap-1.5">
              {response.follow_up_suggestions.map((sugg, idx) => (
                <button
                  key={idx}
                  onClick={() => onSelectSuggestion(sugg)}
                  className="text-xs bg-slate-50 hover:bg-indigo-50 hover:text-indigo-700 hover:border-indigo-200 border border-slate-200 text-slate-700 px-2.5 py-1 rounded-full transition-all text-left"
                >
                  {sugg}
                </button>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
