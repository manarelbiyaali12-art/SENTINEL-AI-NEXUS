import { useQuery } from "@tanstack/react-query";
import { Pause, Play, RotateCcw, Square } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { CaseDrawer } from "../components/CaseFile";
import { Bars } from "../components/charts";
import { FlowGate, RiskRadar } from "../components/OpsVisuals";
import { CountUp, Empty, ErrorState, Figure, PageHeader, Panel, RiskBadge } from "../components/ui";
import { elapsed, money, int, pct } from "../lib/format";
import { summarize } from "../lib/summary";
import { api } from "../services/api";
import { useStream } from "../stores/stream";
import type { LiveTransaction } from "../types";
import { useT } from "../i18n";

const AMOUNT_BANDS = [{ label: "< 10", max: 10 }, { label: "10–100", max: 100 }, { label: "100–500", max: 500 }, { label: "≥ 500", max: Infinity }];
const SCORE_BANDS = ["0–20", "20–40", "40–60", "60–80", "80–100"];
const scoreBand = (t: LiveTransaction) => Math.min(4, Math.floor(t.score * 5));
const amountBand = (t: LiveTransaction) => AMOUNT_BANDS.findIndex((b) => t.amount < b.max);

export default function CommandCenter() {
  const t = useT();
  const stream = useStream();
  const [size, setSize] = useState(0); // 0 = toute la séquence
  const [selected, setSelected] = useState<string | null>(null);
  const [cell, setCell] = useState<[number, number] | null>(null);
  const alerts = useQuery({ queryKey: ["alerts"], queryFn: api.alerts });
  const report = useQuery({ queryKey: ["metrics"], queryFn: api.metrics });

  const items = useMemo(() => (size ? stream.items.slice(-size) : stream.items), [stream.items, size]);
  const s = summarize(items);
  const latency = items.length ? items.reduce((a, t) => a + t.latency_ms, 0) / items.length : 0;
  const confirmed = (alerts.data ?? []).filter((a) => a.resolution === "confirmed_fraud").length;
  const model = report.data?.models["Random Forest"];
  const threshold = report.data?.official_threshold ?? 0.35;
  const running = stream.status === "running";
  const recentAlerts = (alerts.data ?? []).slice().sort((a, b) => b.id - a.id).slice(0, 8);

  const traffic = Array.from({ length: Math.ceil(items.length / 20) }, (_, i) => {
    const b = summarize(items.slice(i * 20, (i + 1) * 20));
    return { label: t("command.traffic.packet", { n: i + 1 }), values: [b.volume, b.exposure] };
  }).slice(-40);
  const heat = AMOUNT_BANDS.map((_, row) => SCORE_BANDS.map((_, col) => items.filter((t) => amountBand(t) === row && scoreBand(t) === col)));
  const heatMax = Math.max(1, ...heat.flat().map((c) => c.length));
  const inCell = cell ? heat[cell[0]][cell[1]] : [];

  return (
    <>
      <PageHeader title={t("command.title")}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {running
              ? <button className="btn btn-primary" onClick={stream.pause}><Pause size={14} /> {t("command.pause")}</button>
              : <button className="btn btn-primary" onClick={stream.start}><Play size={14} /> {stream.status === "paused" ? t("command.resume") : t("command.start")}</button>}
            <button className="btn btn-icon" aria-label={t("command.stop")} title={t("command.stop")} onClick={stream.stop} disabled={!running && stream.status !== "paused"}><Square size={15} /></button>
            <button className="btn btn-icon" aria-label={t("command.reset")} title={t("command.reset.title")} onClick={() => void stream.reset()}><RotateCcw size={15} /></button>
            {[1, 2, 5, 10].map((v) => (
              <button key={v} className={`btn font-mono ${stream.speed === v ? "btn-active" : ""}`} onClick={() => stream.setSpeed(v)}>x{v}</button>
            ))}
            <select className="field !w-auto" value={size} onChange={(e) => setSize(Number(e.target.value))} aria-label={t("command.window")}>
              <option value={0}>{t("command.window.all")}</option><option value={100}>{t("command.window.100")}</option><option value={500}>{t("command.window.500")}</option>
            </select>
          </div>
        }>
        {t("command.intro")}
      </PageHeader>
      {stream.status === "error" && <ErrorState error={new Error(t("command.error"))} />}

      <div className="mb-8 overflow-hidden border-y border-line py-2" aria-label={t("command.ticker")}>
        {items.length >= 8 ? (
          <div className="ticker flex gap-8 font-mono text-xs" style={{ animationDuration: "45s" }}>
            {[0, 1].map((copy) => items.slice(-14).map((t) => (
              <button key={`${copy}-${t.id}`} tabIndex={copy ? -1 : 0} aria-hidden={!!copy} onClick={() => setSelected(t.id)}
                className={`flex gap-2 ${t.is_fraud ? "text-red" : "muted"}`}><span>{t.id}</span><span>{money(t.amount)}</span><span>{pct(t.score)}</span></button>
            )))}
          </div>
        ) : <p className="muted text-xs">{running ? t("command.ticker.wait") : t("command.ticker.idle")}</p>}
      </div>

      <div className="grid gap-10 xl:grid-cols-[230px_minmax(0,1fr)_300px]">
        <div className="grid grid-cols-2 content-start gap-x-4 gap-y-7 sm:grid-cols-4 xl:grid-cols-1">
          <Figure size="text-7xl" label={t("command.fig.count")} value={<CountUp value={s.count} format={int} />} />
          <Figure size="text-7xl" label={t("command.fig.alerts")} color="var(--red)" value={<CountUp value={s.alerts} format={int} />} />
          <Figure label={t("command.fig.recall")} note={t("command.fig.recall.note", { detected: s.detected, frauds: s.frauds })} value={s.recall === null ? "–" : pct(s.recall)} />
          <Figure label={t("command.fig.exposure")} note={t("command.fig.exposure.note")} color="var(--amber)" value={<CountUp value={s.exposure} format={money} />} />
          <Figure size="text-2xl" label={t("command.fig.volume")} value={<CountUp value={s.volume} format={money} />} />
          <Figure size="text-2xl" label={t("command.fig.latency")} value={items.length ? `${latency.toFixed(1)} ms` : "–"} />
          <Figure size="text-2xl" label={t("command.fig.confirmed")} value={int(confirmed)} />
        </div>

        <div className="stage-surface relative p-4">
          <RiskRadar items={items} threshold={threshold} onSelect={setSelected} />
          <p className="muted px-2 text-xs">{t("command.radar.hint")}</p>
          {!items.length && (
            <div className="absolute inset-0 grid place-items-center">
              <button className="btn btn-primary" onClick={stream.start}><Play size={14} /> {t("command.radar.launch")}</button>
            </div>
          )}
        </div>

        <section className="region">
          <h2 className="mb-3 font-bold">{t("command.timeline")}</h2>
          <ol className="border-l border-line">
            <AnimatePresence initial={false}>
              {recentAlerts.map((a) => (
                <motion.li key={a.id} layout initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: "auto" }} exit={{ opacity: 0 }} className="relative">
                  <span className="absolute -left-[4.5px] top-4 h-2 w-2 rounded-full bg-red" />
                  <button onClick={() => setSelected(a.transaction_id)} className="flex w-full items-baseline justify-between rounded-r-xl py-2.5 pl-4 pr-2 text-left hover:bg-surface">
                    <span><span className="block font-mono text-sm">{a.transaction_id}</span><span className="muted text-xs">{money(a.amount)}, {t(`status.${a.status}`).toLowerCase()}</span></span>
                    <span className="numeral text-2xl text-red">{pct(a.score, 0)}</span>
                  </button>
                </motion.li>
              ))}
            </AnimatePresence>
          </ol>
          {!recentAlerts.length && <Empty>{t("command.timeline.empty")}</Empty>}
          {!!recentAlerts.length && <Link to="/investigation" className="btn mt-4">{t("command.timeline.all")}</Link>}
        </section>
      </div>

      <Panel title={t("command.flow.title")} hint={t("command.flow.hint")} className="mt-10">
        <FlowGate items={items} onSelect={setSelected} />
      </Panel>

      <div className="mt-10 grid gap-10 xl:grid-cols-[1.3fr_1fr]">
        <Panel title={t("command.heat.title")} hint={t("command.heat.hint")}>
          <div className="grid grid-cols-[4.5rem_repeat(5,1fr)] gap-1 text-xs">
            {heat.map((row, r) => (
              <div key={r} className="contents">
                <span className="muted self-center">{AMOUNT_BANDS[r].label}</span>
                {row.map((list, c) => (
                  <button key={c} onClick={() => setCell([r, c])} aria-pressed={cell?.[0] === r && cell?.[1] === c}
                    aria-label={t("command.heat.cell", { amount: AMOUNT_BANDS[r].label, score: SCORE_BANDS[c], count: list.length })}
                    className="rounded-lg py-4 text-center font-mono transition-transform hover:scale-[1.04] aria-pressed:ring-2 aria-pressed:ring-text"
                    style={{ background: `color-mix(in srgb, ${c >= 2 ? "var(--red)" : "var(--cyan)"} ${list.length ? 14 + (list.length / heatMax) * 55 : 4}%, transparent)` }}>
                    {list.length}
                  </button>
                ))}
              </div>
            ))}
            <span />{SCORE_BANDS.map((b) => <span key={b} className="muted text-center">{t("command.heat.axis", { band: b })}</span>)}
          </div>
          {cell && (
            <ul className="mt-4 flex flex-wrap gap-2">
              {inCell.slice(-12).map((t) => (
                <li key={t.id}><button className="btn font-mono" onClick={() => setSelected(t.id)}>{t.id}<span className="muted">{money(t.amount)}</span></button></li>
              ))}
              {!inCell.length && <li className="muted text-sm">{t("command.heat.none")}</li>}
            </ul>
          )}
        </Panel>
        <div className="space-y-10">
          <Panel title={t("command.traffic.title")}>
            {traffic.length ? <Bars data={traffic} names={[t("command.traffic.volume"), t("command.traffic.exposure")]} colors={["var(--cyan)", "var(--red)"]} format={money} height={130} />
              : <Empty>{t("command.traffic.empty")}</Empty>}
          </Panel>
          <Panel title={t("command.health.title")} hint={t("command.health.hint")}>
            {model && (
              <div className="flex flex-wrap justify-between gap-4">
                <Figure size="text-3xl" label={t("command.health.ap")} value={pct(model.test.average_precision)} />
                <Figure size="text-3xl" label={t("command.health.precision")} value={pct(model.test.precision)} />
                <Figure size="text-3xl" label={t("command.health.recall")} value={pct(model.test.recall)} />
                <Figure size="text-3xl" label={t("command.health.fp")} value={int(model.test.fp)} />
              </div>
            )}
          </Panel>
        </div>
      </div>

      <Panel title={t("command.latest.title")} className="mt-10">
        <div className="overflow-x-auto">
          <table className="table">
            <thead><tr><th>{t("command.latest.id")}</th><th>{t("command.latest.elapsed")}</th><th>{t("command.latest.amount")}</th><th>{t("command.latest.score")}</th><th>{t("command.latest.level")}</th><th>{t("command.latest.latency")}</th><th /></tr></thead>
            <tbody>
              {items.slice(-10).reverse().map((tx) => (
                <motion.tr key={tx.id} initial={{ opacity: 0, x: -12 }} animate={{ opacity: 1, x: 0 }}>
                  <td><Link className="font-mono text-cyan" to={`/studio?tx=${tx.id}`}>{tx.id}</Link></td>
                  <td className="muted font-mono">{elapsed(tx.time)}</td><td>{money(tx.amount)}</td><td className="font-mono">{pct(tx.score)}</td>
                  <td><RiskBadge level={tx.risk_level} /></td><td className="muted font-mono">{tx.latency_ms} ms</td>
                  <td><button className="btn !py-1" onClick={() => setSelected(tx.id)}>{t("command.latest.investigate")}</button></td>
                </motion.tr>
              ))}
            </tbody>
          </table>
        </div>
        {!items.length && <Empty>{t("command.latest.empty")}</Empty>}
      </Panel>

      <AnimatePresence>{selected && <CaseDrawer txId={selected} onClose={() => setSelected(null)} />}</AnimatePresence>
    </>
  );
}
