import React from 'react';

export interface StateLoadingProps {
  title?: string;
  subtitle?: string;
  fullPage?: boolean;
}

export const StateLoading: React.FC<StateLoadingProps> = ({
  title = 'Loading...',
  subtitle = 'Please wait while we process your request',
  fullPage = false,
}) => {
  const content = (
    <div className="flex flex-col items-center justify-center text-center p-8">
      <div className="relative flex items-center justify-center mb-4">
        <div className="w-10 h-10 border-4 border-indigo-100 border-t-indigo-600 rounded-full animate-spin" />
      </div>
      <h4 className="text-sm font-semibold text-slate-800">{title}</h4>
      <p className="text-xs text-slate-500 mt-1">{subtitle}</p>
    </div>
  );

  if (fullPage) {
    return (
      <div className="min-h-[60vh] flex items-center justify-center">
        {content}
      </div>
    );
  }

  return content;
};
