import { motion } from "motion/react";
import { useState, type PointerEvent } from "react";
import type { Point } from "../types";
import { useT } from "../i18n";

export interface Series { name: string; color: string; points: Point[]; step?: boolean; area?: boolean; }

const W = 640, H = 320, M = { l: 44, r: 12, t: 12, b: 36 };

/** Chemin SVG : segments droits (ROC) ou escalier « avant » (précision-rappel). */
function path(points: Point[], sx: (v: number) => number, sy: (v: number) => number, step: boolean) {
  return points.map((p, i) => {
    if (i === 0) return `M${sx(p.x)},${sy(p.y)}`;
    return step ? `V${sy(p.y)}H${sx(p.x)}` : `L${sx(p.x)},${sy(p.y)}`;
  }).join("");
}

/** Valeur de la courbe à l'abscisse x, avec la même géométrie que le dessin. */
export function valueAt(points: Point[], x: number, step: boolean): number {
  const i = points.findIndex((p) => p.x >= x);
  if (i === -1) return points[points.length - 1].y;
  if (i === 0 || step) return points[i].y;
  const a = points[i - 1], b = points[i];
  return b.x === a.x ? b.y : a.y + ((x - a.x) / (b.x - a.x)) * (b.y - a.y);
}

/** Courbes interactives dessinées à la main : survol = lecture des valeurs. */
export function LineChart({ series, xLabel, yLabel, xDomain = [0, 1], yDomain = [0, 1], markers = [], format = (v) => v.toFixed(2), height = H, onPick }: {
  series: Series[]; xLabel: string; yLabel: string; xDomain?: [number, number]; yDomain?: [number, number];
  markers?: { x: number; color: string; label: string }[]; format?: (v: number) => string; height?: number; onPick?: (x: number) => void;
}) {
  const t = useT();
  const [hover, setHover] = useState<number | null>(null);
  const sx = (v: number) => M.l + ((v - xDomain[0]) / (xDomain[1] - xDomain[0])) * (W - M.l - M.r);
  const sy = (v: number) => height - M.b - ((v - yDomain[0]) / (yDomain[1] - yDomain[0] || 1)) * (height - M.t - M.b);
  const read = (e: PointerEvent<SVGSVGElement>) => {
    const box = e.currentTarget.getBoundingClientRect();
    const x = xDomain[0] + ((((e.clientX - box.left) / box.width) * W - M.l) / (W - M.l - M.r)) * (xDomain[1] - xDomain[0]);
    return Math.min(xDomain[1], Math.max(xDomain[0], x));
  };
  return (
    <div>
      <svg viewBox={`0 0 ${W} ${height}`} className="w-full touch-pan-y select-none" role="img" aria-label={t("shared.chart.aria", { y: yLabel, x: xLabel })}
        onPointerMove={(e) => setHover(read(e))} onPointerLeave={() => setHover(null)} onClick={(e) => onPick?.(read(e as unknown as PointerEvent<SVGSVGElement>))}>
        {[0, 0.25, 0.5, 0.75, 1].map((t) => {
          const y = yDomain[0] + t * (yDomain[1] - yDomain[0]), x = xDomain[0] + t * (xDomain[1] - xDomain[0]);
          return (
            <g key={t} fontSize="11" fill="var(--muted)">
              <line x1={M.l} x2={W - M.r} y1={sy(y)} y2={sy(y)} stroke="var(--line)" />
              <text x={M.l - 8} y={sy(y) + 4} textAnchor="end">{format(y)}</text>
              <text x={sx(x)} y={height - M.b + 16} textAnchor="middle">{x.toFixed(2)}</text>
            </g>
          );
        })}
        <text x={W - M.r} y={height - 2} textAnchor="end" fontSize="11" fill="var(--muted)">{xLabel}</text>
        {series.map((s) => (
          <g key={s.name}>
            {s.area && <path d={`${path(s.points, sx, sy, !!s.step)}V${sy(yDomain[0])}H${sx(s.points[0].x)}Z`} fill={s.color} opacity="0.1" />}
            <motion.path d={path(s.points, sx, sy, !!s.step)} fill="none" stroke={s.color} strokeWidth="2" strokeLinejoin="round"
              initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 0.9 }} />
          </g>
        ))}
        {markers.map((m) => (
          <g key={m.label}>
            <line x1={sx(m.x)} x2={sx(m.x)} y1={M.t} y2={height - M.b} stroke={m.color} strokeDasharray="4 4" />
            <text x={sx(m.x) + 5} y={M.t + 10} fontSize="11" fill={m.color}>{m.label}</text>
          </g>
        ))}
        {hover !== null && (
          <g pointerEvents="none">
            <line x1={sx(hover)} x2={sx(hover)} y1={M.t} y2={height - M.b} stroke="var(--muted)" />
            {series.map((s) => <circle key={s.name} cx={sx(hover)} cy={sy(valueAt(s.points, hover, !!s.step))} r="4" fill={s.color} stroke="var(--bg)" strokeWidth="2" />)}
          </g>
        )}
      </svg>
      <ul className="mt-2 flex min-h-5 flex-wrap gap-x-5 gap-y-1 text-xs">
        {hover !== null && <li className="muted">{xLabel} {hover.toFixed(2)}</li>}
        {series.map((s) => (
          <li key={s.name} className="flex items-center gap-1.5">
            <span className="h-0.5 w-4" style={{ background: s.color }} />{s.name}
            {hover !== null && <b className="font-mono">{format(valueAt(s.points, hover, !!s.step))}</b>}
          </li>
        ))}
      </ul>
    </div>
  );
}

export interface BarGroup { label: string; values: number[]; }

/** Barres verticales groupées, avec lecture au survol. */
export function Bars({ data, names, colors, height = 190, format = (v) => String(Math.round(v)), scale = (v) => v }: {
  data: BarGroup[]; names: string[]; colors: string[]; height?: number; format?: (v: number) => string; scale?: (v: number) => number;
}) {
  const t = useT();
  const [active, setActive] = useState<number | null>(null);
  const max = Math.max(1e-9, ...data.flatMap((d) => d.values.map(scale)));
  return (
    <div>
      <div className="flex items-end gap-[3px] border-b border-line" style={{ height }} onPointerLeave={() => setActive(null)}>
        {data.map((d, i) => (
          <button key={d.label} className="flex h-full min-w-0 flex-1 items-end justify-center gap-px" onPointerEnter={() => setActive(i)} onFocus={() => setActive(i)}
            aria-label={t("shared.bars.aria", { label: d.label, values: d.values.map((v, j) => `${names[j]} ${format(v)}`).join(", ") })}>
            {d.values.map((v, j) => (
              <motion.span key={j} className="w-full max-w-7 rounded-t-[3px]" style={{ background: colors[j], opacity: active === null || active === i ? 1 : 0.35 }}
                initial={{ height: 0 }} animate={{ height: `${v > 0 ? Math.max((scale(v) / max) * 100, 1.5) : 0}%` }} transition={{ duration: 0.6, delay: i * 0.012 }} />
            ))}
          </button>
        ))}
      </div>
      <div className="muted mt-1 flex justify-between text-[11px]"><span>{data[0]?.label}</span><span>{data[data.length - 1]?.label}</span></div>
      <p className="mt-1 flex min-h-5 flex-wrap gap-x-4 text-xs">
        {active !== null && <span className="muted">{data[active].label}</span>}
        {names.map((n, j) => (
          <span key={n} className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-sm" style={{ background: colors[j] }} />{n}
            {active !== null && <b className="font-mono">{format(data[active].values[j])}</b>}</span>
        ))}
      </p>
    </div>
  );
}
