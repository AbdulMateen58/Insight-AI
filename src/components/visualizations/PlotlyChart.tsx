import { useEffect, useRef, useState, useImperativeHandle, forwardRef } from 'react';
import Plotly from 'plotly.js-dist-min';
import type { ChartSeries } from '../../types/api';

export interface PlotlyChartRef {
  downloadPng: (filename?: string) => Promise<void>;
  downloadSvg: (filename?: string) => Promise<void>;
}

export interface PlotlyChartProps {
  series: ChartSeries[];
  title?: string;
  xLabel?: string | null;
  yLabel?: string | null;
  zLabel?: string | null;
  chartType: string;
  className?: string;
  onPointClick?: (point: { val: unknown; x: unknown; y: unknown; label?: string }) => void;
}

export const PlotlyChart = forwardRef<PlotlyChartRef, PlotlyChartProps>(({
  series,
  title,
  xLabel,
  yLabel,
  zLabel,
  chartType,
  className = '',
  onPointClick,
}, ref) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const [isRendered, setIsRendered] = useState<boolean>(false);

  // Expose export actions via ref
  useImperativeHandle(ref, () => ({
    downloadPng: async (filename?: string) => {
      if (containerRef.current) {
        await Plotly.downloadImage(containerRef.current, {
          format: 'png',
          width: 1280,
          height: 720,
          filename: filename || title || 'insightai_chart',
        });
      }
    },
    downloadSvg: async (filename?: string) => {
      if (containerRef.current) {
        await Plotly.downloadImage(containerRef.current, {
          format: 'svg',
          width: 1280,
          height: 720,
          filename: filename || title || 'insightai_chart',
        });
      }
    },
  }));

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    if (!series || series.length === 0) {
      Plotly.purge(container);
      return;
    }

    const isPie = chartType === 'pie';
    const isHeatmap = chartType === 'heatmap';
    const is3D = chartType === 'scatter3d' || series.some((s) => s.type === 'scatter3d');

    // Tailored layout styling
    const layout: Record<string, unknown> = {
      title: title
        ? {
            text: title,
            font: { family: 'Inter, system-ui, sans-serif', size: 14, color: '#0f172a', weight: 'bold' },
            x: 0.02,
            xanchor: 'left',
          }
        : undefined,
      autosize: true,
      margin: {
        l: isPie || is3D ? 30 : 60,
        r: isPie || is3D ? 30 : 30,
        t: title ? 50 : 25,
        b: isPie || is3D ? 30 : 60,
      },
      font: { family: 'Inter, system-ui, sans-serif', size: 12, color: '#475569' },
      paper_bgcolor: 'transparent',
      plot_bgcolor: 'transparent',
      hoverlabel: {
        bgcolor: '#0f172a',
        bordercolor: '#1e293b',
        font: { family: 'Inter, system-ui, sans-serif', color: '#f8fafc', size: 11 },
      },
      colorway: [
        '#6366f1',
        '#10b981',
        '#f59e0b',
        '#f43f5e',
        '#06b6d4',
        '#8b5cf6',
        '#ec4899',
        '#14b8a6',
        '#64748b',
      ],
      showlegend: series.length > 1 || isPie,
      legend: {
        orientation: 'h',
        y: -0.2,
        x: 0.5,
        xanchor: 'center',
        font: { size: 11, color: '#64748b' },
      },
    };

    if (is3D) {
      layout.scene = {
        xaxis: { title: { text: xLabel || 'X-Axis' }, gridcolor: '#e2e8f0', zerolinecolor: '#cbd5e1' },
        yaxis: { title: { text: yLabel || 'Y-Axis' }, gridcolor: '#e2e8f0', zerolinecolor: '#cbd5e1' },
        zaxis: { title: { text: zLabel || 'Z-Axis' }, gridcolor: '#e2e8f0', zerolinecolor: '#cbd5e1' },
        camera: {
          eye: { x: 1.4, y: 1.4, z: 1.2 },
        },
      };
    } else if (!isPie && !isHeatmap) {
      layout.xaxis = {
        title: xLabel ? { text: xLabel, font: { size: 12, color: '#334155' } } : undefined,
        gridcolor: '#f1f5f9',
        zerolinecolor: '#cbd5e1',
        tickfont: { color: '#64748b', size: 11 },
      };
      layout.yaxis = {
        title: yLabel ? { text: yLabel, font: { size: 12, color: '#334155' } } : undefined,
        gridcolor: '#f1f5f9',
        zerolinecolor: '#cbd5e1',
        tickfont: { color: '#64748b', size: 11 },
      };
    }

    const config: Record<string, unknown> = {
      responsive: true,
      displayModeBar: is3D, // Enable 3D rotation/zoom controls in Plotly modebar
    };

    // Cast series objects for Plotly compatibility
    const plotlyTraces = series as unknown as Plotly.Data[];

    Plotly.react(container, plotlyTraces, layout as unknown as Partial<Plotly.Layout>, config).then(() => {
      setIsRendered(true);

      // Attach click handler for interactive cross-filtering
      if (onPointClick && (container as unknown as { on?: (evt: string, cb: (data: unknown) => void) => void }).on) {
        (container as unknown as { on: (evt: string, cb: (data: unknown) => void) => void }).on(
          'plotly_click',
          (data: unknown) => {
            const plotData = data as {
              points?: Array<{ x?: unknown; y?: unknown; label?: string }>;
            };
            if (plotData?.points && plotData.points.length > 0) {
              const pt = plotData.points[0];
              const val = pt.label !== undefined ? pt.label : pt.x;
              if (val !== undefined && val !== null) {
                onPointClick({ val, x: pt.x, y: pt.y, label: pt.label });
              }
            }
          }
        );
      }
    });

    // Resize observer for seamless responsive container resizing
    const resizeObserver = new ResizeObserver(() => {
      if (container) {
        Plotly.Plots.resize(container);
      }
    });
    resizeObserver.observe(container);

    return () => {
      resizeObserver.disconnect();
      if (container) {
        Plotly.purge(container);
      }
    };
  }, [series, title, xLabel, yLabel, zLabel, chartType, onPointClick]);

  return (
    <div className={`relative w-full h-full min-h-[420px] ${className}`}>
      <div ref={containerRef} className="w-full h-full min-h-[420px]" />
      {!isRendered && (
        <div className="absolute inset-0 flex items-center justify-center bg-slate-50/50">
          <div className="w-8 h-8 border-3 border-indigo-200 border-t-indigo-600 rounded-full animate-spin" />
        </div>
      )}
    </div>
  );
});

PlotlyChart.displayName = 'PlotlyChart';
