import React, { useState, useEffect, useCallback } from 'react';
import { api, getOrCreateSessionId } from '../services/api';
import type { DatasetMeta, HealthResponse } from '../types/api';
import { DatasetContext } from './DatasetContextDefinition';

export const DatasetProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [sessionId] = useState<string>(() => getOrCreateSessionId());
  const [activeDataset, setActiveDataset] = useState<DatasetMeta | null>(null);
  const [datasets, setDatasets] = useState<DatasetMeta[]>([]);
  const [isLoadingDatasets, setIsLoadingDatasets] = useState<boolean>(false);
  const [backendHealth, setBackendHealth] = useState<HealthResponse | null>(null);
  const [isBackendOnline, setIsBackendOnline] = useState<boolean>(false);
  const [isCheckingHealth, setIsCheckingHealth] = useState<boolean>(false);

  // Phase B Safe Data Cleaning state
  const [activeDataVersion, setActiveDataVersion] = useState<'raw' | 'cleaned'>('raw');
  const [hasCleanedVersion, setHasCleanedVersion] = useState<boolean>(false);
  const [datasetQualityScore, setDatasetQualityScore] = useState<number | null>(null);

  const toggleActiveVersion = useCallback(async (version: 'raw' | 'cleaned') => {
    if (!activeDataset) return;
    try {
      const res = await api.toggleDatasetVersion(activeDataset.id, version);
      setActiveDataVersion(res.active_version === 'cleaned' ? 'cleaned' : 'raw');
    } catch (err) {
      console.error('Failed to toggle dataset version:', err);
      throw err;
    }
  }, [activeDataset]);

  // Synchronize cleaning status whenever active dataset changes
  useEffect(() => {
    let isMounted = true;

    const loadCleanState = async () => {
      if (!activeDataset) {
        if (isMounted) {
          setActiveDataVersion('raw');
          setHasCleanedVersion(false);
          setDatasetQualityScore(null);
        }
        return;
      }

      try {
        const history = await api.getCleaningHistory(activeDataset.id);
        if (isMounted) {
          setHasCleanedVersion(history.has_cleaned_version);
          setActiveDataVersion(history.active_version === 'cleaned' ? 'cleaned' : 'raw');
          setDatasetQualityScore(history.quality_score_after ?? history.quality_score_before ?? null);
        }
      } catch {
        // Fallback if not evaluated yet
      }
    };
    loadCleanState();
    return () => {
      isMounted = false;
    };
  }, [activeDataset]);

  const checkHealth = useCallback(async () => {
    setIsCheckingHealth(true);
    try {
      const health = await api.getHealth();
      setBackendHealth(health);
      setIsBackendOnline(health.status === 'healthy');
    } catch {
      setIsBackendOnline(false);
      setBackendHealth(null);
    } finally {
      setIsCheckingHealth(false);
    }
  }, []);

  const fetchDatasets = useCallback(async () => {
    setIsLoadingDatasets(true);
    try {
      const res = await api.listDatasets();
      setDatasets(res.datasets);
      setActiveDataset((prev) => {
        if (!prev && res.datasets.length > 0) {
          return res.datasets[0];
        }
        if (prev) {
          const stillExists = res.datasets.find((d) => d.id === prev.id);
          return stillExists || (res.datasets.length > 0 ? res.datasets[0] : null);
        }
        return null;
      });
    } catch {
      // Offline or network error
    } finally {
      setIsLoadingDatasets(false);
    }
  }, []);

  useEffect(() => {
    let isMounted = true;
    const fetchInitialData = async () => {
      try {
        const health = await api.getHealth();
        if (isMounted) {
          setBackendHealth(health);
          setIsBackendOnline(health.status === 'healthy');
        }
        // Fetch datasets once online
        await fetchDatasets();
      } catch {
        if (isMounted) {
          setIsBackendOnline(false);
          setBackendHealth(null);
        }
      }
    };

    fetchInitialData();
    const interval = setInterval(checkHealth, 30000);
    return () => {
      isMounted = false;
      clearInterval(interval);
    };
  }, [checkHealth, fetchDatasets]);

  return (
    <DatasetContext.Provider
      value={{
        sessionId,
        activeDataset,
        setActiveDataset,
        datasets,
        setDatasets,
        isLoadingDatasets,
        fetchDatasets,
        backendHealth,
        isBackendOnline,
        isCheckingHealth,
        checkHealth,
        activeDataVersion,
        setActiveDataVersion,
        hasCleanedVersion,
        setHasCleanedVersion,
        datasetQualityScore,
        setDatasetQualityScore,
        toggleActiveVersion,
      }}
    >
      {children}
    </DatasetContext.Provider>
  );
};
