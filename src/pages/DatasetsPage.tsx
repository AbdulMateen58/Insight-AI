import React, { useState } from 'react';
import { useDatasetContext } from '../context/useDatasetContext';
import { FileUploadZone } from '../components/datasets/FileUploadZone';
import { DatasetExplorer } from '../components/datasets/DatasetExplorer';
import { Card } from '../components/common/Card';
import { Badge } from '../components/common/Badge';
import { Button } from '../components/common/Button';
import { Database, Plus, ChevronUp } from 'lucide-react';
import type { DatasetMeta } from '../types/api';

export const DatasetsPage: React.FC = () => {
  const {
    datasets,
    setDatasets,
    activeDataset,
    setActiveDataset,
    fetchDatasets,
  } = useDatasetContext();

  const [isUploadOpen, setIsUploadOpen] = useState(datasets.length === 0);

  const handleUploadSuccess = (newDataset: DatasetMeta) => {
    setDatasets((prev) => [newDataset, ...prev.filter((d) => d.id !== newDataset.id)]);
    setActiveDataset(newDataset);
    setIsUploadOpen(false);
  };

  const handleDatasetUpdated = (updated: DatasetMeta) => {
    setDatasets((prev) =>
      prev.map((d) => (d.id === updated.id ? updated : d))
    );
    setActiveDataset(updated);
  };

  const handleDatasetDeleted = (deletedId: string) => {
    setDatasets((prev) => {
      const remaining = prev.filter((d) => d.id !== deletedId);
      if (activeDataset?.id === deletedId) {
        setActiveDataset(remaining.length > 0 ? remaining[0] : null);
      }
      return remaining;
    });
    fetchDatasets();
  };

  return (
    <div className="space-y-6">
      {/* Page Title & Controls */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pb-2 border-b border-slate-200">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight">
            Dataset Management
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Ingest tabular data, inspect column schemas, and explore paginated Parquet tables.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <Badge variant="indigo" size="md">
            {datasets.length} {datasets.length === 1 ? 'Dataset' : 'Datasets'} in Session
          </Badge>
          <Button
            variant={isUploadOpen ? 'secondary' : 'primary'}
            size="md"
            icon={isUploadOpen ? <ChevronUp className="w-4 h-4" /> : <Plus className="w-4 h-4" />}
            onClick={() => setIsUploadOpen((prev) => !prev)}
          >
            {isUploadOpen ? 'Hide Upload' : 'Upload Dataset'}
          </Button>
        </div>
      </div>

      {/* Dataset Switcher Bar (if more than 1 dataset exists) */}
      {datasets.length > 1 && (
        <div className="flex items-center gap-2 overflow-x-auto pb-1">
          <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider shrink-0 mr-1">
            Datasets:
          </span>
          {datasets.map((d) => {
            const isActive = activeDataset?.id === d.id;
            return (
              <button
                key={d.id}
                onClick={() => setActiveDataset(d)}
                className={`flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-medium transition-all shrink-0 border ${
                  isActive
                    ? 'bg-indigo-50 border-indigo-300 text-indigo-700 shadow-xs'
                    : 'bg-white border-slate-200 text-slate-600 hover:bg-slate-50 hover:text-slate-900'
                }`}
              >
                <Database className="w-3.5 h-3.5 text-indigo-600" />
                <span className="truncate max-w-[150px]">{d.name}</span>
                <span className="text-[10px] opacity-60 uppercase font-mono">{d.file_type}</span>
              </button>
            );
          })}
        </div>
      )}

      {/* Upload Zone (Expandable or when empty) */}
      {(isUploadOpen || datasets.length === 0) && (
        <Card
          title="Upload Data File"
          subtitle="Files are safely streamed, validated, and converted into Apache Parquet"
          action={
            datasets.length > 0 && (
              <button
                onClick={() => setIsUploadOpen(false)}
                className="text-slate-400 hover:text-slate-600 p-1"
                title="Collapse upload panel"
              >
                <ChevronUp className="w-4 h-4" />
              </button>
            )
          }
        >
          <FileUploadZone onUploadSuccess={handleUploadSuccess} />
        </Card>
      )}

      {/* Dataset Explorer or Initial Empty State */}
      {activeDataset ? (
        <DatasetExplorer
          dataset={activeDataset}
          onDatasetUpdated={handleDatasetUpdated}
          onDatasetDeleted={handleDatasetDeleted}
        />
      ) : (
        datasets.length === 0 &&
        !isUploadOpen && (
          <Card>
            <div className="flex flex-col items-center justify-center p-8 text-center">
              <Database className="w-10 h-10 text-slate-400 mb-2" />
              <h3 className="text-sm font-semibold text-slate-800">No Datasets In Session</h3>
              <p className="text-xs text-slate-500 mt-1 mb-4">
                Upload a CSV or Excel file above to begin exploratory data analysis.
              </p>
              <Button variant="primary" size="sm" onClick={() => setIsUploadOpen(true)}>
                Open Upload Portal
              </Button>
            </div>
          </Card>
        )
      )}
    </div>
  );
};
