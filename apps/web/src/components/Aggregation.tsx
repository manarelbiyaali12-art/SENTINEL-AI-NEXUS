import { Play } from "lucide-react";
import { useEffect, useState } from "react";
import { useT } from "../i18n";
import { pct } from "../lib/format";
import type { Votes } from "../types";

/** Les votes sont additionnés un à un : la moyenne courante converge vers le score. */
export function Aggregation({ votes, index, threshold, onPick, progress }: {
  votes: Votes; index?: number; threshold: number; onPick?: (i: number) => void;
  /** 0 à 1 : l'avancement est piloté de l'extérieur (mode démo). */
  progress?: number;
}) {
  const t = useT();
  const total = votes.trees.length;
  const [own, setCount] = useState(total);
  useEffect(() => { setCount(total); }, [votes, total]);
  useEffect(() => {
    if (own >= total) return;
    const timer = setTimeout(() => setCount((c) => Math.min(total, c + 2)), 35);
    return () => clearTimeout(timer);
  }, [own, total]);
  const count = progress === undefined ? own : Math.round(Math.min(1, Math.max(0, progress)) * total);
  const mean = count ? votes.trees.slice(0, count).reduce((a, b) => a + b, 0) / count : 0;

  return (
    <div>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="numeral text-6xl" style={{ color: mean >= threshold ? "var(--red)" : "var(--cyan)" }}>{pct(mean)}</p>
          <p className="muted mt-1 text-sm">{t("forest.agg.mean", { count, total })}</p>
        </div>
        {progress === undefined && <button className="btn" onClick={() => setCount(0)}><Play size={13} /> {t("forest.agg.replay")}</button>}
      </div>
      <div className="relative mt-4 flex h-32 items-end gap-px border-b border-line">
        {votes.trees.map((p, i) => (
          <button key={i} tabIndex={onPick ? 0 : -1} aria-label={t("forest.agg.tree", { i: i + 1, value: pct(p) })} title={t("forest.agg.tree", { i: i + 1, value: pct(p) })}
            onClick={() => onPick?.(i)} className="flex h-full min-w-0 flex-1 items-end">
            <span className="w-full rounded-t-[2px] transition-opacity" style={{
              height: `${Math.max(p * 100, 2)}%`, opacity: i < count ? 1 : 0.12,
              background: i === index ? "var(--text)" : p >= threshold ? "var(--red)" : "var(--violet)" }} />
          </button>
        ))}
        <span className="pointer-events-none absolute inset-x-0 border-t border-dashed border-text/70" style={{ bottom: `${threshold * 100}%` }} />
        <span className="pointer-events-none absolute inset-x-0 border-t-2 border-cyan" style={{ bottom: `${mean * 100}%` }} />
      </div>
      <p className="muted mt-2 text-xs">{t("forest.agg.legend", { threshold })}</p>
    </div>
  );
}
