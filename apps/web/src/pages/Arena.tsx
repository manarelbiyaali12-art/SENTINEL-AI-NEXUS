import { useQuery } from "@tanstack/react-query";
import { motion } from "motion/react";
import { createElement, useState } from "react";
import { Bars, LineChart } from "../components/charts";
import { ErrorState, PageHeader, Panel, Skeleton } from "../components/ui";
import { useT } from "../i18n";
import { int, pct } from "../lib/format";
import { api } from "../services/api";
import type { SplitMetrics } from "../types";

const RF = "Random Forest";
const COLORS = ["var(--muted)", "var(--amber)", "var(--violet)", "var(--cyan)"];
const METRICS: { key: keyof SplitMetrics }[] = [
  { key: "average_precision" }, { key: "precision" }, { key: "recall" }, { key: "f1" }, { key: "roc_auc" }, { key: "accuracy" },
];
const MODEL_KEYS: Record<string, string> = { "Random Forest": "rf", "Régression logistique": "logreg", "Gradient Boosting": "gb", Dummy: "dummy" };

/** Écart d'AP face au Random Forest : établi seulement si l'intervalle ne contient pas 0. */


const CELLS = [
  { key: "tn", color: "var(--green)" },
  { key: "fp", color: "var(--amber)" },
  { key: "fn", color: "var(--red)" },
  { key: "tp", color: "var(--cyan)" },
] as const;

function Confusion({ m }: { m: SplitMetrics }) {
  const t = useT();
  const [active, setActive] = useState<(typeof CELLS)[number]["key"]>("fn");
  const cell = CELLS.find((c) => c.key === active)!;
  return (
    <div>
      <div className="muted mb-1 grid grid-cols-[5rem_1fr_1fr] gap-2 text-center text-xs"><span /><span>{t("arena.confusion.noAlert")}</span><span>{t("arena.confusion.alert")}</span></div>
      {([["legit", "tn", "fp"], ["fraud", "fn", "tp"]] as const).map(([row, a, b]) => (
        <div key={row} className="mb-2 grid grid-cols-[5rem_1fr_1fr] gap-2">
          <span className="muted self-center text-xs">{t(`arena.confusion.${row}`)}</span>
          {[a, b].map((key) => {
            const c = CELLS.find((x) => x.key === key)!;
            return (
              <button key={key} onClick={() => setActive(key)} onMouseEnter={() => setActive(key)} aria-pressed={active === key}
                className="rounded-2xl py-6 transition-transform aria-pressed:scale-[1.03]" style={{ background: `color-mix(in srgb, ${c.color} ${active === key ? 18 : 8}%, transparent)` }}>
                <span className="numeral block text-4xl" style={{ color: c.color }}>{int(m[key])}</span>
                <span className="muted text-xs">{t(`arena.cell.${c.key}`)}</span>
              </button>
            );
          })}
        </div>
      ))}
      <p className="mt-3 text-sm"><b>{int(m[cell.key])}</b> {t(`arena.cell.${cell.key}.text`)}</p>
    </div>
  );
}

