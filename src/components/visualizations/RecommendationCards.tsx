import React from 'react';
import type { ChartRecommendation, ChartConfigRequest } from '../../types/api';
import { Badge } from '../common/Badge';
import { Button } from '../common/Button';
import {
  BarChart3,
  LineChart,
  ScatterChart,
  Grid,
  PieChart,
  Box,
  Sparkles,
  ArrowRight,
} from 'lucide-react';

interface RecommendationCardsProps {
  recommendations: ChartRecommendation[];
  onApplyRecommendation: (config: Partial<ChartConfigRequest>) => void;
}

export const RecommendationCards: React.FC<RecommendationCardsProps> = ({
  recommendations,
  onApplyRecommendation,
}) => {
  if (!recommendations || recommendations.length === 0) return null;

  const getChartIcon = (type: string) => {
    switch (type) {
      case 'bar':
        return <BarChart3 className="w-4 h-4 text-indigo-600" />;
      case 'line':
        return <LineChart className="w-4 h-4 text-emerald-600" />;
      case 'scatter':
        return <ScatterChart className="w-4 h-4 text-amber-600" />;
      case 'histogram':
        return <BarChart3 className="w-4 h-4 text-purple-600" />;
      case 'box':
        return <Box className="w-4 h-4 text-rose-600" />;
      case 'heatmap':
        return <Grid className="w-4 h-4 text-cyan-600" />;
      case 'pie':
        return <PieChart className="w-4 h-4 text-yellow-600" />;
      default:
        return <BarChart3 className="w-4 h-4 text-slate-600" />;
    }
  };

  return (
    <div className="space-y-3">
      <div className="flex items-center gap-2">
        <Sparkles className="w-4 h-4 text-amber-500" />
        <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-700">
          Smart Visual Recommendations ({recommendations.length})
        </h3>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
        {recommendations.map((rec) => (
          <div
            key={rec.id}
            className="p-4 rounded-xl border border-slate-200 bg-white shadow-xs hover:border-indigo-300 hover:shadow-sm transition-all duration-150 flex flex-col justify-between gap-3 text-xs group"
          >
            <div className="space-y-2">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 font-semibold text-slate-900 truncate">
                  {getChartIcon(rec.chart_type)}
                  <span className="truncate">{rec.title}</span>
                </div>
                <Badge variant="indigo" size="sm">
                  {rec.badge_label}
                </Badge>
              </div>

              <p className="text-slate-600 leading-relaxed text-[11px] line-clamp-2">
                {rec.rationale}
              </p>
            </div>

            <div className="flex items-center justify-between pt-2 border-t border-slate-100">
              <span className="font-mono text-[10px] text-slate-400 capitalize">
                {rec.chart_type}
                {rec.aggregation !== 'none' ? ` (${rec.aggregation})` : ''}
              </span>

              <Button
                variant="ghost"
                size="sm"
                onClick={() =>
                  onApplyRecommendation({
                    chart_type: rec.chart_type,
                    x_column: rec.x_column,
                    y_column: rec.y_column,
                    aggregation: rec.aggregation,
                    title: rec.title,
                  })
                }
                className="text-[11px] h-7 px-2.5 py-0 text-indigo-600 hover:text-indigo-700 group-hover:bg-indigo-50"
                icon={<ArrowRight className="w-3 h-3" />}
              >
                Apply
              </Button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
