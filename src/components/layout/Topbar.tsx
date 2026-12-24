import React from 'react';
import { useDatasetContext } from '../../context/useDatasetContext';
import { Database, RefreshCw, AlertCircle } from 'lucide-react';

interface TopbarProps {
  isCollapsed: boolean;
}

export const Topbar: React.FC<TopbarProps> = ({ isCollapsed }) => {
  const {
    activeDataset,
    isBackendOnline,
    backendHealth,
    isCheckingHealth,
    checkHealth,
    sessionId,
  } = useDatasetContext();

  return (
    <header
      className={`fixed top-0 right-0 z-20 h-14 bg-white/95 backdrop-blur-sm border-b border-slate-200 transition-all duration-200 flex items-center justify-between px-6 ${
        isCollapsed ? 'left-16' : 'left-60'
      }`}
    >
      {/* Left: Active Dataset Indicator */}
      <div className="flex items-center gap-3">
        <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-slate-50 border border-slate-200 text-xs">
          <Database className="w-3.5 h-3.5 text-indigo-600 shrink-0" />
          <span className="text-slate-500 font-medium">Active Dataset:</span>
          {activeDataset ? (
            <span className="font-semibold text-slate-900 truncate max-w-xs">
              {activeDataset.name}
            </span>
          ) : (
            <span className="text-slate-400 italic">None Selected</span>
          )}
        </div>
      </div>

      {/* Right: Session Info & Backend Connectivity */}
      <div className="flex items-center gap-4">
        {/* Session ID Pill */}
        <div
          className="hidden sm:flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-slate-100 text-slate-600 text-[11px] font-mono border border-slate-200"
          title={`Active Session ID: ${sessionId}`}
        >
          <span className="text-slate-400">Session:</span>
          <span>{sessionId.slice(0, 16)}...</span>
        </div>

        {/* Backend Status Badge */}
        <div className="flex items-center gap-2">
          {isBackendOnline ? (
            <div
              className="flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-emerald-50 text-emerald-700 text-xs font-medium border border-emerald-200"
              title={`Connected to ${backendHealth?.app_name || 'FastAPI'} (v${backendHealth?.version || '0.1.0'})`}
            >
              <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
              <span>Backend Connected</span>
            </div>
          ) : (
            <div
              className="flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-red-50 text-red-700 text-xs font-medium border border-red-200"
              title="Cannot connect to FastAPI backend on 127.0.0.1:8000"
            >
              <AlertCircle className="w-3.5 h-3.5 text-red-500" />
              <span>Backend Offline</span>
            </div>
          )}

          <button
            onClick={() => checkHealth()}
            disabled={isCheckingHealth}
            className="p-1.5 text-slate-400 hover:text-slate-700 hover:bg-slate-100 rounded-md transition-colors disabled:opacity-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
            title="Check connection health"
            aria-label="Refresh connection"
          >
            <RefreshCw
              className={`w-3.5 h-3.5 ${isCheckingHealth ? 'animate-spin' : ''}`}
            />
          </button>
        </div>
      </div>
    </header>
  );
};
