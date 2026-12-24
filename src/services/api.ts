import axios, { AxiosError } from 'axios';
import type { AxiosInstance, InternalAxiosRequestConfig } from 'axios';
import type {
  HealthResponse,
  DatasetMeta,
  DatasetListResponse,
  DatasetPreviewResponse,
  DatasetProfileResponse,
  QualityAssessmentResponse,
  CleaningHistoryResponse,
  ApplyCleaningRequest,
  CleanToggleResponse,
  DashboardConfig,
  DashboardListResponse,
  DashboardUpdateRequest,
  DashboardRenderDataResponse,
  FilterDefinition,
  DashboardFilterOptionsResponse,
  ChartboardInstructionResponse,
  ChartboardEditOperation,
  DashboardUndoResponse,
  DashboardShareResponse,
  SharedDashboardView,
  ChartConfigRequest,
  ChartDataResponse,
  ChartRecommendationsResponse,
  NLQueryRequest,
  NLQueryResponse,
  QuerySuggestionsResponse,
  AIStatusResponse,
  CorrelationRequest,
  CorrelationMatrixResponse,
  GroupSummaryRequest,
  GroupSummaryResponse,
  TrendAnalysisRequest,
  TrendAnalysisResponse,
  ForecastRequest,
  ForecastResponse,
  ExportReportRequest,
  ExportTableRequest,
  ReportMetadataResponse,
} from '../types/api';

const SESSION_STORAGE_KEY = 'insightai_session_id';

/**
 * Returns the current session ID, or initializes a stable UUID for this browser session.
 */
export function getOrCreateSessionId(): string {
  let sessionId = localStorage.getItem(SESSION_STORAGE_KEY);
  if (!sessionId) {
    sessionId = 'session_' + Math.random().toString(36).substring(2, 10) + Date.now().toString(36);
    localStorage.setItem(SESSION_STORAGE_KEY, sessionId);
  }
  return sessionId;
}

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api/v1';

export const apiClient: AxiosInstance = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000, // 30s for large file transfers
  headers: {
    'Content-Type': 'application/json',
  },
});

// Interceptor: Automatically inject session header
apiClient.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const sessionId = getOrCreateSessionId();
  if (config.headers) {
    config.headers['X-Session-ID'] = sessionId;
  }
  return config;
});

export interface FormattedError {
  code: string;
  message: string;
  status?: number;
  details?: unknown;
}

export function parseApiError(error: unknown): FormattedError {
  if (axios.isAxiosError(error)) {
    const axiosErr = error as AxiosError<{
      success?: boolean;
      error?: { code?: string; message?: string; details?: unknown };
    }>;
    if (axiosErr.response?.data?.error) {
      return {
        code: axiosErr.response.data.error.code || `HTTP_${axiosErr.response.status}`,
        message: axiosErr.response.data.error.message || axiosErr.message,
        status: axiosErr.response.status,
        details: axiosErr.response.data.error.details,
      };
    }
    if (axiosErr.code === 'ECONNABORTED') {
      return {
        code: 'TIMEOUT',
        message: 'Request timed out. Please check backend connectivity or try a smaller file.',
      };
    }
    if (axiosErr.code === 'ERR_NETWORK') {
      return {
        code: 'NETWORK_ERROR',
        message: 'Unable to connect to InsightAI backend server. Ensure backend is running on 127.0.0.1:8000.',
      };
    }
    return {
      code: `HTTP_${axiosErr.response?.status || 500}`,
      message: axiosErr.message || 'An unexpected network error occurred.',
      status: axiosErr.response?.status,
    };
  }

  return {
    code: 'UNKNOWN_ERROR',
    message: error instanceof Error ? error.message : 'An unknown error occurred.',
  };
}

/**
 * Triggers a browser download for a Blob payload with dynamic fallback naming.
 */