export default function Arena() {
  const t = useT();
  const { data: report, error } = useQuery({ queryKey: ["metrics"], queryFn: api.metrics });
  const [split, setSplit] = useState<"test" | "validation">("test");
  const [metric, setMetric] = useState(0);
  const [focus, setFocus] = useState(RF);
  const [hidden, setHidden] = useState<string[]>([]);
  if (error) return <ErrorState error={error} />;
  if (!report) return <Skeleton height={400} />;

  const names = Object.keys(report.models);
  const color = (name: string) => COLORS[names.indexOf(name)];
  const m = METRICS[metric];
  const modelName = (n: string) => (MODEL_KEYS[n] ? t(`arena.model.${MODEL_KEYS[n]}`) : n);
  const metricLabel = (k: string) => t(`arena.metric.${k}`);
  const ranked = [...names].sort((a, b) => Number(report.models[b][split][m.key]) - Number(report.models[a][split][m.key]));
  const model = report.models[focus];
  const curves = (kind: "pr" | "roc") => names.filter((n) => !hidden.includes(n)).map((n) => ({
    name: n, color: color(n), points: report.models[n].curves[kind], step: kind === "pr", area: n === focus,
  }));
  const importanceMax = Math.max(...report.importance.slice(0, 10).map((i) => i.permutation));
  const giniMax = Math.max(...report.importance.slice(0, 10).map((i) => i.gini));

  return (
    <>
      <PageHeader title={t("arena.title")}
        actions={<div className="flex gap-2">{(["test", "validation"] as const).map((s) => (
          <button key={s} className={`btn ${split === s ? "btn-active" : ""}`} onClick={() => setSplit(s)}>{t(`arena.split.${s}`)}</button>
        ))}</div>}>
        {t("arena.intro")}
      </PageHeader>

      <div className="flex flex-wrap gap-2" role="group" aria-label={t("arena.metricGroup")}>
        {METRICS.map((x, i) => <button key={x.key} className={`btn ${i === metric ? "btn-primary" : ""}`} onClick={() => setMetric(i)}>{metricLabel(x.key)}</button>)}
      </div>
      

      <ol className="mt-6">
        {ranked.map((name) => {
          const value = Number(report.models[name][split][m.key]);
          const [low, high] = report.models[name].test_ap_interval;
          const whisker = split === "test" && m.key === "average_precision";
          return (
            <motion.li key={name} layout transition={{ type: "spring", damping: 28 }} className="border-t border-line py-4">
              <button className="grid w-full items-center gap-4 text-left md:grid-cols-[14rem_1fr_9rem]" onClick={() => setFocus(name)} aria-pressed={focus === name}>
                <span className={`text-lg ${focus === name ? "font-extrabold" : "muted"}`}>{modelName(name)}{name === RF && <span className="muted block text-xs font-medium">{t("arena.model.imposed")}</span>}</span>
                <span className="relative h-8">
                  <motion.span className="absolute inset-y-0 left-0 rounded-r-lg" style={{ background: color(name), opacity: focus === name ? 1 : 0.55 }}
                    initial={false} animate={{ width: `${Math.max(value * 100, 0.4)}%` }} transition={{ duration: 0.6 }} />
                  {whisker && <span className="absolute top-1/2 h-3 -translate-y-1/2 border-x-2 border-text" style={{ left: `${low * 100}%`, width: `${(high - low) * 100}%` }}>
                    <span className="absolute inset-x-0 top-1/2 h-0.5 bg-text" /></span>}
                </span>
                <span className="numeral text-right text-4xl">{pct(value, m.key === "accuracy" ? 2 : 1)}</span>
              </button>

            </motion.li>
          );
        })}
      </ol>
      {split === "test" && m.key === "average_precision" && <p className="muted text-xs">{t("arena.ci.note", { rows: int(report.dataset.splits.test.rows), frauds: report.dataset.splits.test.frauds })}</p>}

      <div className="mt-10 flex flex-wrap gap-2" role="group" aria-label={t("arena.curves")}>
        {names.map((name) => (
          <button key={name} className="btn" aria-pressed={!hidden.includes(name)} style={{ opacity: hidden.includes(name) ? 0.4 : 1 }}
            onClick={() => setHidden(hidden.includes(name) ? hidden.filter((n) => n !== name) : [...hidden, name])}>
            <span className="h-2 w-2 rounded-full" style={{ background: color(name) }} />{name}
          </button>
        ))}
      </div>
      <div className="mt-4 grid gap-10 xl:grid-cols-2">
        <Panel title={t("arena.pr.title")} hint={t("arena.pr.hint")} expandable>
          <LineChart series={curves("pr")} xLabel={t("arena.pr.x")} yLabel={t("arena.pr.y")} />
        </Panel>
        <Panel title={t("arena.roc.title")} hint={t("arena.roc.hint")} expandable>
          <LineChart series={curves("roc")} xLabel={t("arena.roc.x")} yLabel={t("arena.pr.x")} />
        </Panel>
        <Panel title={t("arena.confusion.title", { model: modelName(focus) })} hint={t("arena.confusion.hint", { split: t(`arena.splitName.${split}`), threshold: model.threshold })}>
          <Confusion m={model[split]} />
          <p className="muted mt-3 text-xs">{t("arena.confusion.ap", { train: pct(model.train_average_precision), validation: pct(model.validation.average_precision), test: pct(model.test.average_precision) })}</p>
        </Panel>
        <Panel title={t("arena.calib.title", { model: modelName(focus) })} hint={t("arena.calib.hint")} expandable>
          <LineChart xLabel={t("arena.calib.x")} yLabel={t("arena.calib.y")} series={[
            { name: t("arena.calib.ideal"), color: "var(--line)", points: [{ x: 0, y: 0 }, { x: 1, y: 1 }] },
            { name: modelName(focus), color: color(focus), points: model.calibration.map((c) => ({ x: c.mean_score, y: c.fraud_rate })) },
          ]} />
          <p className="muted mt-2 text-xs">{t("arena.calib.counts", { counts: model.calibration.map((c) => int(c.count)).join(", ") })}</p>
        </Panel>
        <Panel title={t("arena.dist.title")} hint={t("arena.dist.hint")} expandable>
          <Bars data={report.score_distribution.map((d) => ({ label: t("arena.dist.score", { value: d.score.toFixed(2) }), values: [d.legit, d.fraud] }))}
            names={[t("arena.dist.legit"), t("arena.dist.fraud")]} colors={["var(--cyan)", "var(--red)"]} scale={(v) => Math.log10(v + 1)} format={int} />
        </Panel>
        <Panel title={t("arena.imp.title")} hint={t("arena.imp.hint")}>
          {report.importance.slice(0, 10).map((i) => (
            <div key={i.feature} className="mb-2 grid grid-cols-[4rem_1fr_7rem] items-center gap-3 font-mono text-xs">
              <span>{i.feature}</span>
              <span className="space-y-1">
                <motion.span className="block h-1.5 rounded bg-violet" initial={{ width: 0 }} animate={{ width: `${(i.gini / giniMax) * 100}%` }} />
                <motion.span className="block h-1.5 rounded bg-cyan" initial={{ width: 0 }} animate={{ width: `${Math.max(i.permutation / importanceMax, 0) * 100}%` }} />
              </span>
              <span className="muted text-right">{i.gini.toFixed(3)} / {i.permutation.toFixed(3)}</span>
            </div>
          ))}
        </Panel>
      </div>

      {createElement("model-comparison", { id: "comparison" })}
      <details className="mc-detail">
        <summary>{t("arena.table.title")} · {t(`arena.splitName.${split}`)} · {int(report.models[RF][split].tp + report.models[RF][split].tn + report.models[RF][split].fp + report.models[RF][split].fn)}</summary>
        <div className="overflow-x-auto">
          <table className="table">
            <thead><tr><th>{t("arena.table.model", { split: t(`arena.splitName.${split}`) })}</th>{METRICS.map((x) => <th key={x.key} title={t(`arena.metric.${x.key}.help`)}>{metricLabel(x.key)}</th>)}<th>{t("arena.table.specificity")}</th><th>{t("arena.table.fpr")}</th><th>{t("arena.table.ci")}</th><th>{t("arena.table.train")}</th><th>{t("arena.table.inference")}</th></tr></thead>
            <tbody>{names.map((name) => {
              const x = report.models[name];
              return (
                <tr key={name} className="font-mono"><td className="font-sans font-semibold">{modelName(name)}</td>
                  {METRICS.map((k) => <td key={k.key}>{pct(Number(x[split][k.key]), k.key === "accuracy" ? 2 : 1)}</td>)}
                  <td>{pct(x[split].specificity, 2)}</td><td>{pct(x[split].fpr, 2)}</td>
                  <td>{t("arena.table.range", { low: pct(x.test_ap_interval[0], 0), high: pct(x.test_ap_interval[1], 0) })}</td><td>{x.train_seconds.toFixed(1)} s</td><td>{x.latency_ms.toFixed(1)} ms</td>
                </tr>
              );
            })}</tbody>
          </table>
        </div>
      </details>
    </>
  );
}
