import React from 'react';
import { Sparkles } from 'lucide-react';

interface SuggestedQuestionsBarProps {
  suggestions: string[];
  onSelect: (question: string) => void;
  isLoading?: boolean;
}

export const SuggestedQuestionsBar: React.FC<SuggestedQuestionsBarProps> = ({
  suggestions,
  onSelect,
  isLoading = false,
}) => {
  if (suggestions.length === 0) {
    return null;
  }

  return (
    <div className="space-y-2">
      <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-500 uppercase tracking-wide">
        <Sparkles className="w-3.5 h-3.5 text-indigo-500" />
        <span>Suggested Questions</span>
      </div>
      <div className="flex flex-wrap gap-2">
        {suggestions.map((q, idx) => (
          <button
            key={idx}
            disabled={isLoading}
            onClick={() => onSelect(q)}
            className="text-xs bg-white text-slate-700 hover:text-indigo-600 hover:bg-indigo-50/70 border border-slate-200 hover:border-indigo-200 px-3 py-1.5 rounded-full transition-all duration-150 shadow-2xs disabled:opacity-50 disabled:pointer-events-none text-left flex items-center gap-1.5"
          >
            <span className="w-1.5 h-1.5 rounded-full bg-indigo-500 shrink-0" />
            <span>{q}</span>
          </button>
        ))}
      </div>
    </div>
  );
};