export function triggerBrowserDownload(blob: Blob, defaultFilename: string, contentDisposition?: string): void {
  let filename = defaultFilename;
  if (contentDisposition) {
    const filenameMatch = contentDisposition.match(/filename[^;=\n]*=((['"]).*?\2|[^;\n]*)/);
    if (filenameMatch && filenameMatch[1]) {
      filename = filenameMatch[1].replace(/['"]/g, '');
    }
  }

  const url = window.URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.setAttribute('download', filename);
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
}

export const api = {
  getHealth: async (): Promise<HealthResponse> => {
    const response = await apiClient.get<HealthResponse>('/health');
    return response.data;
  },

  // --- Dataset Endpoints (Phase 2) ---

  uploadDataset: async (
    file: File,
    onProgress?: (progressPercent: number) => void
  ): Promise<DatasetMeta> => {
    const formData = new FormData();
    formData.append('file', file);

    const response = await apiClient.post<DatasetMeta>('/datasets/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
      onUploadProgress: (progressEvent) => {
        if (progressEvent.total && onProgress) {
          const percent = Math.round((progressEvent.loaded * 100) / progressEvent.total);
          onProgress(percent);
        }
      },
    });
    return response.data;
  },

  listDatasets: async (): Promise<DatasetListResponse> => {
    const response = await apiClient.get<DatasetListResponse>('/datasets');
    return response.data;
  },

  getDataset: async (datasetId: string): Promise<DatasetMeta> => {
    const response = await apiClient.get<DatasetMeta>(`/datasets/${datasetId}`);
    return response.data;
  },

  getDatasetPreview: async (
    datasetId: string,
    page: number = 1,
    pageSize: number = 50,
    useCleaned?: boolean
  ): Promise<DatasetPreviewResponse> => {
    let url = `/datasets/${datasetId}/preview?page=${page}&page_size=${pageSize}`;
    if (useCleaned !== undefined) {
      url += `&use_cleaned=${useCleaned}`;
    }
    const response = await apiClient.get<DatasetPreviewResponse>(url);
    return response.data;
  },

  // --- Data Quality & Safe Cleaning (Phase B) ---

  getQualityAssessment: async (
    datasetId: string,
    useCleaned: boolean = false
  ): Promise<QualityAssessmentResponse> => {
    const response = await apiClient.get<QualityAssessmentResponse>(
      `/datasets/${datasetId}/clean/assess?use_cleaned=${useCleaned}`
    );
    return response.data;
  },

  applyAutoCleaning: async (
    datasetId: string,
    request?: ApplyCleaningRequest
  ): Promise<CleaningHistoryResponse> => {
    const response = await apiClient.post<CleaningHistoryResponse>(
      `/datasets/${datasetId}/clean/auto`,
      request || {}
    );
    return response.data;
  },

  getCleaningHistory: async (
    datasetId: string
  ): Promise<CleaningHistoryResponse> => {
    const response = await apiClient.get<CleaningHistoryResponse>(
      `/datasets/${datasetId}/clean/history`
    );
    return response.data;
  },

  toggleDatasetVersion: async (
    datasetId: string,
    version: 'raw' | 'cleaned'
  ): Promise<CleanToggleResponse> => {
    const response = await apiClient.post<CleanToggleResponse>(
      `/datasets/${datasetId}/clean/toggle`,
      { version }
    );
    return response.data;
  },

  revertCleaning: async (
    datasetId: string
  ): Promise<CleanToggleResponse> => {
    const response = await apiClient.post<CleanToggleResponse>(
      `/datasets/${datasetId}/clean/revert`
    );
    return response.data;
  },

  // --- Dashboard Endpoints (Phase C) ---

  generateDashboard: async (
    datasetId: string,
    title?: string,
    useCleaned?: boolean
  ): Promise<DashboardConfig> => {
    const response = await apiClient.post<DashboardConfig>(
      `/dashboards/auto-generate?dataset_id=${datasetId}`,
      { title, use_cleaned: useCleaned }
    );
    return response.data;
  },

  listDashboards: async (): Promise<DashboardListResponse> => {
    const response = await apiClient.get<DashboardListResponse>('/dashboards');
    return response.data;
  },

  getDashboard: async (dashboardId: string): Promise<DashboardConfig> => {
    const response = await apiClient.get<DashboardConfig>(`/dashboards/${dashboardId}`);
    return response.data;
  },

  updateDashboard: async (
    dashboardId: string,
    payload: DashboardUpdateRequest
  ): Promise<DashboardConfig> => {
    const response = await apiClient.put<DashboardConfig>(`/dashboards/${dashboardId}`, payload);
    return response.data;
  },

  deleteDashboard: async (
    dashboardId: string
  ): Promise<{ success: boolean; message?: string }> => {
    const response = await apiClient.delete<{ success: boolean; message?: string }>(
      `/dashboards/${dashboardId}`
    );
    return response.data;
  },

  renderDashboardData: async (
    dashboardId: string,
    filters?: FilterDefinition[]
  ): Promise<DashboardRenderDataResponse> => {
    const response = await apiClient.post<DashboardRenderDataResponse>(
      `/dashboards/${dashboardId}/render-data`,
      { filters: filters || [] }
    );
    return response.data;
  },

  getDashboardFilterOptions: async (
    dashboardId: string
  ): Promise<DashboardFilterOptionsResponse> => {
    const response = await apiClient.get<DashboardFilterOptionsResponse>(
      `/dashboards/${dashboardId}/filter-options`
    );
    return response.data;
  },

  interpretChartboardInstruction: async (
    dashboardId: string,
    instruction: string,
    targetChartId?: string | null
  ): Promise<ChartboardInstructionResponse> => {
    const response = await apiClient.post<ChartboardInstructionResponse>(
      `/dashboards/${dashboardId}/chartboard/interpret`,
      { instruction, target_chart_id: targetChartId }
    );
    return response.data;
  },

  applyChartboardOperation: async (
    dashboardId: string,
    operation: ChartboardEditOperation
  ): Promise<DashboardConfig> => {
    const response = await apiClient.post<DashboardConfig>(
      `/dashboards/${dashboardId}/chartboard/apply`,
      { operation }
    );
    return response.data;
  },

  undoDashboardEdit: async (
    dashboardId: string
  ): Promise<DashboardUndoResponse> => {
    const response = await apiClient.post<DashboardUndoResponse>(
      `/dashboards/${dashboardId}/undo`
    );
    return response.data;
  },

  shareDashboard: async (dashboardId: string): Promise<DashboardShareResponse> => {
    const response = await apiClient.post<DashboardShareResponse>(`/dashboards/${dashboardId}/share`);
    return response.data;
  },

  revokeDashboardShare: async (dashboardId: string): Promise<{ success: boolean; message?: string }> => {
    const response = await apiClient.delete<{ success: boolean; message?: string }>(`/dashboards/${dashboardId}/share`);
    return response.data;
  },

  getSharedDashboard: async (shareToken: string): Promise<SharedDashboardView> => {
    const response = await apiClient.get<SharedDashboardView>(`/shared/dashboards/${shareToken}`);
    return response.data;
  },

  renderSharedDashboardData: async (
    shareToken: string,
    filters?: FilterDefinition[]
  ): Promise<DashboardRenderDataResponse> => {
    const response = await apiClient.post<DashboardRenderDataResponse>(
      `/shared/dashboards/${shareToken}/render-data`,
      { filters: filters || [] }
    );
    return response.data;
  },

  getSharedDashboardFilterOptions: async (
    shareToken: string
  ): Promise<DashboardFilterOptionsResponse> => {
    const response = await apiClient.get<DashboardFilterOptionsResponse>(
      `/shared/dashboards/${shareToken}/filter-options`
    );
    return response.data;
  },

  selectWorksheet: async (
    datasetId: string,
    sheetName: string
  ): Promise<DatasetMeta> => {
    const response = await apiClient.post<DatasetMeta>(
      `/datasets/${datasetId}/select-sheet`,
      { sheet_name: sheetName }
    );
    return response.data;
  },

  renameDataset: async (
    datasetId: string,
    name: string
  ): Promise<DatasetMeta> => {
    const response = await apiClient.patch<DatasetMeta>(
      `/datasets/${datasetId}`,
      { name }
    );
    return response.data;
  },

  deleteDataset: async (
    datasetId: string
  ): Promise<{ success: boolean; message: string }> => {
    const response = await apiClient.delete<{ success: boolean; message: string }>(
      `/datasets/${datasetId}`
    );
    return response.data;
  },

  // --- Profiling Endpoints (Phase 3) ---

  getDatasetProfile: async (
    datasetId: string,
    forceRefresh: boolean = false
  ): Promise<DatasetProfileResponse> => {
    const response = await apiClient.get<DatasetProfileResponse>(
      `/datasets/${datasetId}/profile?force_refresh=${forceRefresh}`
    );
    return response.data;
  },

  // --- Visualization Endpoints (Phase 4) ---

  getChartRecommendations: async (
    datasetId: string
  ): Promise<ChartRecommendationsResponse> => {
    const response = await apiClient.get<ChartRecommendationsResponse>(
      `/datasets/${datasetId}/charts/recommendations`
    );
    return response.data;
  },

  getChartData: async (
    datasetId: string,
    config: ChartConfigRequest
  ): Promise<ChartDataResponse> => {
    const response = await apiClient.post<ChartDataResponse>(
      `/datasets/${datasetId}/charts/data`,
      config
    );
    return response.data;
  },

  // --- Natural Language Querying (NLQ) Endpoints (Phase 5) ---

  sendNLQuery: async (
    datasetId: string,
    request: NLQueryRequest
  ): Promise<NLQueryResponse> => {
    const response = await apiClient.post<NLQueryResponse>(
      `/datasets/${datasetId}/query`,
      request
    );
    return response.data;
  },

  getQuerySuggestions: async (
    datasetId: string
  ): Promise<QuerySuggestionsResponse> => {
    const response = await apiClient.get<QuerySuggestionsResponse>(
      `/datasets/${datasetId}/query/suggestions`
    );
    return response.data;
  },

  getAIStatus: async (): Promise<AIStatusResponse> => {
    const response = await apiClient.get<AIStatusResponse>('/query/status');
    return response.data;
  },

  // --- Advanced Analytics Endpoints (Phase 6) ---

  getCorrelationMatrix: async (
    datasetId: string,
    request: CorrelationRequest
  ): Promise<CorrelationMatrixResponse> => {
    const response = await apiClient.post<CorrelationMatrixResponse>(
      `/datasets/${datasetId}/analysis/correlation`,
      request
    );
    return response.data;
  },

  getGroupSummary: async (
    datasetId: string,
    request: GroupSummaryRequest
  ): Promise<GroupSummaryResponse> => {
    const response = await apiClient.post<GroupSummaryResponse>(
      `/datasets/${datasetId}/analysis/group-summary`,
      request
    );
    return response.data;
  },

  getTrendAnalysis: async (
    datasetId: string,
    request: TrendAnalysisRequest
  ): Promise<TrendAnalysisResponse> => {
    const response = await apiClient.post<TrendAnalysisResponse>(
      `/datasets/${datasetId}/analysis/trends`,
      request
    );
    return response.data;
  },

  getForecast: async (
    datasetId: string,
    request: ForecastRequest
  ): Promise<ForecastResponse> => {
    const response = await apiClient.post<ForecastResponse>(
      `/datasets/${datasetId}/analysis/forecast`,
      request
    );
    return response.data;
  },

  // --- Reports & Exports Endpoints (Phase 7) ---

  getReportMetadata: async (datasetId: string): Promise<ReportMetadataResponse> => {
    const response = await apiClient.get<ReportMetadataResponse>(
      `/datasets/${datasetId}/export/metadata`
    );
    return response.data;
  },

  exportDatasetCsv: async (
    datasetId: string,
    columns?: string[],
    limit?: number
  ): Promise<{ blob: Blob; filename: string }> => {
    const params = new URLSearchParams();
    if (columns && columns.length > 0) {
      params.append('columns', columns.join(','));
    }
    if (limit) {
      params.append('limit', String(limit));
    }
    const queryString = params.toString() ? `?${params.toString()}` : '';
    const response = await apiClient.get(
      `/datasets/${datasetId}/export/csv${queryString}`,
      { responseType: 'blob' }
    );
    const contentDisposition = response.headers['content-disposition'];
    let filename = `dataset_${datasetId}.csv`;
    if (contentDisposition) {
      const match = contentDisposition.match(/filename[^;=\n]*=((['"]).*?\2|[^;\n]*)/);
      if (match && match[1]) filename = match[1].replace(/['"]/g, '');
    }
    return { blob: response.data as Blob, filename };
  },

  exportDatasetExcel: async (
    datasetId: string,
    columns?: string[],
    limit?: number,
    includeSummary: boolean = true
  ): Promise<{ blob: Blob; filename: string }> => {
    const params = new URLSearchParams();
    if (columns && columns.length > 0) {
      params.append('columns', columns.join(','));
    }
    if (limit) {
      params.append('limit', String(limit));
    }
    params.append('include_summary', String(includeSummary));
    const response = await apiClient.get(
      `/datasets/${datasetId}/export/excel?${params.toString()}`,
      { responseType: 'blob' }
    );
    const contentDisposition = response.headers['content-disposition'];
    let filename = `dataset_${datasetId}.xlsx`;
    if (contentDisposition) {
      const match = contentDisposition.match(/filename[^;=\n]*=((['"]).*?\2|[^;\n]*)/);
      if (match && match[1]) filename = match[1].replace(/['"]/g, '');
    }
    return { blob: response.data as Blob, filename };
  },

  exportDatasetPdf: async (
    datasetId: string,
    request?: ExportReportRequest
  ): Promise<{ blob: Blob; filename: string }> => {
    const payload = request || {
      title: 'Executive Data Analysis & Quality Audit',
      include_summary: true,
      include_profiling: true,
      include_correlations: true,
      include_quality_warnings: true,
    };
    const response = await apiClient.post(
      `/datasets/${datasetId}/export/pdf`,
      payload,
      { responseType: 'blob' }
    );
    const contentDisposition = response.headers['content-disposition'];
    let filename = `insightai_report_${datasetId}.pdf`;
    if (contentDisposition) {
      const match = contentDisposition.match(/filename[^;=\n]*=((['"]).*?\2|[^;\n]*)/);
      if (match && match[1]) filename = match[1].replace(/['"]/g, '');
    }
    return { blob: response.data as Blob, filename };
  },

  exportCustomTable: async (
    request: ExportTableRequest
  ): Promise<{ blob: Blob; filename: string }> => {
    const response = await apiClient.post(
      '/datasets/exports/table',
      request,
      { responseType: 'blob' }
    );
    const contentDisposition = response.headers['content-disposition'];
    let filename = `${request.filename || 'export'}.${request.format}`;
    if (contentDisposition) {
      const match = contentDisposition.match(/filename[^;=\n]*=((['"]).*?\2|[^;\n]*)/);
      if (match && match[1]) filename = match[1].replace(/['"]/g, '');
    }
    return { blob: response.data as Blob, filename };
  },
};
