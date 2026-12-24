import React from 'react';
import { BrowserRouter, Routes, Route } from 'react-router-dom';
import { DatasetProvider } from './context/DatasetContext';
import { AppLayout } from './components/layout/AppLayout';
import { DashboardPage } from './pages/DashboardPage';
import { DatasetsPage } from './pages/DatasetsPage';
import { ProfilingPage } from './pages/ProfilingPage';
import { VisualizationPage } from './pages/VisualizationPage';
import { NLQueryPage } from './pages/NLQueryPage';
import { AnalysisPage } from './pages/AnalysisPage';
import { ReportsPage } from './pages/ReportsPage';
import { SettingsPage } from './pages/SettingsPage';
import { NotFoundPage } from './pages/NotFoundPage';
import { SharedDashboardPage } from './pages/SharedDashboardPage';

export const App: React.FC = () => {
  return (
    <DatasetProvider>
      <BrowserRouter>
        <Routes>
          {/* Public Read-Only Presentation View */}
          <Route path="/d/shared/:shareToken" element={<SharedDashboardPage />} />

          {/* Private App Layout Workspace */}
          <Route element={<AppLayout />}>
            <Route path="/" element={<DashboardPage />} />
            <Route path="/dashboards" element={<DashboardPage />} />
            <Route path="/dashboards/:idOrSlug" element={<DashboardPage />} />
            <Route path="/datasets" element={<DatasetsPage />} />
            <Route path="/profiling" element={<ProfilingPage />} />
            <Route path="/visualizations" element={<VisualizationPage />} />
            <Route path="/query" element={<NLQueryPage />} />
            <Route path="/analysis" element={<AnalysisPage />} />
            <Route path="/reports" element={<ReportsPage />} />
            <Route path="/settings" element={<SettingsPage />} />
            <Route path="*" element={<NotFoundPage />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </DatasetProvider>
  );
};

export default App;
