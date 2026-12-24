import React, { useState } from 'react';
import {
  Sparkles,
  X,
  RotateCcw,
  Sliders,
  CheckCircle2,
  AlertTriangle,
  Send,
  Box,
} from 'lucide-react';
import { Button } from '../common/Button';
import { Badge } from '../common/Badge';
import { api, parseApiError } from '../../services/api';
import type {
  ChartboardEditOperation,
  DashboardConfig,
  DatasetMeta,
} from '../../types/api';

interface ChartboardDrawerProps {
  isOpen: boolean;
  onClose: () => void;
  dashboard: DashboardConfig;
  dataset: DatasetMeta;
  onDashboardUpdated: (updated: DashboardConfig) => void;
}

export const ChartboardDrawer: React.FC<ChartboardDrawerProps> = ({
  isOpen,
  onClose,
  dashboard,
  dataset,
  onDashboardUpdated,
}) => {
  const [activeTab, setActiveTab] = useState<'ai' | 'manual'>('ai');
  const [selectedChartId, setSelectedChartId] = useState<string>(
    dashboard.charts[0]?.id || ''
  );
  const [instruction, setInstruction] = useState<string>('');
  const [isInterpreting, setIsInterpreting] = useState<boolean>(false);
  const [isApplying, setIsApplying] = useState<boolean>(false);
  const [isUndoing, setIsUndoing] = useState<boolean>(false);
  const [proposedOp, setProposedOp] = useState<ChartboardEditOperation | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [canUndo, setCanUndo] = useState<boolean>(false);

  // Manual GUI Form State
  const targetChart = dashboard.charts.find((c) => c.id === selectedChartId) || dashboard.charts[0];
  const [manualType, setManualType] = useState<string>(targetChart?.chart_type || 'bar');
  const [manualTitle, setManualTitle] = useState<string>(targetChart?.title || '');
  const [manualX, setManualX] = useState<string>(targetChart?.x_column || '');
  const [manualY, setManualY] = useState<string>(targetChart?.y_column || '');
  const [manualZ, setManualZ] = useState<string>(targetChart?.z_column || '');
  const [manualAgg, setManualAgg] = useState<string>(targetChart?.aggregation || 'sum');
  const [manualColor, setManualColor] = useState<string>(targetChart?.color_column || '');
  const [manualSort, setManualSort] = useState<string>(targetChart?.sort_order || 'none');

  // Sync form when targetChart changes
  const handleSelectChart = (id: string) => {
    setSelectedChartId(id);
    const c = dashboard.charts.find((ch) => ch.id === id);
    if (c) {
      setManualType(c.chart_type);
      setManualTitle(c.title);
      setManualX(c.x_column || '');
      setManualY(c.y_column || '');
      setManualZ(c.z_column || '');
      setManualAgg(c.aggregation || 'sum');
      setManualColor(c.color_column || '');
      setManualSort(c.sort_order || 'none');
      setProposedOp(null);
      setErrorMessage(null);
    }
  };

  if (!isOpen) return null;

  const numericCols = dataset.columns.filter((c) =>
    ['integer', 'float'].includes(c.inferred_type.toLowerCase())
  );
  const allCols = dataset.columns;

  const quickPrompts = [
    'Change this bar chart to a line chart',
    'Use a 3D scatter plot with three numeric metrics',
    'Sort categories from highest to lowest',
    'Change title to Top Performing Categories',
    'Compute average instead of total sum',
  ];

  // Submit Natural Language Instruction for Interpretation
  const handleInterpret = async (textToInterpret?: string) => {
    const queryText = textToInterpret || instruction;
    if (!queryText.trim()) return;

    setIsInterpreting(true);
    setErrorMessage(null);
    setProposedOp(null);
    setSuccessMessage(null);

    try {
      const res = await api.interpretChartboardInstruction(
        dashboard.id,
        queryText,
        selectedChartId
      );
      setProposedOp(res.operation);
      setCanUndo(res.can_undo);
    } catch (err) {
      const formatted = parseApiError(err);
      setErrorMessage(formatted.message);
    } finally {
      setIsInterpreting(false);
    }
  };

  // Apply interpreted operation
  const handleApply = async () => {
    if (!proposedOp || !proposedOp.is_valid) return;

    setIsApplying(true);
    setErrorMessage(null);
    try {
      const updated = await api.applyChartboardOperation(dashboard.id, proposedOp);
      onDashboardUpdated(updated);
      setSuccessMessage('Dashboard updated successfully!');
      setProposedOp(null);
      setInstruction('');
      setCanUndo(true);
    } catch (err) {
      const formatted = parseApiError(err);
      setErrorMessage(formatted.message);
    } finally {
      setIsApplying(false);
    }
  };

  // Apply direct GUI configuration
  const handleApplyManual = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!targetChart) return;

    setIsApplying(true);
    setErrorMessage(null);
    try {
      const op: ChartboardEditOperation = {
        target_chart_id: targetChart.id,
        target_chart_title: targetChart.title,
        operation_type: manualType === 'scatter3d' ? 'enable_3d' : 'change_chart_type',
        proposed_changes: {
          chart_type: manualType,
          title: manualTitle,
          x_column: manualX || null,
          y_column: manualY || null,
          z_column: manualType === 'scatter3d' ? manualZ || null : null,
          aggregation: manualAgg,
          color_column: manualColor || null,
          sort_order: manualSort,
        },
        explanation: `Update chart configuration directly to ${manualType} view.`,
        is_valid: true,
      };

      const updated = await api.applyChartboardOperation(dashboard.id, op);
      onDashboardUpdated(updated);
      setSuccessMessage('Chart settings updated successfully!');
      setCanUndo(true);
    } catch (err) {
      const formatted = parseApiError(err);
      setErrorMessage(formatted.message);
    } finally {
      setIsApplying(false);
    }
  };

  // Undo latest change
  const handleUndo = async () => {
    setIsUndoing(true);
    setErrorMessage(null);
    try {
      const res = await api.undoDashboardEdit(dashboard.id);
      if (res.success && res.restored_dashboard) {
        onDashboardUpdated(res.restored_dashboard);
        setSuccessMessage('Restored previous configuration!');
        setCanUndo(res.history_depth > 0);
      } else {
        setErrorMessage(res.message);
        setCanUndo(false);
      }
    } catch (err) {
      const formatted = parseApiError(err);
      setErrorMessage(formatted.message);
    } finally {
      setIsUndoing(false);
    }
  };

  return (
    <div className="fixed inset-y-0 right-0 z-50 w-full max-w-md bg-white shadow-2xl border-l border-slate-200 flex flex-col animate-in slide-in-from-right duration-200">
      {/* Drawer Header */}
      <div className="p-4 border-b border-slate-100 flex items-center justify-between bg-slate-50/75">
        <div className="flex items-center gap-2">
          <div className="p-2 rounded-lg bg-indigo-50 text-indigo-600">
            <Sparkles className="w-4 h-4" />
          </div>
          <div>
            <h3 className="text-sm font-bold text-slate-900">Chartboard Editor</h3>
            <p className="text-xs text-slate-500">Natural language and direct chart controls</p>
          </div>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="p-1.5 text-slate-400 hover:text-slate-600 rounded-lg hover:bg-slate-200/50 transition-colors cursor-pointer"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      {/* Target Chart Picker & Mode Tabs */}
      <div className="p-4 border-b border-slate-100 bg-white space-y-3">
        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">
            Target Chart:
          </label>
          <select
            value={selectedChartId}
            onChange={(e) => handleSelectChart(e.target.value)}
            className="w-full text-xs font-medium bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-2 text-slate-800 focus:outline-hidden focus:border-indigo-500 focus:bg-white"
          >
            {dashboard.charts.map((c) => (
              <option key={c.id} value={c.id}>
                {c.title} ({c.chart_type})
              </option>
            ))}
          </select>
        </div>

        {/* Mode Switcher Tabs */}
        <div className="flex bg-slate-100 p-1 rounded-lg">
          <button
            type="button"
            onClick={() => setActiveTab('ai')}
            className={`flex-1 py-1.5 text-xs font-medium rounded-md transition-all flex items-center justify-center gap-1.5 cursor-pointer ${
              activeTab === 'ai'
                ? 'bg-white text-indigo-600 shadow-xs font-semibold'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Sparkles className="w-3.5 h-3.5" />
            <span>Natural Language</span>
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('manual')}
            className={`flex-1 py-1.5 text-xs font-medium rounded-md transition-all flex items-center justify-center gap-1.5 cursor-pointer ${
              activeTab === 'manual'
                ? 'bg-white text-indigo-600 shadow-xs font-semibold'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Sliders className="w-3.5 h-3.5" />
            <span>Direct Settings</span>
          </button>
        </div>
      </div>

      {/* Drawer Body */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {/* Feedback Notifications */}
        {errorMessage && (
          <div className="p-3 bg-rose-50 border border-rose-200 rounded-lg flex items-start gap-2 text-xs text-rose-700">
            <AlertTriangle className="w-4 h-4 text-rose-500 shrink-0 mt-0.5" />
            <span>{errorMessage}</span>
          </div>
        )}
        {successMessage && (
          <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-lg flex items-start gap-2 text-xs text-emerald-700">
            <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0 mt-0.5" />
            <span>{successMessage}</span>
          </div>
        )}

        {/* Tab 1: Natural Language AI Editor */}
        {activeTab === 'ai' && (
          <div className="space-y-4">
            <div className="space-y-2">
              <label className="block text-xs font-semibold text-slate-700">
                Instruction:
              </label>
              <div className="relative">
                <textarea
                  rows={3}
                  value={instruction}
                  onChange={(e) => setInstruction(e.target.value)}
                  placeholder="e.g. Change this bar chart to a line chart, sort highest to lowest, or use a 3D scatter plot..."
                  className="w-full text-xs p-2.5 bg-slate-50 border border-slate-200 rounded-lg focus:bg-white focus:outline-hidden focus:border-indigo-500 transition-colors"
                />
                <Button
                  variant="primary"
                  size="sm"
                  onClick={() => handleInterpret()}
                  isLoading={isInterpreting}
                  disabled={!instruction.trim() || isInterpreting}
                  className="absolute right-2 bottom-2 text-xs py-1 px-2.5 gap-1"
                >
                  <Send className="w-3 h-3" />
                  <span>Interpret</span>
                </Button>
              </div>
            </div>

            {/* Quick Prompt Chips */}
            <div className="space-y-1.5">
              <span className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider">
                Quick Actions:
              </span>
              <div className="flex flex-wrap gap-1.5">
                {quickPrompts.map((p) => (
                  <button
                    key={p}
                    type="button"
                    onClick={() => {
                      setInstruction(p);
                      handleInterpret(p);
                    }}
                    className="text-[11px] bg-slate-50 hover:bg-indigo-50 hover:text-indigo-600 hover:border-indigo-200 border border-slate-200 rounded-md px-2 py-1 text-slate-600 text-left transition-colors cursor-pointer"
                  >
                    {p}
                  </button>
                ))}
              </div>
            </div>

            {/* Proposed Edit Preview Card */}
            {proposedOp && (
              <div className={`p-3.5 rounded-xl border space-y-3 ${
                proposedOp.is_valid
                  ? 'bg-slate-50 border-indigo-200'
                  : 'bg-rose-50/50 border-rose-200'
              }`}>
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-1.5">
                    <Badge variant={proposedOp.is_valid ? 'indigo' : 'error'} size="sm">
                      {proposedOp.operation_type.replace(/_/g, ' ')}
                    </Badge>
                    <span className="text-xs font-semibold text-slate-700">
                      {proposedOp.target_chart_title}
                    </span>
                  </div>
                  <Badge variant={proposedOp.is_valid ? 'success' : 'error'} size="sm">
                    {proposedOp.is_valid ? 'Valid Mutation' : 'Incompatible'}
                  </Badge>
                </div>

                <p className="text-xs text-slate-700 leading-relaxed font-medium">
                  {proposedOp.explanation}
                </p>

                {/* Validation Error details & Alternative suggestion */}
                {!proposedOp.is_valid && (
                  <div className="p-2.5 bg-rose-50 border border-rose-100 rounded-lg space-y-1 text-xs text-rose-700">
                    <div className="font-semibold">{proposedOp.validation_error}</div>
                    {proposedOp.alternative_suggestion && (
                      <div className="text-slate-600 text-[11px]">
                        <strong>Suggestion:</strong> {proposedOp.alternative_suggestion}
                      </div>
                    )}
                  </div>
                )}

                {/* Proposed Changes Diff View */}
                {proposedOp.is_valid && Object.keys(proposedOp.proposed_changes).length > 0 && (
                  <div className="p-2.5 bg-white border border-slate-200 rounded-lg space-y-1 text-xs font-mono">
                    {Object.entries(proposedOp.proposed_changes).map(([k, v]) => (
                      <div key={k} className="flex items-center justify-between text-[11px]">
                        <span className="text-slate-500">{k}:</span>
                        <span className="text-indigo-600 font-semibold">{String(v)}</span>
                      </div>
                    ))}
                  </div>
                )}

                {/* Actions */}
                <div className="flex items-center gap-2 pt-1">
                  {proposedOp.is_valid ? (
                    <>
                      <Button
                        variant="primary"
                        size="sm"
                        onClick={handleApply}
                        isLoading={isApplying}
                        className="flex-1 text-xs py-1.5 gap-1.5"
                      >
                        <CheckCircle2 className="w-3.5 h-3.5" />
                        <span>Apply Change</span>
                      </Button>
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => setProposedOp(null)}
                        className="text-xs py-1.5 px-3"
                      >
                        Cancel
                      </Button>
                    </>
                  ) : (
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => setProposedOp(null)}
                      className="w-full text-xs py-1.5"
                    >
                      Dismiss
                    </Button>
                  )}
                </div>
              </div>
            )}
          </div>
        )}

        {/* Tab 2: Direct GUI Chart Configuration Form */}
        {activeTab === 'manual' && targetChart && (
          <form onSubmit={handleApplyManual} className="space-y-3.5 text-xs">
            <div>
              <label className="block font-semibold text-slate-700 mb-1">Chart Type:</label>
              <select
                value={manualType}
                onChange={(e) => setManualType(e.target.value)}
                className="w-full bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 text-slate-800 focus:bg-white focus:outline-hidden focus:border-indigo-500 font-medium"
              >
                <option value="bar">Bar Chart</option>
                <option value="line">Line Chart</option>
                <option value="pie">Donut / Pie Chart</option>
                <option value="scatter">2D Scatter Plot</option>
                <option value="scatter3d">3D Scatter Plot (scatter3d)</option>
                <option value="histogram">Histogram</option>
                <option value="table">Table View</option>
              </select>
            </div>

            <div>
              <label className="block font-semibold text-slate-700 mb-1">Card Title:</label>
              <input
                type="text"
                value={manualTitle}
                onChange={(e) => setManualTitle(e.target.value)}
                className="w-full bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 text-slate-800 focus:bg-white focus:outline-hidden focus:border-indigo-500"
              />
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block font-semibold text-slate-700 mb-1">X-Axis:</label>
                <select
                  value={manualX}
                  onChange={(e) => setManualX(e.target.value)}
                  className="w-full bg-slate-50 border border-slate-200 rounded-lg px-2 py-1.5 text-slate-800 focus:bg-white focus:outline-hidden focus:border-indigo-500 font-medium"
                >
                  <option value="">(None)</option>
                  {allCols.map((c) => (
                    <option key={c.name} value={c.name}>
                      {c.name}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block font-semibold text-slate-700 mb-1">Y-Axis (Metric):</label>
                <select
                  value={manualY}
                  onChange={(e) => setManualY(e.target.value)}
                  className="w-full bg-slate-50 border border-slate-200 rounded-lg px-2 py-1.5 text-slate-800 focus:bg-white focus:outline-hidden focus:border-indigo-500 font-medium"
                >
                  <option value="">(None)</option>
                  {allCols.map((c) => (
                    <option key={c.name} value={c.name}>
                      {c.name}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {/* 3D Z-Axis Selector - Only visible when 3D Scatter is selected */}
            {manualType === 'scatter3d' && (
              <div className="p-2.5 bg-indigo-50/70 border border-indigo-200 rounded-lg space-y-1">
                <div className="flex items-center gap-1.5 text-indigo-700 font-bold text-xs">
                  <Box className="w-3.5 h-3.5" />
                  <span>3D Z-Axis Metric</span>
                </div>
                <select
                  value={manualZ}
                  onChange={(e) => setManualZ(e.target.value)}
                  className="w-full bg-white border border-indigo-200 rounded-md px-2 py-1.5 text-slate-800 focus:outline-hidden focus:border-indigo-500 font-medium"
                >
                  <option value="">Select 3rd Numeric Dimension...</option>
                  {numericCols.map((c) => (
                    <option key={c.name} value={c.name}>
                      {c.name} ({c.inferred_type})
                    </option>
                  ))}
                </select>
              </div>
            )}

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Aggregation:</label>
                <select
                  value={manualAgg}
                  onChange={(e) => setManualAgg(e.target.value)}
                  className="w-full bg-slate-50 border border-slate-200 rounded-lg px-2 py-1.5 text-slate-800 focus:bg-white focus:outline-hidden focus:border-indigo-500 font-medium"
                >
                  <option value="sum">Sum</option>
                  <option value="avg">Average</option>
                  <option value="count">Count</option>
                  <option value="median">Median</option>
                  <option value="min">Minimum</option>
                  <option value="max">Maximum</option>
                </select>
              </div>

              <div>
                <label className="block font-semibold text-slate-700 mb-1">Sort Order:</label>
                <select
                  value={manualSort}
                  onChange={(e) => setManualSort(e.target.value)}
                  className="w-full bg-slate-50 border border-slate-200 rounded-lg px-2 py-1.5 text-slate-800 focus:bg-white focus:outline-hidden focus:border-indigo-500 font-medium"
                >
                  <option value="none">Default</option>
                  <option value="desc">Highest to Lowest (Desc)</option>
                  <option value="asc">Lowest to Highest (Asc)</option>
                </select>
              </div>
            </div>

            <div>
              <label className="block font-semibold text-slate-700 mb-1">Group / Color Dimension:</label>
              <select
                value={manualColor}
                onChange={(e) => setManualColor(e.target.value)}
                className="w-full bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 text-slate-800 focus:bg-white focus:outline-hidden focus:border-indigo-500 font-medium"
              >
                <option value="">(None)</option>
                {allCols.map((c) => (
                  <option key={c.name} value={c.name}>
                    {c.name}
                  </option>
                ))}
              </select>
            </div>

            <Button
              type="submit"
              variant="primary"
              size="sm"
              isLoading={isApplying}
              className="w-full text-xs py-2 gap-1.5 font-semibold mt-2"
            >
              <CheckCircle2 className="w-3.5 h-3.5" />
              <span>Update Chart</span>
            </Button>
          </form>
        )}
      </div>

      {/* Drawer Footer with Undo Action */}
      <div className="p-3.5 border-t border-slate-100 bg-slate-50/75 flex items-center justify-between">
        <Button
          variant="secondary"
          size="sm"
          onClick={handleUndo}
          isLoading={isUndoing}
          disabled={!canUndo || isUndoing}
          className="text-xs py-1.5 px-3 text-slate-600 hover:text-slate-900 gap-1.5"
          title={canUndo ? 'Undo last change' : 'No previous edits to undo'}
        >
          <RotateCcw className="w-3.5 h-3.5 text-slate-500" />
          <span>Undo Last Edit</span>
        </Button>
        <Button
          variant="secondary"
          size="sm"
          onClick={onClose}
          className="text-xs py-1.5 px-3"
        >
          Done
        </Button>
      </div>
    </div>
  );
};
