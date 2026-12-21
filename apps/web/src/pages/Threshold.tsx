import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { motion } from "motion/react";
import { useRef, useState, type PointerEvent } from "react";
import { LineChart } from "../components/charts";
import { CountUp, ErrorState, Figure, PageHeader, Panel, Skeleton } from "../components/ui";
import { money, int, pct } from "../lib/format";
import { api } from "../services/api";
import type { CostMetrics, ThresholdAnalysis } from "../types";
import { useT } from "../i18n";

const clamp = (v: number) => Math.round(Math.min(1, Math.max(0, v)) * 100) / 100;

/** Histogramme de validation avec la ligne de seuil que l'on fait glisser. */
function Separator({ data, value, onChange }: { data: ThresholdAnalysis["histogram"]; value: number; onChange: (v: number) => void }) {
  const t = useT();
  const svg = useRef<SVGSVGElement>(null);
  const max = Math.log10(Math.max(...data.map((d) => d.legit)) + 1);
  const fraudMax = Math.log10(Math.max(1, ...data.map((d) => d.fraud)) + 1);
  const h = (v: number) => (v ? Math.max(4, (Math.log10(v + 1) / max) * 130) : 0);
  const hf = (v: number) => (v ? Math.max(6, (Math.log10(v + 1) / fraudMax) * 110) : 0);
  const pick = (e: PointerEvent) => {
    const box = svg.current!.getBoundingClientRect();
    onChange(clamp((e.clientX - box.left) / box.width));
  };
  return (
    <svg ref={svg} viewBox="0 0 1000 300" className="w-full cursor-ew-resize touch-none select-none" role="img" aria-label={t("threshold.chart.aria", { value })}
      onPointerDown={(e) => { e.currentTarget.setPointerCapture(e.pointerId); pick(e); }}
      onPointerMove={(e) => e.buttons === 1 && pick(e)}>
      <rect x={value * 1000} y="0" width={1000 - value * 1000} height="290" fill="var(--red)" opacity="0.07" />
      <line x1="0" x2="1000" y1="150" y2="150" stroke="var(--line)" />
      {data.map((d) => {
        const above = d.score >= value - 1e-9;
        return (
          <g key={d.score}>
            <rect x={d.score * 1000 + 3} y={150 - h(d.legit)} width="19" height={h(d.legit)} rx="3" fill={above ? "var(--amber)" : "var(--muted)"} opacity={above ? 0.9 : 0.4} />
            <rect x={d.score * 1000 + 3} y="151" width="19" height={hf(d.fraud)} rx="3" fill={above ? "var(--cyan)" : "var(--red)"}><title>{t("threshold.tip", { fraud: d.fraud, legit: d.legit })}</title></rect>
          </g>
        );
      })}
      <motion.g initial={false} animate={{ x: value * 1000 }} transition={{ type: "spring", damping: 30, stiffness: 300 }}>
        <line y1="0" y2="290" stroke="var(--text)" strokeWidth="3" />
        <rect x="-10" y="276" width="20" height="22" rx="10" fill="var(--text)" />
      </motion.g>
      <text x="4" y="14" fontSize="14" fill="var(--muted)">{t("threshold.axis.legit")}</text>
      <text x="4" y="292" fontSize="14" fill="var(--muted)">{t("threshold.axis.fraud")}</text>
      <text x="996" y="14" fontSize="14" textAnchor="end" fill="var(--red)">{t("threshold.zone")}</text>
    </svg>
  );
}

/** La confusion vue comme un flux : où partent les fraudes et les légitimes. */
function Flow({ c }: { c: CostMetrics }) {
  const t = useT();
  const rows = [
    { id: "frauds", label: t("threshold.flow.frauds"), total: c.tp + c.fn, parts: [{ n: c.tp, name: t("threshold.flow.detected"), color: "var(--cyan)" }, { n: c.fn, name: t("threshold.flow.missed"), color: "var(--red)" }] },
    { id: "legit", label: t("threshold.flow.legit"), total: c.tn + c.fp, parts: [{ n: c.fp, name: t("threshold.flow.false"), color: "var(--amber)" }, { n: c.tn, name: t("threshold.flow.passed"), color: "var(--muted)" }] },
  ];
  return (
    <div className="space-y-7">
      {rows.map((r) => (
        <div key={r.id}>
          <p className="mb-2 text-sm"><b>{int(r.total)}</b> {r.label}</p>
          <div className="flex h-3 gap-0.5 overflow-hidden rounded-full">
            {r.parts.map((p) => <motion.span key={p.name} style={{ background: p.color, minWidth: p.n ? 3 : 0 }} initial={false} animate={{ flexGrow: p.n }} className="basis-0" />)}
          </div>
          <div className="mt-2 flex justify-between">
            {r.parts.map((p, i) => <p key={p.name} className={i ? "text-right" : ""}><span className="numeral text-4xl" style={{ color: p.color }}><CountUp value={p.n} format={int} /></span><span className="muted block text-xs">{p.name}</span></p>)}
          </div>
        </div>
      ))}
    </div>
  );
}

