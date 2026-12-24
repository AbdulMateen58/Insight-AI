import React, { useState } from 'react';
import { Filter, X, Calendar, Hash, Tag, RotateCcw, Search, ChevronDown } from 'lucide-react';
import { Button } from '../common/Button';
import { Badge } from '../common/Badge';
import type {
  DashboardFilterOptionsResponse,
  FilterDefinition,
} from '../../types/api';

interface DashboardFilterBarProps {
  filterOptions: DashboardFilterOptionsResponse | null;
  activeFilters: FilterDefinition[];
  totalRows: number;
  filteredRows: number;
  onFilterChange: (filters: FilterDefinition[]) => void;
  onClearFilters: () => void;
  isLoading?: boolean;
}

export const DashboardFilterBar: React.FC<DashboardFilterBarProps> = ({
  filterOptions,
  activeFilters,
  totalRows,
  filteredRows,
  onFilterChange,
  onClearFilters,
  isLoading = false,
}) => {
  const [openDropdown, setOpenDropdown] = useState<string | null>(null);
  const [searchTerm, setSearchTerm] = useState<string>('');

  if (!filterOptions) return null;

  const { date_filters, category_filters, numeric_filters } = filterOptions;
  const hasOptions = date_filters.length > 0 || category_filters.length > 0 || numeric_filters.length > 0;
  if (!hasOptions) return null;

  // Toggle category value in filter list
  const handleToggleCategoryValue = (column: string, val: string) => {
    const existing = activeFilters.find((f) => f.column === column && f.operator === 'in');
    let nextFilters: FilterDefinition[];

    if (!existing) {
      nextFilters = [
        ...activeFilters,
        { column, operator: 'in', value: [val], source_chart_id: null },
      ];
    } else {
      const currentList: string[] = Array.isArray(existing.value) ? existing.value : [String(existing.value)];
      const nextList = currentList.includes(val)
        ? currentList.filter((v) => v !== val)
        : [...currentList, val];

      if (nextList.length === 0) {
        nextFilters = activeFilters.filter((f) => !(f.column === column && f.operator === 'in'));
      } else {
        nextFilters = activeFilters.map((f) =>
          f.column === column && f.operator === 'in' ? { ...f, value: nextList } : f
        );
      }
    }
    onFilterChange(nextFilters);
  };

  // Set date range filter
  const handleDateChange = (column: string, startDate?: string, endDate?: string) => {
    const withoutDate = activeFilters.filter((f) => f.column !== column);
    if (!startDate && !endDate) {
      onFilterChange(withoutDate);
      return;
    }
    const val = [startDate || '', endDate || ''];
    onFilterChange([...withoutDate, { column, operator: 'between', value: val, source_chart_id: null }]);
  };

  // Set numeric range filter
  const handleNumericChange = (column: string, minVal: number, maxVal: number) => {
    const withoutNum = activeFilters.filter((f) => f.column !== column);
    onFilterChange([...withoutNum, { column, operator: 'between', value: [minVal, maxVal], source_chart_id: null }]);
  };

  // Remove individual filter chip
  const handleRemoveFilter = (index: number) => {
    const next = activeFilters.filter((_, idx) => idx !== index);
    onFilterChange(next);
  };

  const isFiltered = activeFilters.length > 0;
  const pct = totalRows > 0 ? ((filteredRows / totalRows) * 100).toFixed(1) : '100';

  return (
    <div className="bg-white rounded-xl border border-slate-200 shadow-xs p-3.5 space-y-3 transition-all">
      <div className="flex flex-wrap items-center justify-between gap-3">
        {/* Left: Filter Controls */}
        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center gap-1.5 text-xs font-bold text-slate-700 uppercase tracking-wider pr-1">
            <Filter className="w-3.5 h-3.5 text-indigo-600" />
            <span>Cross-Filters</span>
            {activeFilters.length > 0 && (
              <Badge variant="indigo" size="sm">
                {activeFilters.length}
              </Badge>
            )}
          </div>

          {/* Category Dropdowns */}
          {category_filters.slice(0, 4).map((cat) => {
            const activeFilter = activeFilters.find((f) => f.column === cat.column && f.operator === 'in');
            const selectedCount = activeFilter && Array.isArray(activeFilter.value) ? activeFilter.value.length : 0;
            const isOpen = openDropdown === cat.column;

            const filteredSamples = cat.sample_values.filter((v) =>
              v.toLowerCase().includes(searchTerm.toLowerCase())
            );

            return (
              <div key={cat.column} className="relative">
                <button
                  type="button"
                  onClick={() => {
                    setOpenDropdown(isOpen ? null : cat.column);
                    setSearchTerm('');
                  }}
                  className={`inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg border transition-colors ${
                    selectedCount > 0
                      ? 'bg-indigo-50 border-indigo-200 text-indigo-700 font-semibold'
                      : 'bg-slate-50 hover:bg-slate-100 border-slate-200 text-slate-700'
                  }`}
                >
                  <Tag className="w-3 h-3 text-slate-400" />
                  <span>{cat.column.replace(/_/g, ' ')}</span>
                  {selectedCount > 0 && (
                    <span className="w-4 h-4 text-[10px] rounded-full bg-indigo-600 text-white flex items-center justify-center font-bold">
                      {selectedCount}
                    </span>
                  )}
                  <ChevronDown className="w-3 h-3 text-slate-400 ml-0.5" />
                </button>

                {isOpen && (
                  <div className="absolute left-0 mt-1.5 w-56 bg-white rounded-xl shadow-lg border border-slate-200 p-2 z-30 space-y-2">
                    <div className="relative">
                      <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-2.5" />
                      <input
                        type="text"
                        placeholder={`Search ${cat.column}...`}
                        value={searchTerm}
                        onChange={(e) => setSearchTerm(e.target.value)}
                        className="w-full text-xs pl-8 pr-2.5 py-1.5 bg-slate-50 border border-slate-200 rounded-md focus:bg-white focus:outline-hidden focus:border-indigo-500"
                        autoFocus
                      />
                    </div>
                    <div className="max-h-48 overflow-y-auto space-y-1 pr-1">
                      {filteredSamples.length === 0 ? (
                        <div className="text-xs text-slate-400 text-center py-2">No values found</div>
                      ) : (
                        filteredSamples.map((val) => {
                          const isSelected =
                            activeFilter &&
                            Array.isArray(activeFilter.value) &&
                            activeFilter.value.includes(val);
                          return (
                            <label
                              key={val}
                              className="flex items-center gap-2 px-2 py-1 text-xs text-slate-700 rounded-md hover:bg-slate-50 cursor-pointer"
                            >
                              <input
                                type="checkbox"
                                checked={isSelected || false}
                                onChange={() => handleToggleCategoryValue(cat.column, val)}
                                className="rounded text-indigo-600 focus:ring-indigo-500 border-slate-300 w-3.5 h-3.5"
                              />
                              <span className="truncate">{val}</span>
                            </label>
                          );
                        })
                      )}
                    </div>
                    <div className="pt-1 border-t border-slate-100 flex justify-between items-center text-[11px]">
                      <button
                        type="button"
                        onClick={() => {
                          const without = activeFilters.filter((f) => !(f.column === cat.column && f.operator === 'in'));
                          onFilterChange(without);
                        }}
                        className="text-slate-500 hover:text-slate-700"
                      >
                        Deselect all
                      </button>
                      <button
                        type="button"
                        onClick={() => setOpenDropdown(null)}
                        className="text-indigo-600 font-medium hover:text-indigo-700"
                      >
                        Done
                      </button>
                    </div>
                  </div>
                )}
              </div>
            );
          })}

          {/* Date Filter Picker */}
          {date_filters.slice(0, 1).map((dateOpt) => {
            const activeDate = activeFilters.find((f) => f.column === dateOpt.column && f.operator === 'between');
            const [curStart, curEnd] = (activeDate && Array.isArray(activeDate.value) ? activeDate.value : ['', '']) as [string, string];

            return (
              <div key={dateOpt.column} className="flex items-center gap-1.5 bg-slate-50 border border-slate-200 px-2.5 py-1 rounded-lg text-xs">
                <Calendar className="w-3.5 h-3.5 text-slate-400" />
                <span className="font-medium text-slate-600 capitalize">{dateOpt.column}:</span>
                <input
                  type="date"
                  min={dateOpt.min_date || undefined}
                  max={dateOpt.max_date || undefined}
                  value={curStart || ''}
                  onChange={(e) => handleDateChange(dateOpt.column, e.target.value, curEnd)}
                  className="bg-white border border-slate-200 rounded px-1.5 py-0.5 text-xs text-slate-800 focus:outline-hidden focus:border-indigo-500"
                />
                <span className="text-slate-400">to</span>
                <input
                  type="date"
                  min={dateOpt.min_date || undefined}
                  max={dateOpt.max_date || undefined}
                  value={curEnd || ''}
                  onChange={(e) => handleDateChange(dateOpt.column, curStart, e.target.value)}
                  className="bg-white border border-slate-200 rounded px-1.5 py-0.5 text-xs text-slate-800 focus:outline-hidden focus:border-indigo-500"
                />
              </div>
            );
          })}

          {/* Numeric Range Filter */}
          {numeric_filters.slice(0, 1).map((numOpt) => {
            const activeNum = activeFilters.find((f) => f.column === numOpt.column && f.operator === 'between');
            const [curMin, curMax] = (activeNum && Array.isArray(activeNum.value)
              ? activeNum.value
              : [numOpt.min_value, numOpt.max_value]) as [number, number];

            return (
              <div key={numOpt.column} className="flex items-center gap-1.5 bg-slate-50 border border-slate-200 px-2.5 py-1 rounded-lg text-xs">
                <Hash className="w-3.5 h-3.5 text-slate-400" />
                <span className="font-medium text-slate-600 capitalize">{numOpt.column}:</span>
                <input
                  type="number"
                  min={numOpt.min_value}
                  max={numOpt.max_value}
                  value={curMin}
                  onChange={(e) => handleNumericChange(numOpt.column, Number(e.target.value), curMax)}
                  className="w-16 bg-white border border-slate-200 rounded px-1.5 py-0.5 text-xs text-slate-800 focus:outline-hidden focus:border-indigo-500"
                />
                <span className="text-slate-400">-</span>
                <input
                  type="number"
                  min={numOpt.min_value}
                  max={numOpt.max_value}
                  value={curMax}
                  onChange={(e) => handleNumericChange(numOpt.column, curMin, Number(e.target.value))}
                  className="w-16 bg-white border border-slate-200 rounded px-1.5 py-0.5 text-xs text-slate-800 focus:outline-hidden focus:border-indigo-500"
                />
              </div>
            );
          })}
        </div>

        {/* Right: Reset Action & Row Count Status */}
        <div className="flex items-center gap-3">
          <div className="text-xs text-slate-500 font-medium">
            Showing <strong className="text-slate-900 font-semibold">{filteredRows.toLocaleString()}</strong> of{' '}
            <span>{totalRows.toLocaleString()}</span> rows ({pct}%)
          </div>
          {isFiltered && (
            <Button
              variant="secondary"
              size="sm"
              onClick={onClearFilters}
              disabled={isLoading}
              className="text-xs py-1 px-2.5 text-slate-600 hover:text-slate-900 gap-1"
            >
              <RotateCcw className="w-3 h-3 text-slate-500" />
              <span>Reset All</span>
            </Button>
          )}
        </div>
      </div>

      {/* Active Filter Badges */}
      {isFiltered && (
        <div className="flex flex-wrap items-center gap-1.5 pt-1 border-t border-slate-100">
          <span className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider">Active:</span>
          {activeFilters.map((af, idx) => {
            let label = '';
            if (af.operator === 'in' && Array.isArray(af.value)) {
              label = `${af.column}: ${af.value.join(', ')}`;
            } else if (af.operator === 'between' && Array.isArray(af.value)) {
              label = `${af.column}: ${af.value[0]} → ${af.value[1]}`;
            } else {
              label = `${af.column} ${af.operator} ${String(af.value)}`;
            }

            return (
              <span
                key={`${af.column}-${idx}`}
                className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs bg-indigo-50 border border-indigo-100 text-indigo-700 font-medium"
              >
                <span className="truncate max-w-[200px]">{label}</span>
                <button
                  type="button"
                  onClick={() => handleRemoveFilter(idx)}
                  className="text-indigo-400 hover:text-indigo-600 rounded-full p-0.5 transition-colors cursor-pointer"
                  title="Remove filter"
                >
                  <X className="w-3 h-3" />
                </button>
              </span>
            );
          })}
        </div>
      )}
    </div>
  );
};
