import React, { useState } from 'react';
import { Outlet } from 'react-router-dom';
import { Sidebar } from './Sidebar';
import { Topbar } from './Topbar';

export const AppLayout: React.FC = () => {
  const [isCollapsed, setIsCollapsed] = useState<boolean>(false);

  return (
    <div className="min-h-screen bg-slate-50 flex">
      {/* Sidebar Navigation */}
      <Sidebar isCollapsed={isCollapsed} setIsCollapsed={setIsCollapsed} />

      {/* Main Content Viewport */}
      <div
        className={`flex-1 flex flex-col transition-all duration-200 min-w-0 ${
          isCollapsed ? 'ml-16' : 'ml-60'
        }`}
      >
        {/* Fixed Topbar */}
        <Topbar isCollapsed={isCollapsed} />

        {/* Page Content Container */}
        <main className="flex-1 mt-14 p-6 md:p-8 max-w-[1600px] w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
};