export default function Threshold() {
  const t = useT();
  const official = useQuery({ queryKey: ["health"], queryFn: api.health }).data?.threshold;
  const [chosen, setChosen] = useState<number | null>(null);
  const [costFp, setCostFp] = useState(5);
  const [costFn, setCostFn] = useState(120);
  const value = chosen ?? official ?? 0.5;
  const { data, error } = useQuery({
    queryKey: ["threshold", value, costFp, costFn], queryFn: () => api.threshold(value, costFp, costFn), placeholderData: keepPreviousData,
  });
  if (error) return <ErrorState error={error} />;
  if (!data) return <Skeleton height={400} />;
  const c = data.current;
  const number = (v: string, max: number) => Math.min(Math.max(0, Number(v) || 0), max);
  const series = (key: "precision" | "recall") => data.curve.map((p) => ({ x: p.threshold, y: p[key] }));
  const maxCost = Math.max(...data.curve.map((p) => p.cost), 1);
  const markers = [{ x: value, color: "var(--text)", label: t("threshold.marker.chosen") }, { x: data.recommended.threshold, color: "var(--green)", label: t("threshold.marker.min") }];

  return (
    <>
      <PageHeader title={t("threshold.title")}>
        {t("threshold.intro")}
      </PageHeader>

      <div className="grid gap-10 xl:grid-cols-[minmax(0,1fr)_280px]">
        <div className="stage-surface p-5">
          <Separator data={data.histogram} value={value} onChange={setChosen} />
          <input type="range" aria-label={t("threshold.slider")} min="0" max="1" step="0.01" value={value} onChange={(e) => setChosen(Number(e.target.value))} className="mt-2 w-full accent-cyan" />
        </div>
        <div>
          <p className="numeral text-5xl" title={String(value)}>{value.toFixed(6)}</p>
          <p className="muted mt-1 text-sm">{t("threshold.experimental")}</p>
          <div className="mt-4 flex flex-wrap gap-2">
            <button className="btn" onClick={() => setChosen(null)}>{t("threshold.official", { value: official ?? "–" })}</button>
            <button className="btn" onClick={() => setChosen(data.recommended.threshold)}>{t("threshold.mincost", { value: data.recommended.threshold.toFixed(6) })}</button>
          </div>
          <div className="mt-8 grid grid-cols-2 gap-5">
            <Figure size="text-3xl" label={t("threshold.precision")} value={<CountUp value={c.precision} format={pct} />} />
            <Figure size="text-3xl" label={t("threshold.recall")} value={<CountUp value={c.recall} format={pct} />} />
            <Figure size="text-3xl" label={t("threshold.f1")} value={<CountUp value={c.f1} format={pct} />} />
            <Figure size="text-3xl" label={t("threshold.alerts")} value={<CountUp value={c.alerts} format={int} />} />
          </div>
        </div>
      </div>

      <div className="mt-10 grid gap-10 xl:grid-cols-2">
        <Panel title={t("threshold.panel.flow")}><Flow c={c} /></Panel>
        <Panel title={t("threshold.panel.sim")} hint={t("threshold.sim.hint")}>
          <div className="grid grid-cols-2 gap-6">
            <label className="muted text-xs">{t("threshold.sim.fp")}<input type="number" min={0} className="field numeral !text-3xl text-text" value={costFp} onChange={(e) => setCostFp(number(e.target.value, 100000))} /></label>
            <label className="muted text-xs">{t("threshold.sim.fn")}<input type="number" min={0} className="field numeral !text-3xl text-text" value={costFn} onChange={(e) => setCostFn(number(e.target.value, 1000000))} /></label>
          </div>
          <div className="mt-6 flex flex-wrap justify-between gap-5">
            <Figure label={t("threshold.sim.cost")} size="text-5xl" color="var(--amber)" value={<CountUp value={c.cost} format={money} />} note={t("threshold.sim.note", { alerts: money(c.fp * costFp), frauds: money(c.fn * costFn) })} />
            <Figure label={t("threshold.sim.missed")} color="var(--red)" value={<CountUp value={data.missed_amount} format={money} />} note={t("threshold.sim.missed.note")} />
          </div>
        </Panel>
        <Panel title={t("threshold.panel.curve")} hint={t("threshold.curve.hint", { min: money(data.recommended.cost), at: data.recommended.threshold, official: money(data.official.cost) })} expandable>
          <LineChart xLabel={t("threshold.x")} yLabel={t("threshold.y.cost")} yDomain={[0, maxCost]} format={(v) => int(v)} markers={markers} onPick={(x) => setChosen(clamp(x))} series={[
            { name: t("threshold.series.total"), color: "var(--text)", points: data.curve.map((p) => ({ x: p.threshold, y: p.cost })) },
            { name: t("threshold.series.fp"), color: "var(--amber)", points: data.curve.map((p) => ({ x: p.threshold, y: p.fp * costFp })) },
            { name: t("threshold.series.fn"), color: "var(--red)", points: data.curve.map((p) => ({ x: p.threshold, y: p.fn * costFn })) },
          ]} />
        </Panel>
        <Panel title={t("threshold.panel.pr")} expandable>
          <LineChart xLabel={t("threshold.x")} yLabel={t("threshold.y.value")} markers={markers} onPick={(x) => setChosen(clamp(x))} series={[
            { name: t("threshold.precision"), color: "var(--violet)", points: series("precision") },
            { name: t("threshold.recall"), color: "var(--cyan)", points: series("recall") },
          ]} />
        </Panel>
      </div>
    </>
  );
}
