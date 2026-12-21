import { motion } from "motion/react";
import { useState } from "react";
import { useT } from "../i18n";
import type { Explanation } from "../types";

/** Cascade SHAP : on part de la valeur de base et on arrive exactement au score. */
export function ShapWaterfall({ data }: { data: Explanation }) {
  const t = useT();
  const [active, setActive] = useState<number | null>(null);
  const rows = [
    ...data.contributions.map((c) => ({ label: c.feature, value: c.value.toFixed(2), delta: c.contribution })),
    { label: t("studio.shap.others"), value: "", delta: data.others },
  ];
  let total = data.base_value;
  const steps = rows.map((row) => {
    const from = total;
    total += row.delta;
    return { ...row, from, to: total };
  });
  const max = Math.max(...steps.flatMap((s) => [s.from, s.to]), 0.05);
  const left = (v: number) => `${(Math.max(v, 0) / max) * 100}%`;

  return (
    <div className="text-xs">
      <p className="muted mb-2">{t("studio.shap.base")} <b className="font-mono text-text">{data.base_value.toFixed(4)}</b></p>
      {steps.map((s, i) => {
        const color = s.delta >= 0 ? "var(--red)" : "var(--cyan)";
        return (
          <div key={s.label} tabIndex={0} onMouseEnter={() => setActive(i)} onMouseLeave={() => setActive(null)} onFocus={() => setActive(i)}
            className="grid grid-cols-[minmax(0,7.5rem)_1fr_3.6rem] items-center gap-3 py-[3px]" style={{ opacity: active === null || active === i ? 1 : 0.4 }}>
            <span className="truncate font-mono"><b>{s.label}</b> <span className="muted">{s.value}</span></span>
            <span className="relative h-5">
              <span className="absolute inset-y-0 w-px bg-line" style={{ left: left(s.from) }} />
              <motion.span className="absolute inset-y-1 rounded-[3px]" style={{ background: color }}
                initial={{ left: left(s.from), width: 0 }}
                animate={{ left: left(Math.min(s.from, s.to)), width: `${Math.max((Math.abs(s.delta) / max) * 100, 0.4)}%` }}
                transition={{ delay: i * 0.09, duration: 0.45 }} />
            </span>
            <span className="text-right font-mono" style={{ color }}>{s.delta >= 0 ? "+" : ""}{s.delta.toFixed(3)}</span>
          </div>
        );
      })}
      <p className="mt-3 border-t border-line pt-2">{t("studio.shap.final")} <b className="font-mono">{data.score.toFixed(4)}</b>
        <span className="muted"> {t("studio.shap.legend")}</span></p>
    </div>
  );
}
