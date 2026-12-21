import { useQuery } from "@tanstack/react-query";
import { motion } from "motion/react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { useT } from "../i18n";
import { ErrorState, PageHeader, Skeleton } from "../components/ui";
import { api } from "../services/api";

export default function Explain() {
  const t = useT();
  const { data, error } = useQuery({ queryKey: ["shap"], queryFn: api.shapSummary });
  const [active, setActive] = useState(0);
  if (error) return <ErrorState error={error} />;
  if (!data) return <Skeleton height={420} />;
  const maxImportance = data.features[0].mean_abs;
  const range = Math.max(...data.features.flatMap((f) => f.points.map((p) => Math.abs(p.shap))));
  const feature = data.features[active];

  return (
    <>
      <PageHeader title={t("explain.title")}>
        {t("explain.intro", { count: data.sample_size })}
      </PageHeader>
      <div className="grid gap-10 xl:grid-cols-[minmax(0,1fr)_320px]">
        <div className="stage-surface p-4 md:p-6">
          {data.features.map((f, row) => (
            <button key={f.feature} onMouseEnter={() => setActive(row)} onFocus={() => setActive(row)} onClick={() => setActive(row)} aria-pressed={row === active}
              className="grid w-full grid-cols-[3.5rem_1fr] items-center gap-3 text-left transition-opacity" style={{ opacity: row === active ? 1 : 0.5 }}>
              <span className="font-mono text-xs font-bold">{f.feature}</span>
              <svg viewBox="0 0 1000 40" className="w-full" role="img" aria-label={t("explain.aria", { feature: f.feature })}>
                <line x1="500" y1="0" x2="500" y2="40" stroke="var(--line)" />
                {f.points.map((p, i) => (
                  <motion.circle key={i} cy={20 + (((i * 7919) % 19) - 9) * 1.6} r="3.2" fill={`color-mix(in srgb, var(--red) ${p.rank * 100}%, var(--cyan))`}
                    initial={{ cx: 500 }} animate={{ cx: 500 + (p.shap / range) * 490 }} transition={{ duration: 0.8, delay: row * 0.03 }} />
                ))}
              </svg>
            </button>
          ))}
          <div className="muted mt-2 flex justify-between pl-16 text-xs"><span>{t("explain.lower")}</span><span>{t("explain.raise")}</span></div>
          <p className="muted mt-3 text-xs">{t("explain.legend")}</p>
        </div>
        <div>
          <p className="numeral text-8xl">{feature.feature}</p>
          <p className="mt-3 text-sm">{t("explain.mean")} <b className="font-mono">{feature.mean_abs.toFixed(4)}</b></p>
          <div className="mt-5">
            {data.features.map((f, i) => (
              <div key={f.feature} className="mb-1.5 grid grid-cols-[3rem_1fr] items-center gap-2 font-mono text-[11px]">
                <span className="muted">{f.feature}</span>
                <motion.span className="h-1.5 rounded" style={{ background: i === active ? "var(--cyan)" : "var(--violet)" }} initial={{ width: 0 }} animate={{ width: `${(f.mean_abs / maxImportance) * 100}%` }} />
              </div>
            ))}
          </div>
          
          <Link className="btn mt-5" to="/studio">{t("explain.link")}</Link>
        </div>
      </div>
    </>
  );
}
