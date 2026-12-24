import React, { useState, useEffect, useCallback } from 'react';
import {
  Sparkles,
  ShieldCheck,
  AlertTriangle,
  CheckCircle2,
  RotateCcw,
  Sliders,
  ChevronDown,
  ChevronUp,
  History,
  Check,
} from 'lucide-react';
import { Button } from '../common/Button';
import { Badge } from '../common/Badge';
import { StateLoading } from '../common/StateLoading';
import { Modal } from '../common/Modal';
import { api, parseApiError } from '../../services/api';
import { useNavigate } from 'react-router-dom';
import type {
  QualityAssessmentResponse,
  CleaningHistoryResponse,
  ApplyCleaningRequest,
} from '../../types/api';

interface DataQualityReviewProps {
  datasetId: string;
  datasetName: string;
  activeVersion: 'raw' | 'cleaned';
  hasCleanedVersion: boolean;
  onVersionToggled: (newVersion: 'raw' | 'cleaned') => void;
  onCleaningCompleted: () => void;
}

export const DataQualityReview: React.FC<DataQualityReviewProps> = ({
  datasetId,
  datasetName,
  activeVersion,
  hasCleanedVersion,
  onVersionToggled,
  onCleaningCompleted,
}) => {
  const [assessment, setAssessment] = useState<QualityAssessmentResponse | null>(null);
  const [history, setHistory] = useState<CleaningHistoryResponse | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [isCleaning, setIsCleaning] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();

  // Expandable formula details
  const [showFormula, setShowFormula] = useState<boolean>(false);
  // Expandable configuration options
  const [showOptions, setShowOptions] = useState<boolean>(false);
  // Revert confirmation modal
  const [isRevertModalOpen, setIsRevertModalOpen] = useState<boolean>(false);
  const [isReverting, setIsReverting] = useState<boolean>(false);

  // Cleaning options state
  const [cleanOptions, setCleanOptions] = useState<ApplyCleaningRequest>({
    trim_whitespace: true,
    normalize_blanks: true,
    drop_duplicates: true,
    standardize_casing: true,
    coerce_numeric_strings: true,
    impute_missing: true,
    numeric_impute_strategy: 'median',
    categorical_impute_strategy: 'mode_or_unknown',
    handle_outliers: false,
    outlier_strategy: 'winsorize',
  });

  const loadData = useCallback(async () => {
    setError(null);
    try {
      const [assessRes, historyRes] = await Promise.all([
        api.getQualityAssessment(datasetId, activeVersion === 'cleaned'),
        api.getCleaningHistory(datasetId),
      ]);
      setAssessment(assessRes);
      setHistory(historyRes);
    } catch (err) {
      const formatted = parseApiError(err);
      setError(formatted.message);
    } finally {
      setIsLoading(false);
    }
  }, [datasetId, activeVersion]);

  useEffect(() => {
    let isMounted = true;
    const fetchQualityData = async () => {
      try {
        const [assessRes, historyRes] = await Promise.all([
          api.getQualityAssessment(datasetId, activeVersion === 'cleaned'),
          api.getCleaningHistory(datasetId),
        ]);
        if (isMounted) {
          setAssessment(assessRes);
          setHistory(historyRes);
          setIsLoading(false);
        }
      } catch (err) {
        if (isMounted) {
          const formatted = parseApiError(err);
          setError(formatted.message);
          setIsLoading(false);
        }
      }
    };
    fetchQualityData();
    return () => {
      isMounted = false;
    };
  }, [datasetId, activeVersion]);

  const handleApplyClean = async () => {
    setIsCleaning(true);
    setError(null);
    try {
      const historyRes = await api.applyAutoCleaning(datasetId, cleanOptions);
      setHistory(historyRes);
      onVersionToggled('cleaned');
      onCleaningCompleted();
      await loadData();
    } catch (err) {
      const formatted = parseApiError(err);
      setError(formatted.message);
    } finally {
      setIsCleaning(false);
    }
  };

  const handleToggleVersion = async (targetVersion: 'raw' | 'cleaned') => {
    if (targetVersion === activeVersion) return;
    try {
      await api.toggleDatasetVersion(datasetId, targetVersion);
      onVersionToggled(targetVersion);
      onCleaningCompleted();
    } catch (err) {
      const formatted = parseApiError(err);
      setError(formatted.message);
    }
  };

  const handleRevertConfirm = async () => {
    setIsReverting(true);
    try {
      await api.revertCleaning(datasetId);
      setIsRevertModalOpen(false);
      onVersionToggled('raw');
      onCleaningCompleted();
      await loadData();
    } catch (err) {
      const formatted = parseApiError(err);
      setError(formatted.message);
    } finally {
      setIsReverting(false);
    }
  };

  const score = assessment?.quality_score ?? 100;
  const getScoreColor = (val: number) => {
    if (val >= 85) return 'text-emerald-700 bg-emerald-50 border-emerald-200';
    if (val >= 60) return 'text-amber-700 bg-amber-50 border-amber-200';
    return 'text-rose-700 bg-rose-50 border-rose-200';
  };

  const getScoreBadge = (val: number) => {
    if (val >= 85) return <Badge variant="success">High Quality</Badge>;
    if (val >= 60) return <Badge variant="warning">Moderate Quality</Badge>;
    return <Badge variant="error">Low Quality / Needs Cleaning</Badge>;
  };

  if (isLoading) {
    return (
      <div className="p-8 bg-white rounded-xl border border-slate-200 shadow-sm flex justify-center">
        <StateLoading
          title="Evaluating dataset quality..."
          subtitle="Scanning for missing values, duplicates, and anomalies"
        />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Top Banner: Score & Active Version Switcher */}
      <div className="p-6 bg-white rounded-xl border border-slate-200 shadow-sm">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6">
          {/* Left: Quality Score display */}
          <div className="flex items-center gap-5">
            <div
              className={`w-20 h-20 rounded-2xl border-2 flex flex-col items-center justify-center font-bold shadow-sm ${getScoreColor(
                score
              )}`}
            >
              <span className="text-3xl leading-none">{score}</span>
              <span className="text-[10px] tracking-wider uppercase font-semibold mt-1">/ 100</span>
            </div>
            <div className="space-y-1">
              <div className="flex items-center gap-2.5">
                <h3 className="text-lg font-bold text-slate-900">Data Quality Score</h3>
                {getScoreBadge(score)}
              </div>
              <p className="text-sm text-slate-500">
                Evaluating <span className="font-semibold text-slate-700">{datasetName}</span> (
                {assessment?.total_rows.toLocaleString()} rows, {assessment?.total_columns} columns)
              </p>
              <button
                onClick={() => setShowFormula((prev) => !prev)}
                className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-600 hover:text-indigo-800 transition-colors"
              >
                <span>Documented formula & deductions</span>
                {showFormula ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
              </button>
            </div>
          </div>

          {/* Right: Active Version Switcher & Revert */}
          <div className="flex flex-col sm:flex-row items-start sm:items-center gap-3">
            <div className="flex items-center p-1 bg-slate-100 rounded-lg border border-slate-200">
              <button
                onClick={() => handleToggleVersion('raw')}
                className={`px-3 py-1.5 text-xs font-semibold rounded-md transition-all ${
                  activeVersion === 'raw'
                    ? 'bg-white text-slate-900 shadow-sm'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                Raw Data
              </button>
              <button
                onClick={() => handleToggleVersion('cleaned')}
                disabled={!hasCleanedVersion}
                className={`px-3 py-1.5 text-xs font-semibold rounded-md transition-all flex items-center gap-1.5 ${
                  activeVersion === 'cleaned'
                    ? 'bg-emerald-600 text-white shadow-sm'
                    : hasCleanedVersion
                    ? 'text-slate-600 hover:text-slate-900'
                    : 'text-slate-300 cursor-not-allowed'
                }`}
                title={!hasCleanedVersion ? 'Run auto-cleaning first' : 'Switch to Cleaned dataset'}
              >
                <Sparkles className="w-3 h-3" />
                <span>Cleaned Data</span>
              </button>
            </div>

            {hasCleanedVersion && (
              <Button
                variant="secondary"
                size="sm"
                onClick={() => setIsRevertModalOpen(true)}
                className="text-slate-600 hover:text-rose-600 hover:border-rose-300"
              >
                <RotateCcw className="w-3.5 h-3.5 mr-1.5" />
                Revert to Raw
              </Button>
            )}
          </div>
        </div>

        {/* Expandable Formula Explanation */}
        {showFormula && assessment?.score_breakdown && (
          <div className="mt-5 pt-4 border-t border-slate-100 text-xs text-slate-600 space-y-2 bg-slate-50 p-4 rounded-lg">
            <p className="font-semibold text-slate-800">Quality Score Formula:</p>
            <code className="block p-2 bg-white rounded border border-slate-200 text-slate-700 font-mono text-[11px]">
              {assessment.score_breakdown.formula_explanation}
            </code>
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 pt-1 font-mono text-[11px]">
              <div>Base: 100.0</div>
              <div>Missing deduction: -{assessment.score_breakdown.completeness_deduction}</div>
              <div>Duplicate deduction: -{assessment.score_breakdown.duplicate_deduction}</div>
              <div>Whitespace deduction: -{assessment.score_breakdown.whitespace_deduction}</div>
              <div>Casing deduction: -{assessment.score_breakdown.inconsistent_casing_deduction}</div>
              <div>Type/Parse deduction: -{assessment.score_breakdown.type_issue_deduction}</div>
              <div>Outlier candidate deduction: -{assessment.score_breakdown.outlier_deduction}</div>
            </div>
          </div>
        )}
      </div>

      {error && (
        <div className="p-4 bg-rose-50 border border-rose-200 rounded-xl text-sm text-rose-700 flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Auto Clean Action Card */}
      <div className="p-6 bg-gradient-to-br from-indigo-50/60 via-white to-slate-50 rounded-xl border border-indigo-100 shadow-sm space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <Sparkles className="w-5 h-5 text-indigo-600" />
              <h4 className="text-base font-bold text-slate-900">Safe Automatic Data Cleaning</h4>
            </div>
            <p className="text-xs text-slate-600">
              Preserves raw data immutably and outputs a high-performance cleaned Parquet dataset.
            </p>
          </div>

          <div className="flex items-center gap-2">
            <Button
              variant="secondary"
              size="sm"
              onClick={() => setShowOptions((prev) => !prev)}
              className="text-xs"
            >
              <Sliders className="w-3.5 h-3.5 mr-1.5" />
              {showOptions ? 'Hide Policies' : 'Customize Policies'}
            </Button>
            <Button
              variant="primary"
              size="sm"
              onClick={handleApplyClean}
              isLoading={isCleaning}
              className="bg-indigo-600 hover:bg-indigo-700 text-white"
            >
              <Sparkles className="w-3.5 h-3.5 mr-1.5" />
              {hasCleanedVersion ? 'Re-run Auto Clean' : 'Auto-Clean Dataset Now'}
            </Button>
          </div>
        </div>

        {/* Customizable Policies Drawer */}
        {showOptions && (
          <div className="p-4 bg-white rounded-lg border border-slate-200 space-y-3 text-xs text-slate-700">
            <h5 className="font-semibold text-slate-800">Cleaning Transformations to Apply:</h5>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={cleanOptions.trim_whitespace}
                  onChange={(e) => setCleanOptions({ ...cleanOptions, trim_whitespace: e.target.checked })}
                  className="rounded text-indigo-600 focus:ring-indigo-500"
                />
                <span>Trim leading and trailing whitespace</span>
              </label>
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={cleanOptions.standardize_casing}
                  onChange={(e) => setCleanOptions({ ...cleanOptions, standardize_casing: e.target.checked })}
                  className="rounded text-indigo-600 focus:ring-indigo-500"
                />
                <span>Standardize inconsistent category casing (Title Case)</span>
              </label>
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={cleanOptions.normalize_blanks}
                  onChange={(e) => setCleanOptions({ ...cleanOptions, normalize_blanks: e.target.checked })}
                  className="rounded text-indigo-600 focus:ring-indigo-500"
                />
                <span>Normalize blanks (&quot;N/A&quot;, &quot;-&quot;, &quot;?&quot;, empty strings)</span>
              </label>
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={cleanOptions.drop_duplicates}
                  onChange={(e) => setCleanOptions({ ...cleanOptions, drop_duplicates: e.target.checked })}
                  className="rounded text-indigo-600 focus:ring-indigo-500"
                />
                <span>Remove exact duplicate rows across all columns</span>
              </label>
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={cleanOptions.coerce_numeric_strings}
                  onChange={(e) =>
                    setCleanOptions({ ...cleanOptions, coerce_numeric_strings: e.target.checked })
                  }
                  className="rounded text-indigo-600 focus:ring-indigo-500"
                />
                <span>Coerce text numbers (strip $, %, commas to float)</span>
              </label>
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={cleanOptions.impute_missing}
                  onChange={(e) => setCleanOptions({ ...cleanOptions, impute_missing: e.target.checked })}
                  className="rounded text-indigo-600 focus:ring-indigo-500"
                />
                <span>Safe imputation (median for numeric, mode for categorical &le;60% nulls)</span>
              </label>
              <label className="flex items-center gap-2 cursor-pointer sm:col-span-2">
                <input
                  type="checkbox"
                  checked={cleanOptions.handle_outliers}
                  onChange={(e) => setCleanOptions({ ...cleanOptions, handle_outliers: e.target.checked })}
                  className="rounded text-indigo-600 focus:ring-indigo-500"
                />
                <span>Winsorize candidate outliers (capping to 1.5&times;IQR fences without dropping rows)</span>
              </label>
            </div>
          </div>
        )}

        {/* Before / After Progression Summary */}
        {history && history.total_operations > 0 && (
          <div className="pt-3 border-t border-indigo-100 flex flex-wrap items-center gap-4 text-xs">
            <span className="font-semibold text-indigo-950 flex items-center gap-1">
              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
              Latest Clean Results:
            </span>
            <span className="px-2.5 py-1 bg-white rounded-md border border-indigo-200 text-slate-800 font-medium">
              Score: {history.quality_score_before} &rarr;{' '}
              <strong className="text-emerald-700">{history.quality_score_after}</strong>
            </span>
            <span className="px-2.5 py-1 bg-white rounded-md border border-indigo-200 text-slate-800 font-medium">
              Operations Applied: <strong>{history.total_operations}</strong>
            </span>
            {history.last_cleaned_at && (
              <span className="text-slate-500 text-[11px]">
                Cleaned on {new Date(history.last_cleaned_at).toLocaleTimeString()}
              </span>
            )}
            <Button
              variant="secondary"
              size="sm"
              onClick={async () => {
                try {
                  await api.generateDashboard(datasetId, undefined, activeVersion === 'cleaned');
                } catch {
                  // Ignore if already generated
                }
                navigate('/');
              }}
              icon={<Sparkles className="w-3 h-3 text-indigo-600" />}
              className="ml-auto text-xs font-semibold"
            >
              Generate Dashboard
            </Button>
          </div>
        )}
      </div>

      {/* Detected Issues List */}
      <div className="p-6 bg-white rounded-xl border border-slate-200 shadow-sm space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <ShieldCheck className="w-5 h-5 text-slate-700" />
            <h4 className="text-base font-bold text-slate-900">
              Detected Quality Issues ({assessment?.issues.length ?? 0})
            </h4>
          </div>
          {assessment?.issues.length === 0 && (
            <Badge variant="success">No Quality Issues Detected</Badge>
          )}
        </div>

        {assessment?.issues.length === 0 ? (
          <div className="py-8 text-center text-slate-500 text-sm space-y-1">
            <p className="font-medium text-emerald-700">Dataset is in excellent condition!</p>
            <p className="text-xs text-slate-400">
              Zero missing values, duplicates, or casing anomalies were detected.
            </p>
          </div>
        ) : (
          <div className="space-y-3">
            {assessment?.issues.map((issue) => {
              const isOutlier = issue.category === 'outliers';
              return (
                <div
                  key={issue.id}
                  className="p-4 rounded-xl border border-slate-200 bg-slate-50/50 hover:bg-slate-50 transition-colors space-y-2"
                >
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="font-bold text-sm text-slate-900">{issue.title}</span>
                      {issue.column && (
                        <span className="text-xs px-2 py-0.5 rounded font-mono bg-slate-200 text-slate-700">
                          {issue.column}
                        </span>
                      )}
                      {isOutlier ? (
                        <Badge variant="warning">Candidate for Review</Badge>
                      ) : (
                        <Badge
                          variant={
                            issue.severity === 'critical'
                              ? 'error'
                              : issue.severity === 'warning'
                              ? 'warning'
                              : 'neutral'
                          }
                        >
                          {issue.severity.toUpperCase()}
                        </Badge>
                      )}
                    </div>
                    <div className="text-xs font-semibold text-slate-500">
                      {issue.affected_count.toLocaleString()} affected ({issue.affected_percentage}%)
                    </div>
                  </div>

                  <p className="text-xs text-slate-600">{issue.description}</p>

                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pt-1 text-xs">
                    <div className="text-indigo-700 font-medium">
                      <strong>Recommended:</strong> {issue.recommended_action}
                    </div>
                    {issue.sample_values && issue.sample_values.length > 0 && (
                      <div className="text-[11px] text-slate-500">
                        Samples:{' '}
                        <code className="text-slate-700 font-mono">
                          {issue.sample_values.slice(0, 3).join(', ')}
                        </code>
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Applied Transformations Audit History */}
      {history && history.operations.length > 0 && (
        <div className="p-6 bg-white rounded-xl border border-slate-200 shadow-sm space-y-4">
          <div className="flex items-center gap-2">
            <History className="w-5 h-5 text-slate-700" />
            <h4 className="text-base font-bold text-slate-900">
              Applied Cleaning Audit History ({history.operations.length})
            </h4>
          </div>

          <div className="space-y-2.5">
            {history.operations.map((op, idx) => (
              <div
                key={op.step_id || idx}
                className="p-3 bg-slate-50 rounded-lg border border-slate-200 text-xs text-slate-700 flex flex-col sm:flex-row sm:items-center justify-between gap-2"
              >
                <div className="flex items-center gap-2">
                  <Check className="w-4 h-4 text-emerald-600 shrink-0" />
                  <span className="font-semibold text-slate-900">{op.action}:</span>
                  <span>{op.details}</span>
                </div>
                <div className="text-[11px] text-slate-500 shrink-0">
                  {op.cells_affected > 0 && `${op.cells_affected} cells affected`}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Revert Modal */}
      <Modal
        isOpen={isRevertModalOpen}
        onClose={() => setIsRevertModalOpen(false)}
        title="Revert Cleaned Dataset"
      >
        <div className="space-y-4">
          <p className="text-sm text-slate-600">
            Are you sure you want to revert to the raw original data? This will remove the cleaned Parquet
            file and restore your workspace to the untouched uploaded data.
          </p>
          <div className="flex justify-end gap-3 pt-2">
            <Button variant="secondary" onClick={() => setIsRevertModalOpen(false)}>
              Cancel
            </Button>
            <Button
              variant="primary"
              onClick={handleRevertConfirm}
              isLoading={isReverting}
              className="bg-rose-600 hover:bg-rose-700 text-white"
            >
              Revert to Raw
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
};
