import { useContext } from 'react';
import { DatasetContext } from './DatasetContextDefinition';
import type { DatasetContextType } from './DatasetContextDefinition';

export interface ResolvedDatasetContextType extends DatasetContextType {
  activeDataVersion: 'raw' | 'cleaned';
  setActiveDataVersion: (version: 'raw' | 'cleaned') => void;
  hasCleanedVersion: boolean;
  setHasCleanedVersion: (hasCleaned: boolean) => void;
  datasetQualityScore: number | null;
  setDatasetQualityScore: (score: number | null) => void;
  toggleActiveVersion: (version: 'raw' | 'cleaned') => Promise<void>;
}

export const useDatasetContext = (): ResolvedDatasetContextType => {
  const context = useContext(DatasetContext);
  if (!context) {
    throw new Error('useDatasetContext must be used within a DatasetProvider');
  }
  return {
    activeDataVersion: context.activeDataVersion ?? 'raw',
    setActiveDataVersion: context.setActiveDataVersion ?? (() => {}),
    hasCleanedVersion: context.hasCleanedVersion ?? false,
    setHasCleanedVersion: context.setHasCleanedVersion ?? (() => {}),
    datasetQualityScore: context.datasetQualityScore ?? null,
    setDatasetQualityScore: context.setDatasetQualityScore ?? (() => {}),
    toggleActiveVersion: context.toggleActiveVersion ?? (async () => {}),
    ...context,
  };
};
