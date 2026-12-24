import { createContext } from 'react';
import type { DatasetMeta, HealthResponse } from '../types/api';

export interface DatasetContextType {
  sessionId: string;
  activeDataset: DatasetMeta | null;
  setActiveDataset: (dataset: DatasetMeta | null) => void;
  datasets: DatasetMeta[];
  setDatasets: React.Dispatch<React.SetStateAction<DatasetMeta[]>>;
  isLoadingDatasets: boolean;
  fetchDatasets: () => Promise<void>;
  backendHealth: HealthResponse | null;
  isBackendOnline: boolean;
  isCheckingHealth: boolean;
  checkHealth: () => Promise<void>;
  // Phase B Safe Data Cleaning
  activeDataVersion?: 'raw' | 'cleaned';
  setActiveDataVersion?: (version: 'raw' | 'cleaned') => void;
  hasCleanedVersion?: boolean;
  setHasCleanedVersion?: (hasCleaned: boolean) => void;
  datasetQualityScore?: number | null;
  setDatasetQualityScore?: (score: number | null) => void;
  toggleActiveVersion?: (version: 'raw' | 'cleaned') => Promise<void>;
}

export const DatasetContext = createContext<DatasetContextType | undefined>(undefined);
