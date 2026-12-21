import { Maximize2, TriangleAlert } from "lucide-react";
import { animate, useReducedMotion } from "motion/react";
import { Component, useEffect, useRef, useState, type ReactNode } from "react";
import { riskColor } from "../lib/format";
import { translate, useT, type Lang } from "../i18n";
import type { RiskLevel } from "../types";

/** En-tête éditorial : un grand titre léger, une phrase, des actions. */
export function PageHeader({ title, children, actions }: { title: ReactNode; children?: ReactNode; actions?: ReactNode }) {
  return (
    <header className="mb-8 flex flex-wrap items-end justify-between gap-6">
      <div className="max-w-3xl">
        <h1 className="display text-4xl md:text-5xl">{title}</h1>
        {children && <p className="muted mt-4 max-w-xl text-[15px] leading-relaxed">{children}</p>}
      </div>
      {actions}
    </header>
  );
}

export function toggleFullscreen(element: HTMLElement | null) {
  if (document.fullscreenElement) void document.exitFullscreen();
  else void element?.requestFullscreen?.().catch(() => undefined);
}

/** Région ouverte (filet supérieur), agrandissable en plein écran. */
export function Panel({ title, hint, children, className = "", expandable = false }: {
  title?: string; hint?: string; children: ReactNode; className?: string; expandable?: boolean;
}) {
  const t = useT();
  const ref = useRef<HTMLElement>(null);
  return (
    <section ref={ref} className={`region bg-bg ${expandable ? "overflow-auto [&:fullscreen]:p-10" : ""} ${className}`}>
      {title && (
        <div className="mb-4 flex items-start justify-between gap-3">
          <div>
            <h2 className="text-[17px] font-bold tracking-tight">{title}</h2>
            {hint && <p className="muted mt-1 text-xs">{hint}</p>}
          </div>
          {expandable && (
            <button className="btn btn-icon" aria-label={t("shared.fullscreen", { title })} onClick={() => toggleFullscreen(ref.current)}>
              <Maximize2 size={13} />
            </button>
          )}
        </div>
      )}
      {children}
    </section>
  );
}

/** Nombre animé : interpole de l'ancienne valeur vers la nouvelle. */
export function CountUp({ value, format }: { value: number; format: (v: number) => string }) {
  const [shown, setShown] = useState(value);
  const previous = useRef(0);
  const reduced = useReducedMotion();
  useEffect(() => {
    if (reduced) { setShown(value); return; }
    const controls = animate(previous.current, value, { duration: 0.6, onUpdate: setShown });
    previous.current = value;
    return () => controls.stop();
  }, [value, reduced]);
  return <>{format(shown)}</>;
}

/** Grande valeur typographique, sans boîte. */
export function Figure({ label, value, note, color, size = "text-4xl" }: {
  label: string; value: ReactNode; note?: string; color?: string; size?: string;
}) {
  return (
    <div className="min-w-0">
      <p className={`numeral ${size}`} style={{ color }}>{value}</p>
      <p className="mt-2 text-[13px] font-semibold">{label}</p>
      {note && <p className="muted text-xs">{note}</p>}
    </div>
  );
}

export function RiskBadge({ level }: { level: RiskLevel }) {
  const t = useT();
  return (
    <span className="inline-flex items-center gap-1.5 text-xs font-semibold" style={{ color: riskColor[level] }}>
      <span className={`h-1.5 w-1.5 rounded-full bg-current ${level === "critical" ? "pulse-critical" : ""}`} />
      {t(`risk.${level}`)}
    </span>
  );
}

export function Skeleton({ height = 160 }: { height?: number }) {
  const t = useT();
  return (
    <div className="flex flex-col justify-center" style={{ height }} role="status" aria-label={t("shared.loading")}>
      <div className="loading-line" />
    </div>
  );
}

export function ErrorState({ error }: { error: Error }) {
  const t = useT();
  return (
    <div className="flex items-center gap-3 border-l-2 border-red py-2 pl-3 text-sm text-red" role="alert">
      <TriangleAlert size={18} /> {error.message}
    </div>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="muted py-10 text-center text-sm">{children}</p>;
}

export class ErrorBoundary extends Component<{ children: ReactNode; fallback?: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  render() {
    if (!this.state.failed) return this.props.children;
    if (this.props.fallback !== undefined) return this.props.fallback;
    // Une classe ne peut pas utiliser le hook : la langue est lue directement dans le stockage.
    let lang: Lang = "fr";
    try { const saved = localStorage.getItem("sentinel-lang"); if (saved === "fr" || saved === "en" || saved === "es") lang = saved; } catch { /* stockage indisponible */ }
    return (
      <div className="sheet m-6 p-6">
        <p className="font-bold">{translate(lang, "shared.boundary.title")}</p>
        <button className="btn mt-3" onClick={() => location.reload()}>{translate(lang, "shared.boundary.reload")}</button>
      </div>
    );
  }
}
