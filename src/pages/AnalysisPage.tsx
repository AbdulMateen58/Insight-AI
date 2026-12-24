import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useDatasetContext } from '../context/useDatasetContext';
import { api, parseApiError, triggerBrowserDownload } from '../services/api';
import type { FormattedError } from '../services/api';
import type {
  CorrelationMatrixResponse,
  GroupSummaryResponse,
  TrendAnalysisResponse,
  ForecastResponse,
} from '../types/api';
import { Card } from '../components/common/Card';
import { Badge } from '../components/common/Badge';
import { Button } from '../components/common/Button';
import { StateEmpty } from '../components/common/StateEmpty';
import { StateLoading } from '../components/common/StateLoading';
import { StateError } from '../components/common/StateError';
import { PlotlyChart } from '../components/visualizations/PlotlyChart';
import {
  TrendingUp,
  GitCompare,
  Activity,
  Layers,
  Database,
  AlertTriangle,
  ArrowUpRight,
  ArrowDownRight,
  Minus,
  Download,
} from 'lucide-react';

type AnalysisTab = 'correlation' | 'group' | 'trend' | 'forecast';

export const AnalysisPage: React.FC = () => {
  const navigate = useNavigate();
  const { activeDataset, setActiveDataset, datasets, isLoadingDatasets } = useDatasetContext();
  const currentDataset = activeDataset || (datasets.length > 0 ? datasets[0] : null);

  const [activeTab, setActiveTab] = useState<AnalysisTab>('correlation');

  // Helper column partitions
  const numericColumns = currentDataset?.columns.filter(
    (c) => c.inferred_type === 'integer' || c.inferred_type === 'float' || c.inferred_type === 'numeric'
  ) || [];

  const dateColumns = currentDataset?.columns.filter((c) => {
    const t = c.inferred_type.toLowerCase();
    const n = c.name.toLowerCase();
    return t === 'datetime' || t === 'date' || n.includes('date') || n.includes('time') || n.includes('year') || n.includes('month');
  }) || [];

  const categoricalColumns = currentDataset?.columns.filter(
    (c) => c.inferred_type === 'string' || c.inferred_type === 'boolean' || c.inferred_type === 'category'
  ) || currentDataset?.columns || [];

  const numColNames = numericColumns.map((c) => c.name);
  const catColNames = categoricalColumns.map((c) => c.name);
  const dateColNames = dateColumns.map((c) => c.name);

  // Synchronize state when dataset switches
  const [prevDatasetId, setPrevDatasetId] = useState<string | undefined>(currentDataset?.id);

  // --- Correlation State ---
  const [corrMethod, setCorrMethod] = useState<'pearson' | 'spearman'>('pearson');
  const [selectedCorrCols, setSelectedCorrCols] = useState<string[]>(numColNames);
  const [corrData, setCorrData] = useState<CorrelationMatrixResponse | null>(null);
  const [isLoadingCorr, setIsLoadingCorr] = useState<boolean>(false);
  const [corrError, setCorrError] = useState<FormattedError | null>(null);

  // --- Group Summary State ---
  const [groupCol, setGroupCol] = useState<string>(catColNames[0] || '');
  const [groupTargetCol, setGroupTargetCol] = useState<string>(numColNames[0] || '');
  const [groupData, setGroupData] = useState<GroupSummaryResponse | null>(null);
  const [isLoadingGroup, setIsLoadingGroup] = useState<boolean>(false);
  const [groupError, setGroupError] = useState<FormattedError | null>(null);

  // --- Trend Analysis State ---
  const [trendDateCol, setTrendDateCol] = useState<string>(dateColNames[0] || '');
  const [trendTargetCol, setTrendTargetCol] = useState<string>(numColNames[0] || '');
  const [trendGranularity, setTrendGranularity] = useState<string>('month');
  const [trendData, setTrendData] = useState<TrendAnalysisResponse | null>(null);
  const [isLoadingTrend, setIsLoadingTrend] = useState<boolean>(false);
  const [trendError, setTrendError] = useState<FormattedError | null>(null);

  // --- Forecast State ---
  const [foreDateCol, setForeDateCol] = useState<string>(dateColNames[0] || '');
  const [foreTargetCol, setForeTargetCol] = useState<string>(numColNames[0] || '');
  const [foreHorizon, setForeHorizon] = useState<number>(6);
  const [foreGranularity, setForeGranularity] = useState<string>('month');
  const [foreModelType, setForeModelType] = useState<string>('holt_linear');
  const [foreHoldout, setForeHoldout] = useState<number>(3);
  const [foreData, setForeData] = useState<ForecastResponse | null>(null);
  const [isLoadingFore, setIsLoadingFore] = useState<boolean>(false);
  const [foreError, setForeError] = useState<FormattedError | null>(null);

  // Adjust state during render if dataset ID changed
  if (currentDataset?.id !== prevDatasetId) {
    setPrevDatasetId(currentDataset?.id);
    setSelectedCorrCols(numColNames);
    setGroupCol(catColNames[0] || '');
    setGroupTargetCol(numColNames[0] || '');
    setTrendDateCol(dateColNames[0] || '');
    setTrendTargetCol(numColNames[0] || '');
    setForeDateCol(dateColNames[0] || '');
    setForeTargetCol(numColNames[0] || '');
    setCorrData(null);
    setGroupData(null);
    setTrendData(null);
    setForeData(null);
    setCorrError(null);
    setGroupError(null);
    setTrendError(null);
    setForeError(null);
  }

  // Execute Correlation Analysis
  const handleRunCorrelation = async () => {
    if (!currentDataset) return;
    setIsLoadingCorr(true);
    setCorrError(null);
    try {
      const res = await api.getCorrelationMatrix(currentDataset.id, {
        method: corrMethod,
        columns: selectedCorrCols.length >= 2 ? selectedCorrCols : undefined,
      });
      setCorrData(res);
    } catch (err) {
      setCorrError(parseApiError(err));
    } finally {
      setIsLoadingCorr(false);
    }
  };

  // Execute Group Summary
  const handleRunGroupSummary = async () => {
    if (!currentDataset || !groupCol || !groupTargetCol) return;
    setIsLoadingGroup(true);
    setGroupError(null);
    try {
      const res = await api.getGroupSummary(currentDataset.id, {
        group_column: groupCol,
        target_column: groupTargetCol,
      });
      setGroupData(res);
    } catch (err) {
      setGroupError(parseApiError(err));
    } finally {
      setIsLoadingGroup(false);
    }
  };

  // Execute Trend Analysis
  const handleRunTrend = async () => {
    if (!currentDataset || !trendDateCol || !trendTargetCol) return;
    setIsLoadingTrend(true);
    setTrendError(null);
    try {
      const res = await api.getTrendAnalysis(currentDataset.id, {
        date_column: trendDateCol,
        target_column: trendTargetCol,
        time_granularity: trendGranularity,
      });
      setTrendData(res);
    } catch (err) {
      setTrendError(parseApiError(err));
    } finally {
      setIsLoadingTrend(false);
    }
  };

  // Execute Forecasting
  const handleRunForecast = async () => {
    if (!currentDataset || !foreDateCol || !foreTargetCol) return;
    setIsLoadingFore(true);
    setForeError(null);
    try {
      const res = await api.getForecast(currentDataset.id, {
        date_column: foreDateCol,
        target_column: foreTargetCol,
        horizon: foreHorizon,
        time_granularity: foreGranularity,
        model_type: foreModelType,
        holdout_periods: foreHoldout,
      });
      setForeData(res);
    } catch (err) {
      setForeError(parseApiError(err));
    } finally {
      setIsLoadingFore(false);
    }
  };

  if (isLoadingDatasets) {
    return <StateLoading title="Loading datasets..." subtitle="Retrieving active dataset..." />;
  }

  if (!currentDataset) {
    return (
      <div className="space-y-6">
        <div className="pb-2 border-b border-slate-200">
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight">Statistical Analysis & Trends</h1>
          <p className="text-sm text-slate-500 mt-1">Correlation matrices, hypothesis testing, and forecasting.</p>
        </div>
        <Card>
          <StateEmpty
            icon={<Database className="w-8 h-8 text-slate-400" />}
            title="No Datasets Available"
            description="Upload a CSV or Excel dataset to perform advanced statistical computations."
            actionLabel="Upload Dataset"
            onAction={() => navigate('/datasets')}
          />
        </Card>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pb-2 border-b border-slate-200">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-bold text-slate-900 tracking-tight">Advanced Analytics</h1>
            <Badge variant="indigo" size="md">Phase 6 Active</Badge>
          </div>
          <p className="text-sm text-slate-500 mt-1">
            Inferential statistical tests, pairwise correlation matrices, OLS trend trajectories, and out-of-time forecasting.
          </p>
        </div>

        {/* Dataset selector */}
        {datasets.length > 1 && (
          <div className="flex items-center gap-2">
            <label htmlFor="dataset-select" className="text-xs font-semibold text-slate-600">
              Active Dataset:
            </label>
            <select
              id="dataset-select"
              value={currentDataset.id}
              onChange={(e) => {
                const ds = datasets.find((d) => d.id === e.target.value);
                if (ds) setActiveDataset(ds);
              }}
              className="text-xs border border-slate-200 rounded-lg px-2.5 py-1.5 bg-white text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
            >
              {datasets.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name} ({d.row_count.toLocaleString()} rows)
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      {/* Navigation Tabs */}
      <div className="flex items-center gap-2 border-b border-slate-200 pb-px overflow-x-auto">
        <button
          onClick={() => setActiveTab('correlation')}
          className={`flex items-center gap-2 px-4 py-2.5 text-sm font-medium border-b-2 whitespace-nowrap transition-colors ${
            activeTab === 'correlation'
              ? 'border-indigo-600 text-indigo-600'
              : 'border-transparent text-slate-600 hover:text-slate-900 hover:border-slate-300'
          }`}
        >
          <Layers className="w-4 h-4" />
          Correlation Analysis
        </button>

        <button
          onClick={() => setActiveTab('group')}
          className={`flex items-center gap-2 px-4 py-2.5 text-sm font-medium border-b-2 whitespace-nowrap transition-colors ${
            activeTab === 'group'
              ? 'border-indigo-600 text-indigo-600'
              : 'border-transparent text-slate-600 hover:text-slate-900 hover:border-slate-300'
          }`}
        >
          <GitCompare className="w-4 h-4" />
          Group Summaries & Hypothesis Tests
        </button>

        <button
          onClick={() => setActiveTab('trend')}
          className={`flex items-center gap-2 px-4 py-2.5 text-sm font-medium border-b-2 whitespace-nowrap transition-colors ${
            activeTab === 'trend'
              ? 'border-indigo-600 text-indigo-600'
              : 'border-transparent text-slate-600 hover:text-slate-900 hover:border-slate-300'
          }`}
        >
          <TrendingUp className="w-4 h-4" />
          Chronological Trends
        </button>

        <button
          onClick={() => setActiveTab('forecast')}
          className={`flex items-center gap-2 px-4 py-2.5 text-sm font-medium border-b-2 whitespace-nowrap transition-colors ${
            activeTab === 'forecast'
              ? 'border-indigo-600 text-indigo-600'
              : 'border-transparent text-slate-600 hover:text-slate-900 hover:border-slate-300'
          }`}
        >
          <Activity className="w-4 h-4" />
          Time-Series Forecasting
        </button>
      </div>

      {/* ========================================================================= */}
      {/* TAB 1: CORRELATION ANALYSIS */}
      {/* ========================================================================= */}
      {activeTab === 'correlation' && (
        <div className="space-y-6">
          <Card
            title="Correlation Matrix Configuration"
            subtitle="Analyze pairwise association strength, direction, and two-tailed statistical significance."
          >
            <div className="space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {/* Method selector */}
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Correlation Method
                  </label>
                  <div className="flex items-center gap-4">
                    <label className="flex items-center gap-2 text-xs text-slate-700 cursor-pointer">
                      <input
                        type="radio"
                        name="corrMethod"
                        value="pearson"
                        checked={corrMethod === 'pearson'}
                        onChange={() => setCorrMethod('pearson')}
                        className="text-indigo-600 focus:ring-indigo-500"
                      />
                      <span>Pearson (Linear parametric)</span>
                    </label>
                    <label className="flex items-center gap-2 text-xs text-slate-700 cursor-pointer">
                      <input
                        type="radio"
                        name="corrMethod"
                        value="spearman"
                        checked={corrMethod === 'spearman'}
                        onChange={() => setCorrMethod('spearman')}
                        className="text-indigo-600 focus:ring-indigo-500"
                      />
                      <span>Spearman (Monotonic rank)</span>
                    </label>
                  </div>
                </div>

                {/* Column Selection Shortcuts */}
                <div>
                  <div className="flex items-center justify-between mb-1">
                    <label className="block text-xs font-semibold text-slate-700">
                      Numeric Columns ({selectedCorrCols.length}/{numericColumns.length} selected)
                    </label>
                    <div className="flex items-center gap-2 text-xs">
                      <button
                        type="button"
                        onClick={() => setSelectedCorrCols(numericColumns.map((c) => c.name))}
                        className="text-indigo-600 hover:underline"
                      >
                        Select All
                      </button>
                      <span className="text-slate-300">|</span>
                      <button
                        type="button"
                        onClick={() => setSelectedCorrCols([])}
                        className="text-slate-500 hover:underline"
                      >
                        Deselect All
                      </button>
                    </div>
                  </div>

                  <div className="flex flex-wrap gap-2 max-h-32 overflow-y-auto p-2 border border-slate-200 rounded-lg bg-slate-50">
                    {numericColumns.length === 0 ? (
                      <p className="text-xs text-slate-400">No numeric columns found in this dataset.</p>
                    ) : (
                      numericColumns.map((col) => {
                        const isChecked = selectedCorrCols.includes(col.name);
                        return (
                          <label
                            key={col.name}
                            className={`flex items-center gap-1.5 text-xs px-2.5 py-1 rounded-md border cursor-pointer select-none transition-colors ${
                              isChecked
                                ? 'bg-indigo-50 border-indigo-200 text-indigo-900 font-medium'
                                : 'bg-white border-slate-200 text-slate-600 hover:bg-slate-100'
                            }`}
                          >
                            <input
                              type="checkbox"
                              checked={isChecked}
                              onChange={(e) => {
                                if (e.target.checked) {
                                  setSelectedCorrCols([...selectedCorrCols, col.name]);
                                } else {
                                  setSelectedCorrCols(selectedCorrCols.filter((c) => c !== col.name));
                                }
                              }}
                              className="rounded text-indigo-600 focus:ring-indigo-500 text-xs"
                            />
                            {col.name}
                          </label>
                        );
                      })
                    )}
                  </div>
                </div>
              </div>

              <div className="flex justify-end pt-2 border-t border-slate-100">
                <Button
                  onClick={handleRunCorrelation}
                  isLoading={isLoadingCorr}
                  disabled={numericColumns.length < 2 || selectedCorrCols.length < 2}
                  icon={<Layers className="w-4 h-4" />}
                >
                  Compute Correlation Matrix
                </Button>
              </div>
            </div>
          </Card>

          {corrError && (
            <StateError
              title="Correlation Analysis Error"
              message={corrError.message}
              onRetry={handleRunCorrelation}
            />
          )}

          {corrData && (
            <div className="space-y-6">
              {/* Heatmap visualization */}
              {corrData.chart && (
                <Card title="Correlation Matrix Heatmap">
                  <div className="h-96">
                    <PlotlyChart
                      series={corrData.chart.series}
                      title={corrData.chart.title}
                      chartType={corrData.chart.chart_type}
                      className="h-full"
                    />
                  </div>
                </Card>
              )}

              {/* Pairwise Rankings Table */}
              <Card
                title="Top Pairwise Correlations"
                subtitle={`Ranked associations for ${corrData.observations_count.toLocaleString()} complete observations`}
                action={
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => {
                      api
                        .exportCustomTable({
                          format: 'csv',
                          title: `${currentDataset?.name} - Correlation Pairs`,
                          columns: ['Variable 1', 'Variable 2', 'Coefficient', 'Strength', 'Direction', 'P-Value', 'Significant'],
                          rows: corrData.pairs.map((p) => [
                            p.col1,
                            p.col2,
                            p.coefficient,
                            p.strength,
                            p.direction,
                            p.p_value,
                            p.significant ? 'Yes' : 'No',
                          ]),
                          filename: `${currentDataset?.name}_correlations`,
                        })
                        .then(({ blob, filename }) => triggerBrowserDownload(blob, filename))
                        .catch((err) => console.error('Export failed:', err));
                    }}
                    icon={<Download className="w-3.5 h-3.5" />}
                  >
                    Export Table
                  </Button>
                }
              >
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs border-collapse">
                    <thead>
                      <tr className="border-b border-slate-200 bg-slate-50 text-slate-600 font-semibold">
                        <th className="py-2.5 px-3">Variable 1</th>
                        <th className="py-2.5 px-3">Variable 2</th>
                        <th className="py-2.5 px-3 text-right">Coefficient (r)</th>
                        <th className="py-2.5 px-3 text-center">Strength</th>
                        <th className="py-2.5 px-3 text-center">Direction</th>
                        <th className="py-2.5 px-3 text-right">p-value</th>
                        <th className="py-2.5 px-3 text-center">Significance (p &lt; 0.05)</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {corrData.pairs.map((p, idx) => (
                        <tr key={idx} className="hover:bg-slate-50/70">
                          <td className="py-2 px-3 font-medium text-slate-800">{p.col1}</td>
                          <td className="py-2 px-3 font-medium text-slate-800">{p.col2}</td>
                          <td className="py-2 px-3 text-right font-mono font-semibold text-slate-900">
                            {p.coefficient.toFixed(4)}
                          </td>
                          <td className="py-2 px-3 text-center">
                            <Badge
                              variant={
                                p.strength === 'Very Strong' || p.strength === 'Strong'
                                  ? 'indigo'
                                  : p.strength === 'Moderate'
                                  ? 'info'
                                  : 'neutral'
                              }
                              size="sm"
                            >
                              {p.strength}
                            </Badge>
                          </td>
                          <td className="py-2 px-3 text-center">
                            <Badge
                              variant={
                                p.direction === 'Positive'
                                  ? 'success'
                                  : p.direction === 'Negative'
                                  ? 'warning'
                                  : 'neutral'
                              }
                              size="sm"
                            >
                              {p.direction}
                            </Badge>
                          </td>
                          <td className="py-2 px-3 text-right font-mono text-slate-600">
                            {p.p_value < 0.0001 ? '< 0.0001' : p.p_value.toFixed(4)}
                          </td>
                          <td className="py-2 px-3 text-center">
                            {p.significant ? (
                              <Badge variant="success" size="sm">Significant</Badge>
                            ) : (
                              <Badge variant="neutral" size="sm">Not Significant</Badge>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Card>

              {/* Assumptions & Limitations Callout */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <Card title="Methodological Assumptions" padding="sm">
                  <ul className="text-xs text-slate-600 space-y-1.5 list-disc list-inside">
                    {corrData.assumptions.map((a, i) => (
                      <li key={i}>{a}</li>
                    ))}
                  </ul>
                </Card>

                <Card title="Limitations & Causation Disclaimer" padding="sm">
                  <ul className="text-xs text-slate-600 space-y-1.5 list-disc list-inside">
                    {corrData.limitations.map((l, i) => (
                      <li key={i}>{l}</li>
                    ))}
                  </ul>
                </Card>
              </div>
            </div>
          )}
        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB 2: GROUPED SUMMARIES & HYPOTHESIS TESTS */}
      {/* ========================================================================= */}
      {activeTab === 'group' && (
        <div className="space-y-6">
          <Card
            title="Group Comparison & Statistical Test Setup"
            subtitle="Compare metric distributions across categories and test for statistically significant differences."
          >
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Categorical Group Column
                </label>
                <select
                  value={groupCol}
                  onChange={(e) => setGroupCol(e.target.value)}
                  className="w-full text-xs border border-slate-200 rounded-lg px-3 py-2 bg-white text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                >
                  {categoricalColumns.map((c) => (
                    <option key={c.name} value={c.name}>
                      {c.name} ({c.inferred_type})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Target Numeric Metric
                </label>
                <select
                  value={groupTargetCol}
                  onChange={(e) => setGroupTargetCol(e.target.value)}
                  className="w-full text-xs border border-slate-200 rounded-lg px-3 py-2 bg-white text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                >
                  {numericColumns.map((c) => (
                    <option key={c.name} value={c.name}>
                      {c.name} ({c.inferred_type})
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="flex justify-end pt-4 mt-4 border-t border-slate-100">
              <Button
                onClick={handleRunGroupSummary}
                isLoading={isLoadingGroup}
                disabled={!groupCol || !groupTargetCol}
                icon={<GitCompare className="w-4 h-4" />}
              >
                Analyze Groups
              </Button>
            </div>
          </Card>

          {groupError && (
            <StateError
              title="Grouped Comparison Error"
              message={groupError.message}
              onRetry={handleRunGroupSummary}
            />
          )}

          {groupData && (
            <div className="space-y-6">
              {/* Hypothesis Test Result Card */}
              {groupData.statistical_test && (
                <div className="bg-gradient-to-r from-indigo-50/80 via-white to-slate-50 border border-indigo-100 rounded-xl p-5 shadow-sm">
                  <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 pb-3 border-b border-indigo-100">
                    <div>
                      <div className="flex items-center gap-2">
                        <h3 className="text-base font-bold text-indigo-950">
                          {groupData.statistical_test.test_name}
                        </h3>
                        {groupData.statistical_test.is_significant ? (
                          <Badge variant="success" size="md">Statistically Significant (p &lt; 0.05)</Badge>
                        ) : (
                          <Badge variant="neutral" size="md">Fail to Reject H0 (p &ge; 0.05)</Badge>
                        )}
                      </div>
                      <p className="text-xs text-slate-600 mt-1">
                        {groupData.statistical_test.interpretation}
                      </p>
                    </div>

                    <div className="flex items-center gap-4 text-xs font-mono bg-white border border-indigo-200/60 rounded-lg px-3 py-1.5 self-start">
                      <div>
                        <span className="text-slate-400">{groupData.statistical_test.statistic_name}: </span>
                        <span className="font-bold text-slate-800">
                          {groupData.statistical_test.statistic_value.toFixed(4)}
                        </span>
                      </div>
                      <div>
                        <span className="text-slate-400">p-value: </span>
                        <span className="font-bold text-slate-800">
                          {groupData.statistical_test.p_value < 0.0001
                            ? '< 0.0001'
                            : groupData.statistical_test.p_value.toFixed(4)}
                        </span>
                      </div>
                      <div>
                        <span className="text-slate-400">df: </span>
                        <span className="font-semibold text-slate-700">
                          {groupData.statistical_test.degrees_of_freedom}
                        </span>
                      </div>
                    </div>
                  </div>

                  {/* Test Assumptions Callout */}
                  <div className="mt-3">
                    <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
                      Test Assumptions Explained:
                    </span>
                    <ul className="mt-1 text-xs text-slate-600 space-y-1 list-disc list-inside">
                      {groupData.statistical_test.assumptions.map((asm, i) => (
                        <li key={i}>{asm}</li>
                      ))}
                    </ul>
                  </div>
                </div>
              )}

              {/* Chart */}
              {groupData.chart && (
                <Card title={`Mean ${groupData.target_column} by ${groupData.group_column}`}>
                  <div className="h-80">
                    <PlotlyChart
                      series={groupData.chart.series}
                      title={groupData.chart.title}
                      xLabel={groupData.chart.x_label}
                      yLabel={groupData.chart.y_label}
                      chartType={groupData.chart.chart_type}
                      className="h-full"
                    />
                  </div>
                </Card>
              )}

              {/* Group Statistics Table */}
              <Card
                title="Detailed Group Statistics"
                subtitle={`Overall Mean: ${groupData.overall_mean.toFixed(2)} | Observations: ${groupData.overall_count.toLocaleString()}`}
                action={
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => {
                      api
                        .exportCustomTable({
                          format: 'csv',
                          title: `${currentDataset?.name} - Group Summary (${groupCol} vs ${groupTargetCol})`,
                          columns: ['Group', 'Count', 'Mean', 'Median', 'Std Dev', 'IQR', 'Diff from Mean', '% Difference'],
                          rows: groupData.groups.map((g) => [
                            g.group_value,
                            g.count,
                            g.mean,
                            g.median,
                            g.std ?? '',
                            g.iqr,
                            g.diff_from_overall_mean,
                            g.pct_diff_from_overall_mean ?? '',
                          ]),
                          filename: `${currentDataset?.name}_group_summary`,
                        })
                        .then(({ blob, filename }) => triggerBrowserDownload(blob, filename))
                        .catch((err) => console.error('Export failed:', err));
                    }}
                    icon={<Download className="w-3.5 h-3.5" />}
                  >
                    Export Table
                  </Button>
                }
              >
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs border-collapse">
                    <thead>
                      <tr className="border-b border-slate-200 bg-slate-50 text-slate-600 font-semibold">
                        <th className="py-2.5 px-3">Group Category</th>
                        <th className="py-2.5 px-3 text-right">Count</th>
                        <th className="py-2.5 px-3 text-right">Mean</th>
                        <th className="py-2.5 px-3 text-right">Median</th>
                        <th className="py-2.5 px-3 text-right">Std Dev</th>
                        <th className="py-2.5 px-3 text-right">IQR (Q3 - Q1)</th>
                        <th className="py-2.5 px-3 text-right">Diff from Mean</th>
                        <th className="py-2.5 px-3 text-right">% Difference</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {groupData.groups.map((g, idx) => (
                        <tr key={idx} className="hover:bg-slate-50/70">
                          <td className="py-2 px-3 font-medium text-slate-900">{g.group_value}</td>
                          <td className="py-2 px-3 text-right font-mono text-slate-600">
                            {g.count.toLocaleString()}
                          </td>
                          <td className="py-2 px-3 text-right font-mono font-semibold text-slate-900">
                            {g.mean.toFixed(2)}
                          </td>
                          <td className="py-2 px-3 text-right font-mono text-slate-700">
                            {g.median.toFixed(2)}
                          </td>
                          <td className="py-2 px-3 text-right font-mono text-slate-600">
                            {g.std !== null && g.std !== undefined ? g.std.toFixed(2) : '—'}
                          </td>
                          <td className="py-2 px-3 text-right font-mono text-slate-600">
                            {g.iqr.toFixed(2)}
                          </td>
                          <td
                            className={`py-2 px-3 text-right font-mono font-medium ${
                              g.diff_from_overall_mean > 0
                                ? 'text-emerald-600'
                                : g.diff_from_overall_mean < 0
                                ? 'text-red-600'
                                : 'text-slate-600'
                            }`}
                          >
                            {g.diff_from_overall_mean > 0 ? '+' : ''}
                            {g.diff_from_overall_mean.toFixed(2)}
                          </td>
                          <td
                            className={`py-2 px-3 text-right font-mono font-medium ${
                              g.pct_diff_from_overall_mean && g.pct_diff_from_overall_mean > 0
                                ? 'text-emerald-600'
                                : g.pct_diff_from_overall_mean && g.pct_diff_from_overall_mean < 0
                                ? 'text-red-600'
                                : 'text-slate-600'
                            }`}
                          >
                            {g.pct_diff_from_overall_mean !== null && g.pct_diff_from_overall_mean !== undefined
                              ? `${g.pct_diff_from_overall_mean > 0 ? '+' : ''}${g.pct_diff_from_overall_mean.toFixed(1)}%`
                              : '—'}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Card>
            </div>
          )}
        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB 3: CHRONOLOGICAL TRENDS */}
      {/* ========================================================================= */}
      {activeTab === 'trend' && (
        <div className="space-y-6">
          <Card
            title="Trend Trajectory Configuration"
            subtitle="Fit Ordinary Least Squares (OLS) regression models and rolling moving averages across chronological intervals."
          >
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Chronological Date Column
                </label>
                <select
                  value={trendDateCol}
                  onChange={(e) => setTrendDateCol(e.target.value)}
                  className="w-full text-xs border border-slate-200 rounded-lg px-3 py-2 bg-white text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                >
                  {dateColumns.length > 0
                    ? dateColumns.map((c) => (
                        <option key={c.name} value={c.name}>
                          {c.name}
                        </option>
                      ))
                    : currentDataset.columns.map((c) => (
                        <option key={c.name} value={c.name}>
                          {c.name} ({c.inferred_type})
                        </option>
                      ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Metric Column
                </label>
                <select
                  value={trendTargetCol}
                  onChange={(e) => setTrendTargetCol(e.target.value)}
                  className="w-full text-xs border border-slate-200 rounded-lg px-3 py-2 bg-white text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                >
                  {numericColumns.map((c) => (
                    <option key={c.name} value={c.name}>
                      {c.name}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Time Granularity
                </label>
                <select
                  value={trendGranularity}
                  onChange={(e) => setTrendGranularity(e.target.value)}
                  className="w-full text-xs border border-slate-200 rounded-lg px-3 py-2 bg-white text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                >
                  <option value="day">Daily</option>
                  <option value="week">Weekly</option>
                  <option value="month">Monthly</option>
                  <option value="year">Yearly</option>
                </select>
              </div>
            </div>

            <div className="flex justify-end pt-4 mt-4 border-t border-slate-100">
              <Button
                onClick={handleRunTrend}
                isLoading={isLoadingTrend}
                disabled={!trendDateCol || !trendTargetCol}
                icon={<TrendingUp className="w-4 h-4" />}
              >
                Detect Trajectory
              </Button>
            </div>
          </Card>

          {trendError && (
            <StateError
              title="Trend Analysis Error"
              message={trendError.message}
              onRetry={handleRunTrend}
            />
          )}

          {trendData && (
            <div className="space-y-6">
              {/* Metrics Summary Grid */}
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
                  <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
                    Trajectory Direction
                  </span>
                  <div className="flex items-center gap-2 mt-1">
                    {trendData.metrics.direction === 'Upward' ? (
                      <ArrowUpRight className="w-5 h-5 text-emerald-600" />
                    ) : trendData.metrics.direction === 'Downward' ? (
                      <ArrowDownRight className="w-5 h-5 text-red-600" />
                    ) : (
                      <Minus className="w-5 h-5 text-slate-500" />
                    )}
                    <span className="text-lg font-bold text-slate-900">
                      {trendData.metrics.direction}
                    </span>
                  </div>
                </div>

                <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
                  <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
                    Rate of Change (Slope)
                  </span>
                  <div className="text-lg font-bold font-mono text-slate-900 mt-1">
                    {trendData.metrics.slope > 0 ? '+' : ''}
                    {trendData.metrics.slope.toFixed(4)}
                    <span className="text-xs font-normal text-slate-500 ml-1">/{trendData.granularity}</span>
                  </div>
                </div>

                <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
                  <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
                    Goodness of Fit (R²)
                  </span>
                  <div className="text-lg font-bold font-mono text-slate-900 mt-1">
                    {(trendData.metrics.r_squared * 100).toFixed(1)}%
                    <span className="text-xs font-normal text-slate-500 ml-1 font-sans">explained</span>
                  </div>
                </div>

                <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
                  <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
                    Slope Significance (p)
                  </span>
                  <div className="flex items-center gap-2 mt-1">
                    <span className="text-lg font-bold font-mono text-slate-900">
                      {trendData.metrics.p_value < 0.0001
                        ? '< 0.0001'
                        : trendData.metrics.p_value.toFixed(4)}
                    </span>
                    {trendData.metrics.is_significant ? (
                      <Badge variant="success" size="sm">Significant</Badge>
                    ) : (
                      <Badge variant="neutral" size="sm">p &ge; 0.05</Badge>
                    )}
                  </div>
                </div>
              </div>

              {/* Trend Plotly Chart */}
              {trendData.chart && (
                <Card title={`Chronological Trend: ${trendData.target_column} by ${trendData.granularity}`}>
                  <div className="h-80">
                    <PlotlyChart
                      series={trendData.chart.series}
                      title={trendData.chart.title}
                      xLabel={trendData.chart.x_label}
                      yLabel={trendData.chart.y_label}
                      chartType={trendData.chart.chart_type}
                      className="h-full"
                    />
                  </div>
                </Card>
              )}

              {/* Assumptions & Limitations */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <Card title="Linear Trend Assumptions" padding="sm">
                  <ul className="text-xs text-slate-600 space-y-1 list-disc list-inside">
                    {trendData.assumptions.map((a, i) => (
                      <li key={i}>{a}</li>
                    ))}
                  </ul>
                </Card>
                <Card title="Dataset Limitations" padding="sm">
                  <ul className="text-xs text-slate-600 space-y-1 list-disc list-inside">
                    {trendData.limitations.map((l, i) => (
                      <li key={i}>{l}</li>
                    ))}
                  </ul>
                </Card>
              </div>
            </div>
          )}
        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB 4: TIME-SERIES FORECASTING & BACKTESTING */}
      {/* ========================================================================= */}
      {activeTab === 'forecast' && (
        <div className="space-y-6">
          <Card
            title="Time-Series Forecasting Configuration"
            subtitle="Configure projection horizon, algorithm, and out-of-time validation backtesting."
          >
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Chronological Date Column
                </label>
                <select
                  value={foreDateCol}
                  onChange={(e) => setForeDateCol(e.target.value)}
                  className="w-full text-xs border border-slate-200 rounded-lg px-3 py-2 bg-white text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                >
                  {dateColumns.length > 0
                    ? dateColumns.map((c) => (
                        <option key={c.name} value={c.name}>
                          {c.name}
                        </option>
                      ))
                    : currentDataset.columns.map((c) => (
                        <option key={c.name} value={c.name}>
                          {c.name} ({c.inferred_type})
                        </option>
                      ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Target Metric to Forecast
                </label>
                <select
                  value={foreTargetCol}
                  onChange={(e) => setForeTargetCol(e.target.value)}
                  className="w-full text-xs border border-slate-200 rounded-lg px-3 py-2 bg-white text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                >
                  {numericColumns.map((c) => (
                    <option key={c.name} value={c.name}>
                      {c.name}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Algorithm Choice
                </label>
                <select
                  value={foreModelType}
                  onChange={(e) => setForeModelType(e.target.value)}
                  className="w-full text-xs border border-slate-200 rounded-lg px-3 py-2 bg-white text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                >
                  <option value="holt_linear">Holt's Linear Exponential Smoothing (Level + Trend)</option>
                  <option value="exponential_smoothing">Simple Exponential Smoothing (SES)</option>
                  <option value="ols_trend">OLS Linear Trend Extrapolation</option>
                </select>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mt-4 pt-4 border-t border-slate-100">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Forecast Horizon: <span className="font-mono text-indigo-600 font-bold">{foreHorizon}</span> periods
                </label>
                <input
                  type="range"
                  min="1"
                  max="36"
                  value={foreHorizon}
                  onChange={(e) => setForeHorizon(parseInt(e.target.value, 10))}
                  className="w-full accent-indigo-600"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Time Granularity
                </label>
                <select
                  value={foreGranularity}
                  onChange={(e) => setForeGranularity(e.target.value)}
                  className="w-full text-xs border border-slate-200 rounded-lg px-3 py-2 bg-white text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                >
                  <option value="day">Daily</option>
                  <option value="week">Weekly</option>
                  <option value="month">Monthly</option>
                  <option value="year">Yearly</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Validation Holdout: <span className="font-mono text-indigo-600 font-bold">{foreHoldout}</span> test periods
                </label>
                <input
                  type="range"
                  min="1"
                  max="12"
                  value={foreHoldout}
                  onChange={(e) => setForeHoldout(parseInt(e.target.value, 10))}
                  className="w-full accent-indigo-600"
                />
                <span className="text-[11px] text-slate-400">Strict temporal split prevents data leakage</span>
              </div>
            </div>

            <div className="flex justify-end pt-4 mt-4 border-t border-slate-100">
              <Button
                onClick={handleRunForecast}
                isLoading={isLoadingFore}
                disabled={!foreDateCol || !foreTargetCol}
                icon={<Activity className="w-4 h-4" />}
              >
                Generate Forecast
              </Button>
            </div>
          </Card>

          {foreError && (
            <StateError
              title="Forecasting Error"
              message={foreError.message}
              onRetry={handleRunForecast}
            />
          )}

          {foreData && (
            <div className="space-y-6">
              {/* Uncertainty Notice Banner */}
              <div className="bg-amber-50/90 border border-amber-200/80 rounded-xl p-4 flex items-start gap-3 text-xs text-amber-900">
                <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
                <div>
                  <h4 className="font-bold text-amber-950">Important Notice on Projection Uncertainty</h4>
                  <p className="mt-0.5 leading-relaxed">{foreData.uncertainty_notice}</p>
                </div>
              </div>

              {/* Out-of-time Evaluation Diagnostics */}
              <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-4">
                <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
                  <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
                    Validation Method
                  </span>
                  <div className="text-sm font-bold text-slate-900 mt-1">
                    Temporal Holdout Backtest
                  </div>
                  <div className="text-xs text-slate-500 mt-0.5">
                    {foreData.evaluation.train_periods} train / {foreData.evaluation.test_periods} holdout
                  </div>
                </div>

                <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
                  <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
                    Mean Absolute Error (MAE)
                  </span>
                  <div className="text-lg font-bold font-mono text-slate-900 mt-1">
                    {foreData.evaluation.mae.toFixed(2)}
                  </div>
                  <div className="text-xs text-slate-500 mt-0.5">Holdout backtest error</div>
                </div>

                <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
                  <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
                    Root Mean Squared Error (RMSE)
                  </span>
                  <div className="text-lg font-bold font-mono text-slate-900 mt-1">
                    {foreData.evaluation.rmse.toFixed(2)}
                  </div>
                  <div className="text-xs text-slate-500 mt-0.5">Penalizes large errors</div>
                </div>

                <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
                  <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
                    Mean Absolute % Error (MAPE)
                  </span>
                  <div className="text-lg font-bold font-mono text-slate-900 mt-1">
                    {foreData.evaluation.mape !== null && foreData.evaluation.mape !== undefined
                      ? `${foreData.evaluation.mape.toFixed(1)}%`
                      : '—'}
                  </div>
                  <div className="text-xs text-slate-500 mt-0.5">Relative holdout accuracy</div>
                </div>
              </div>

              {/* Chart with Confidence Intervals */}
              {foreData.chart && (
                <Card
                  title={`Projection & Confidence Intervals (${foreData.forecast.length} ${foreData.granularity}s Ahead)`}
                  subtitle={foreData.model_description}
                >
                  <div className="h-96">
                    <PlotlyChart
                      series={foreData.chart.series}
                      title={foreData.chart.title}
                      xLabel={foreData.chart.x_label}
                      yLabel={foreData.chart.y_label}
                      chartType={foreData.chart.chart_type}
                      className="h-full"
                    />
                  </div>
                </Card>
              )}

              {/* Forecast Point Schedule Table */}
              <Card
                title="Forecast Horizon Schedule"
                subtitle="Projected values and prediction bounds"
                action={
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => {
                      api
                        .exportCustomTable({
                          format: 'csv',
                          title: `${currentDataset?.name} - Forecast Schedule (${foreTargetCol})`,
                          columns: ['Step', 'Period', 'Predicted', '80% Lower', '80% Upper', '95% Lower', '95% Upper'],
                          rows: foreData.forecast.map((f) => [
                            f.step,
                            f.period,
                            f.predicted,
                            f.ci_80_lower,
                            f.ci_80_upper,
                            f.ci_95_lower,
                            f.ci_95_upper,
                          ]),
                          filename: `${currentDataset?.name}_forecast`,
                        })
                        .then(({ blob, filename }) => triggerBrowserDownload(blob, filename))
                        .catch((err) => console.error('Export failed:', err));
                    }}
                    icon={<Download className="w-3.5 h-3.5" />}
                  >
                    Export Table
                  </Button>
                }
              >
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs border-collapse">
                    <thead>
                      <tr className="border-b border-slate-200 bg-slate-50 text-slate-600 font-semibold">
                        <th className="py-2.5 px-3">Step</th>
                        <th className="py-2.5 px-3">Period</th>
                        <th className="py-2.5 px-3 text-right">Point Forecast</th>
                        <th className="py-2.5 px-3 text-right">80% Confidence Interval</th>
                        <th className="py-2.5 px-3 text-right">95% Confidence Interval</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {foreData.forecast.map((pt) => (
                        <tr key={pt.step} className="hover:bg-slate-50/70">
                          <td className="py-2 px-3 font-mono text-slate-500">+{pt.step}</td>
                          <td className="py-2 px-3 font-semibold text-slate-900">{pt.period}</td>
                          <td className="py-2 px-3 text-right font-mono font-bold text-indigo-600">
                            {pt.predicted.toFixed(2)}
                          </td>
                          <td className="py-2 px-3 text-right font-mono text-slate-700">
                            [{pt.ci_80_lower.toFixed(2)} — {pt.ci_80_upper.toFixed(2)}]
                          </td>
                          <td className="py-2 px-3 text-right font-mono text-slate-600">
                            [{pt.ci_95_lower.toFixed(2)} — {pt.ci_95_upper.toFixed(2)}]
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Card>

              {/* Assumptions & Limitations */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <Card title="Model Assumptions" padding="sm">
                  <ul className="text-xs text-slate-600 space-y-1 list-disc list-inside">
                    {foreData.assumptions.map((a, i) => (
                      <li key={i}>{a}</li>
                    ))}
                  </ul>
                </Card>
                <Card title="Forecasting Limitations" padding="sm">
                  <ul className="text-xs text-slate-600 space-y-1 list-disc list-inside">
                    {foreData.limitations.map((l, i) => (
                      <li key={i}>{l}</li>
                    ))}
                  </ul>
                </Card>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
