import React from 'react';
import { Table as TableIcon } from 'lucide-react';

interface DashboardTableCardProps {
  title: string;
  columns: string[];
  rows: Record<string, unknown>[];
  totalRows?: number;
}

export const DashboardTableCard: React.FC<DashboardTableCardProps> = ({
  title,
  columns,
  rows,
  totalRows,
}) => {
  return (
    <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden flex flex-col h-full">
      <div className="p-4 border-b border-slate-100 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <TableIcon className="w-4 h-4 text-slate-500" />
          <h4 className="text-sm font-bold text-slate-900">{title}</h4>
        </div>
        {totalRows !== undefined && (
          <span className="text-xs text-slate-400">
            Showing top {rows.length} of {totalRows.toLocaleString()} rows
          </span>
        )}
      </div>

      <div className="flex-1 overflow-x-auto min-h-[220px]">
        {rows.length === 0 ? (
          <div className="h-full flex items-center justify-center p-8 text-xs text-slate-400">
            No rows available to display
          </div>
        ) : (
          <table className="w-full text-left text-xs text-slate-700">
            <thead className="bg-slate-50 border-b border-slate-200 text-slate-500 font-semibold uppercase text-[10px] tracking-wider">
              <tr>
                {columns.map((col) => (
                  <th key={col} className="px-3.5 py-2.5 truncate">
                    {col}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {rows.map((row, idx) => (
                <tr key={idx} className="hover:bg-slate-50/60 transition-colors">
                  {columns.map((col) => {
                    const val = row[col];
                    const display =
                      val === null || val === undefined
                        ? '—'
                        : typeof val === 'object'
                        ? JSON.stringify(val)
                        : String(val);
                    return (
                      <td key={col} className="px-3.5 py-2 truncate max-w-[180px]" title={display}>
                        {display}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
};

