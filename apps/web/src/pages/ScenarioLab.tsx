import { useQuery } from "@tanstack/react-query";
import { motion } from "motion/react";
import { useState } from "react";
import { useT } from "../i18n";
import { RiskDial } from "../components/RiskDial";
import { ShapWaterfall } from "../components/ShapWaterfall";
import { ErrorState, PageHeader, Panel, Skeleton } from "../components/ui";
import { money } from "../lib/format";
import { api } from "../services/api";

function useCase(id: string | undefined) {
  const detail = useQuery({ queryKey: ["transaction", id], queryFn: () => api.transaction(id!), enabled: !!id });
  const explanation = useQuery({ queryKey: ["explain", id], queryFn: () => api.explainTransaction(id!), enabled: !!detail.data });
  return { detail: detail.data, explanation: explanation.data, error: detail.error ?? explanation.error };
}

export default function ScenarioLab() {
  const t = useT();
  const scenarios = useQuery({ queryKey: ["scenarios"], queryFn: api.scenarios });
  const official = useQuery({ queryKey: ["health"], queryFn: api.health }).data?.threshold ?? 0.35;
  const [left, setLeft] = useState("fraud");
  const [right, setRight] = useState("fp");
  const [custom, setCustom] = useState<number | null>(null);
  const threshold = custom ?? official;
  const find = (key: string) => scenarios.data?.find((s) => s.key === key) ?? scenarios.data?.[0];
  const a = useCase(find(left)?.id);
  const b = useCase(find(right)?.id);

  const differences = a.detail && b.detail
    ? Object.keys(a.detail.features).filter((f) => f !== "Amount")
      .map((f) => ({ f, a: a.detail!.features[f], b: b.detail!.features[f] }))
      .sort((x, y) => Math.abs(y.a - y.b) - Math.abs(x.a - x.b)).slice(0, 10)
    : [];
  const scale = Math.max(1, ...differences.flatMap((d) => [Math.abs(d.a), Math.abs(d.b)]));

  return (
    <>
      <PageHeader title={t("scenarios.title")}>{t("scenarios.intro")}</PageHeader>
      {scenarios.error && <ErrorState error={scenarios.error} />}
      <div className="mb-8 flex flex-wrap items-center gap-4 border-y border-line py-4">
        <span className="numeral text-5xl">{threshold.toFixed(2)}</span>
        <input type="range" aria-label={t("scenarios.threshold")} min="0.01" max="0.99" step="0.01" value={threshold} className="min-w-40 flex-1 accent-cyan" onChange={(e) => setCustom(Number(e.target.value))} />
        <button className="btn" onClick={() => setCustom(null)}>{t("scenarios.official", { value: official })}</button>
      </div>
      <div className="grid gap-12 xl:grid-cols-2">
        {([[a, left, setLeft, "A"], [b, right, setRight, "B"]] as const).map(([c, key, setKey, name]) => (
          <section key={name} className="min-w-0">
            <select className="field" value={key} onChange={(e) => setKey(e.target.value)} aria-label={t("scenarios.pick", { name })}>
              {scenarios.data?.map((s) => <option key={s.key} value={s.key}>{name} : {s.title} ({s.id})</option>)}
            </select>
            {c.error && <ErrorState error={c.error} />}
            {!c.detail && !c.error && <Skeleton />}
            {c.detail && (<div className="mt-5">
              <RiskDial score={c.detail.score} threshold={threshold} level={c.detail.risk_level} />
              <motion.p key={String(c.detail.score >= threshold)} initial={{ scale: 0.8, opacity: 0 }} animate={{ scale: 1, opacity: 1 }}
                className="display text-center text-4xl" style={{ color: c.detail.score >= threshold ? "var(--red)" : "var(--green)" }}>
                {c.detail.score >= threshold ? t("scenarios.alert") : t("scenarios.noalert")}
              </motion.p>
              <p className="muted mb-6 mt-2 text-center text-sm">{t("scenarios.truth", { amount: money(c.detail.amount), label: c.detail.label ? t("scenarios.fraud") : t("scenarios.legit") })}</p>
              {c.explanation && <ShapWaterfall data={c.explanation} />}
            </div>)}
          </section>
        ))}
      </div>
      <Panel title={t("scenarios.diff")} hint={t("scenarios.diff.hint")} className="mt-10">
        {differences.map((d) => (
          <div key={d.f} className="grid grid-cols-[3rem_1fr_7rem] items-center gap-3 py-1.5 font-mono text-xs">
            <span>{d.f}</span>
            <span className="relative h-4 border-b border-line">
              <span className="absolute inset-y-0 left-1/2 w-px bg-line" />
              {[[d.a, "var(--cyan)"], [d.b, "var(--violet)"]].map(([v, color], i) => (
                <motion.span key={i} className="absolute top-1 h-2.5 w-2.5 -translate-x-1/2 rounded-full" style={{ background: String(color) }}
                  initial={{ left: "50%" }} animate={{ left: `${50 + (Number(v) / scale) * 49}%` }} />
              ))}
            </span>
            <span className="muted text-right">{d.a.toFixed(2)} / {d.b.toFixed(2)}</span>
          </div>
        ))}
      </Panel>
    </>
  );
}
