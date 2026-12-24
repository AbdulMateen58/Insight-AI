import React, { useState } from 'react';
import { useDatasetContext } from '../context/useDatasetContext';
import { Card } from '../components/common/Card';
import { Badge } from '../components/common/Badge';
import { Button } from '../components/common/Button';
import { Copy, Check, Server, HardDrive, Shield, RefreshCw } from 'lucide-react';

export const SettingsPage: React.FC = () => {
  const { sessionId, backendHealth, isBackendOnline, isCheckingHealth, checkHealth } = useDatasetContext();
  const [copied, setCopied] = useState(false);

  const handleCopySession = () => {
    navigator.clipboard.writeText(sessionId);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const apiBaseUrl = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api/v1';

  return (
    <div className="space-y-6 max-w-4xl">
      <div className="pb-2 border-b border-slate-200">
        <h1 className="text-2xl font-bold text-slate-900 tracking-tight">
          System & Workspace Settings
        </h1>
        <p className="text-sm text-slate-500 mt-1">
          Review session identifiers, backend connectivity, and privacy boundaries.
        </p>
      </div>

      {/* Session Management Card */}
      <Card
        title="Session Identification"
        subtitle="Each browser workspace is isolated with a unique cryptographic session token"
      >
        <div className="space-y-4">
          <div>
            <label className="text-xs font-semibold text-slate-700 uppercase tracking-wider block mb-1.5">
              Active Session Identifier (X-Session-ID)
            </label>
            <div className="flex items-center gap-2">
              <input
                type="text"
                readOnly
                value={sessionId}
                className="flex-1 bg-slate-50 border border-slate-200 rounded-lg px-3.5 py-2 text-xs font-mono text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
              <Button
                variant="secondary"
                size="md"
                onClick={handleCopySession}
                icon={copied ? <Check className="w-4 h-4 text-emerald-600" /> : <Copy className="w-4 h-4" />}
              >
                {copied ? 'Copied' : 'Copy'}
              </Button>
            </div>
            <p className="text-xs text-slate-500 mt-1.5">
              This session ID is attached to all HTTP requests via the{' '}
              <code className="text-indigo-600 bg-indigo-50 px-1 py-0.5 rounded font-mono">
                X-Session-ID
              </code>{' '}
              header to ensure dataset sandboxing.
            </p>
          </div>
        </div>
      </Card>

      {/* Backend API Connection Card */}
      <Card
        title="Backend API Connectivity"
        subtitle="Communication parameters for the FastAPI analytics server"
        action={
          <Badge variant={isBackendOnline ? 'success' : 'error'} size="sm">
            {isBackendOnline ? 'Connected' : 'Offline'}
          </Badge>
        }
      >
        <div className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="p-3 bg-slate-50 rounded-lg border border-slate-200">
              <span className="text-[11px] font-medium text-slate-400 uppercase tracking-wider block">
                API Base URL
              </span>
              <span className="text-xs font-mono text-slate-800 break-all mt-1 block">
                {apiBaseUrl}
              </span>
            </div>

            <div className="p-3 bg-slate-50 rounded-lg border border-slate-200">
              <span className="text-[11px] font-medium text-slate-400 uppercase tracking-wider block">
                FastAPI Health Status
              </span>
              <span className="text-xs font-medium text-slate-800 mt-1 block">
                {backendHealth
                  ? `${backendHealth.app_name} (${backendHealth.status})`
                  : 'Unavailable'}
              </span>
            </div>
          </div>

          <div className="flex items-center justify-between pt-2">
            <div className="flex items-center gap-2 text-xs text-slate-500">
              <Server className="w-4 h-4 text-slate-400" />
              <span>
                {backendHealth?.timestamp
                  ? `Last verified at: ${new Date(backendHealth.timestamp).toLocaleTimeString()}`
                  : 'Check connection to verify server responsiveness'}
              </span>
            </div>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => checkHealth()}
              isLoading={isCheckingHealth}
              icon={<RefreshCw className="w-3.5 h-3.5" />}
            >
              Test Connection
            </Button>
          </div>
        </div>
      </Card>

      {/* Storage and Retention Policy */}
      <Card
        title="Storage & Data Lifecycle"
        subtitle="Transparency policies regarding how data is persisted and cleaned"
      >
        <div className="space-y-3 text-xs text-slate-600">
          <div className="flex items-start gap-3 p-3 bg-slate-50 rounded-lg border border-slate-200">
            <HardDrive className="w-4 h-4 text-slate-500 shrink-0 mt-0.5" />
            <div>
              <span className="font-semibold text-slate-800 block">
                24-Hour Ephemeral Retention
              </span>
              <span>
                Datasets uploaded to InsightAI are stored as compressed Apache Parquet files in an
                isolated server-side session directory. Files older than 24 hours are automatically purged.
                No data is permanently stored in third-party clouds.
              </span>
            </div>
          </div>

          <div className="flex items-start gap-3 p-3 bg-indigo-50/50 rounded-lg border border-indigo-100">
            <Shield className="w-4 h-4 text-indigo-600 shrink-0 mt-0.5" />
            <div>
              <span className="font-semibold text-slate-800 block">
                Privacy-Preserving Query Model
              </span>
              <span>
                InsightAI processes analytical queries locally via in-process DuckDB. When external AI
                features are used, only column headers and summary statistics are passed—never raw data rows.
              </span>
            </div>
          </div>
        </div>
      </Card>
    </div>
  );
};
