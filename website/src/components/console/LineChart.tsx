"use client";
// Minimal SVG line chart for the analysis timeline: 2px lines, recessive grid, optional dashed
// threshold, vertical event markers, legend for >= 2 series, hover crosshair + tooltip.
import { useMemo, useRef, useState } from "react";

export type Series = { key: string; label: string; color: string };
type Row = Record<string, number | string | boolean>;

export default function LineChart({ data, x, series, height = 220, threshold, markers = [], yLabel }: {
  data: Row[]; x: string; series: Series[]; height?: number; threshold?: number;
  markers?: { x: number; label: string; color: string }[]; yLabel?: string;
}) {
  const ref = useRef<SVGSVGElement>(null);
  const [hover, setHover] = useState<number | null>(null);
  const W = 1000, H = height, P = { l: 44, r: 16, t: 14, b: 28 };
  const xs = data.map((d) => Number(d[x]));
  const x0 = Math.min(...xs), x1 = Math.max(...xs);
  const sx = (v: number) => P.l + ((v - x0) / Math.max(x1 - x0, 1e-6)) * (W - P.l - P.r);
  const sy = (v: number) => P.t + (1 - v) * (H - P.t - P.b);
  const paths = useMemo(() => series.map((s) => data.map((d, i) =>
    `${i ? "L" : "M"}${sx(Number(d[x])).toFixed(1)},${sy(Number(d[s.key] ?? 0)).toFixed(1)}`).join("")),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [data, series, x, H]);
  const ticks = useMemo(() => {
    const step = Math.max(1, Math.ceil((x1 - x0) / 8 / 5) * 5);
    const out: number[] = [];
    for (let v = Math.ceil(x0 / step) * step; v <= x1; v += step) out.push(v);
    return out;
  }, [x0, x1]);

  const onMove = (e: React.MouseEvent) => {
    const r = ref.current!.getBoundingClientRect();
    const px = ((e.clientX - r.left) / r.width) * W;
    const v = x0 + ((px - P.l) / (W - P.l - P.r)) * (x1 - x0);
    let best = 0;
    for (let i = 1; i < xs.length; i++) if (Math.abs(xs[i] - v) < Math.abs(xs[best] - v)) best = i;
    setHover(best);
  };
  const h = hover !== null ? data[hover] : null;

  return (
    <div className="relative">
      {series.length > 1 && (
        <div className="mb-2 flex flex-wrap gap-4">
          {series.map((s) => (
            <span key={s.key} className="flex items-center gap-2 font-mono text-[10.5px] uppercase tracking-wider text-slate-300">
              <span className="h-0.5 w-4 rounded" style={{ background: s.color }} />{s.label}
            </span>
          ))}
        </div>
      )}
      <svg ref={ref} viewBox={`0 0 ${W} ${H}`} className="w-full" style={{ height }} preserveAspectRatio="none"
           onMouseMove={onMove} onMouseLeave={() => setHover(null)} role="img" aria-label={yLabel}>
        {[0, 0.25, 0.5, 0.75, 1].map((v) => (
          <g key={v}>
            <line x1={P.l} x2={W - P.r} y1={sy(v)} y2={sy(v)} stroke="rgba(148,163,184,.10)" />
            <text x={P.l - 8} y={sy(v) + 3} textAnchor="end" fontSize="10" fill="#64748b" fontFamily="monospace">{v.toFixed(2)}</text>
          </g>
        ))}
        {ticks.map((t) => (
          <text key={t} x={sx(t)} y={H - 8} textAnchor="middle" fontSize="10" fill="#64748b" fontFamily="monospace">{t}s</text>
        ))}
        {threshold !== undefined && (
          <line x1={P.l} x2={W - P.r} y1={sy(threshold)} y2={sy(threshold)} stroke="#cbd5e1" strokeDasharray="5 5" strokeWidth="1" opacity=".6" />
        )}
        {markers.map((m, i) => (
          <line key={i} x1={sx(m.x)} x2={sx(m.x)} y1={P.t} y2={H - P.b} stroke={m.color} strokeWidth="1.5" opacity=".9" />
        ))}
        {series.map((s, i) => (
          <path key={s.key} d={paths[i]} fill="none" stroke={s.color} strokeWidth="2" vectorEffect="non-scaling-stroke"
                strokeLinejoin="round" strokeLinecap="round" />
        ))}
        {h && (
          <line x1={sx(Number(h[x]))} x2={sx(Number(h[x]))} y1={P.t} y2={H - P.b} stroke="rgba(226,232,240,.5)" strokeWidth="1" />
        )}
      </svg>
      {h && (
        <div className="pointer-events-none absolute top-8 z-10 min-w-[170px] rounded-lg border border-white/15 bg-void/95 p-2.5 font-mono text-[11px] shadow-xl"
             style={{ left: `clamp(0px, calc(${(sx(Number(h[x])) / W) * 100}% + 12px), calc(100% - 190px))` }}>
          <div className="mb-1 text-slate-400">t = {Number(h[x]).toFixed(1)} s</div>
          {series.map((s) => (
            <div key={s.key} className="flex items-center justify-between gap-4">
              <span className="flex items-center gap-1.5 text-slate-300"><span className="h-2 w-2 rounded-sm" style={{ background: s.color }} />{s.label}</span>
              <span className="text-slate-100">{Number(h[s.key] ?? 0).toFixed(3)}</span>
            </div>
          ))}
          {typeof h.predicted === "string" && <div className="mt-1 text-slate-400">state: <span className="text-slate-100">{h.predicted}</span></div>}
        </div>
      )}
    </div>
  );
}
