import { useQuery } from "@tanstack/react-query";
import { Pause, Play, SkipBack, SkipForward } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useState, type PointerEvent } from "react";
import { Link } from "react-router-dom";
import { ErrorState, Figure, PageHeader, RiskBadge, Skeleton } from "../components/ui";
import { elapsed, money, int, pct } from "../lib/format";
import { summarize } from "../lib/summary";
import { api } from "../services/api";
import type { Transaction } from "../types";
import { useT } from "../i18n";

const LENGTH = 300;

/** Bande temporelle : une barre par transaction, que l'on fait défiler à la souris. */
function Strip({ list, position, threshold, onScrub }: { list: Transaction[]; position: number; threshold: number; onScrub: (p: number) => void }) {
  const t = useT();
  const step = 1200 / LENGTH;
  const y = (score: number) => 220 - Math.max(4, Math.sqrt(score) * 200);
  const scrub = (e: PointerEvent<SVGSVGElement>) => {
    const box = e.currentTarget.getBoundingClientRect();
    onScrub(Math.ceil(((e.clientX - box.left) / box.width) * LENGTH));
  };
  return (
    <svg viewBox="0 0 1200 240" className="w-full cursor-ew-resize touch-none select-none" role="img" aria-label={t("replay.strip.aria", { position, total: list.length })}
      onPointerDown={(e) => { e.currentTarget.setPointerCapture(e.pointerId); scrub(e); }} onPointerMove={(e) => e.buttons === 1 && scrub(e)}>
      <line x1="0" x2="1200" y1={y(threshold)} y2={y(threshold)} stroke="var(--red)" strokeDasharray="3 6" opacity="0.7" />
      <text x="1196" y={y(threshold) - 6} textAnchor="end" fontSize="12" fill="var(--red)">{t("replay.threshold", { threshold })}</text>
      {list.map((t, i) => {
        const color = t.is_fraud ? "var(--red)" : t.label ? "var(--amber)" : "var(--cyan)";
        return <rect key={t.id} x={i * step + 0.5} y={y(t.score)} width={step - 1} height={220 - y(t.score)} fill={color} opacity={i < position ? 1 : 0.14} />;
      })}
      {list.map((t, i) => (t.is_fraud || t.label === 1) && <circle key={t.id} cx={i * step + step / 2} cy="232" r="3" fill={t.is_fraud ? "var(--red)" : "var(--amber)"} />)}
      <motion.g initial={false} animate={{ x: position * step }} transition={{ type: "tween", duration: 0.12 }}>
        <line y1="4" y2="224" stroke="var(--text)" strokeWidth="2" />
        <circle cy="6" r="6" fill="var(--text)" />
      </motion.g>
    </svg>
  );
}

export default function Replay() {
  const t = useT();
  const { data, error } = useQuery({ queryKey: ["transactions"], queryFn: api.transactions });
  const threshold = useQuery({ queryKey: ["health"], queryFn: api.health }).data?.threshold ?? 0.35;
  const [sequence, setSequence] = useState(0);
  const [position, setPosition] = useState(1);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(2);

  const all = data ?? [];
  const sequences = Math.ceil(all.length / LENGTH);
  const list = all.slice(sequence * LENGTH, (sequence + 1) * LENGTH);

  useEffect(() => {
    if (!playing) return;
    if (position >= list.length) { setPlaying(false); return; }
    const timer = setTimeout(() => setPosition((p) => p + 1), 400 / speed);
    return () => clearTimeout(timer);
  }, [playing, position, speed, list.length]);

  if (error) return <ErrorState error={error} />;
  if (!data) return <Skeleton height={320} />;

  const seen = list.slice(0, position);
  const s = summarize(seen);
  const events = list.map((t, i) => ({ t, i })).filter(({ t }) => t.is_fraud || t.label === 1);
  const jump = (i: number) => { setPlaying(false); setPosition(Math.min(list.length, Math.max(1, i))); };
  const previous = [...events].reverse().find((e) => e.i + 1 < position);
  const next = events.find((e) => e.i + 1 > position);
  const current = seen[seen.length - 1];
  const critical = current && (current.is_fraud || current.label === 1);
  const verdict = current && t(current.is_fraud ? (current.label ? "replay.verdict.detected" : "replay.verdict.false") : (current.label ? "replay.verdict.missed" : "replay.verdict.none"));

  return (
    <>
      <PageHeader title={t("nav.replay")}>
        {t("replay.intro")}
      </PageHeader>

      <div className="stage-surface relative overflow-hidden p-5 md:p-8">
        <AnimatePresence>
          {critical && <motion.div key={current.id} className="pointer-events-none absolute inset-0" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
            style={{ background: `radial-gradient(60% 60% at 20% 20%, color-mix(in srgb, ${current.is_fraud ? "var(--red)" : "var(--amber)"} 22%, transparent), transparent)` }} />}
        </AnimatePresence>
        {current && (
          <div className="relative flex flex-wrap items-end justify-between gap-6">
            <div>
              <p className="display text-4xl md:text-6xl">{verdict}</p>
              <p className="mt-3 text-sm"><span className="font-mono">{current.id}</span> {t("replay.current", { amount: money(current.amount), time: elapsed(current.time) })}</p>
              <p className="mt-2 flex items-center gap-4"><RiskBadge level={current.risk_level} /><Link className="btn" to={`/studio?tx=${current.id}`}>{t("replay.examine")}</Link></p>
            </div>
            <p className="numeral text-7xl md:text-9xl" style={{ color: current.is_fraud ? "var(--red)" : "var(--text)" }}>{pct(current.score)}</p>
          </div>
        )}
        <div className="relative mt-6"><Strip list={list} position={position} threshold={threshold} onScrub={jump} /></div>
        <input type="range" className="relative mt-1 w-full accent-cyan" min={1} max={list.length} value={position} onChange={(e) => jump(Number(e.target.value))} aria-label={t("replay.position")} />
        <div className="relative mt-4 flex flex-wrap items-center gap-2">
          <select className="field !w-auto" aria-label={t("replay.sequence")} value={sequence} onChange={(e) => { setSequence(Number(e.target.value)); jump(1); }}>
            {Array.from({ length: sequences }, (_, i) => <option key={i} value={i}>{t("replay.sequence.n", { n: i + 1 })}</option>)}
          </select>
          <button className="btn" disabled={!previous} onClick={() => previous && jump(previous.i + 1)}><SkipBack size={14} /> {t("replay.event")}</button>
          <button className="btn btn-primary" onClick={() => { if (position >= list.length) setPosition(1); setPlaying(!playing); }}>
            {playing ? <><Pause size={14} /> {t("replay.pause")}</> : <><Play size={14} /> {t("replay.play")}</>}
          </button>
          <button className="btn" disabled={!next} onClick={() => next && jump(next.i + 1)}>{t("replay.event")} <SkipForward size={14} /></button>
          {[1, 2, 5, 10].map((v) => <button key={v} className={`btn font-mono ${speed === v ? "btn-active" : ""}`} onClick={() => setSpeed(v)}>x{v}</button>)}
          <span className="muted ml-auto font-mono text-sm">{position}/{list.length}</span>
        </div>
        <p className="muted relative mt-3 text-xs">{t("replay.legend")}</p>
      </div>

      <div className="mt-10 grid grid-cols-2 gap-8 border-t border-line pt-6 lg:grid-cols-4">
        <Figure size="text-3xl md:text-5xl" label={t("replay.fig.replayed")} value={int(s.count)} />
        <Figure size="text-3xl md:text-5xl" label={t("replay.fig.alerts")} color="var(--red)" value={int(s.alerts)} />
        <Figure size="text-3xl md:text-5xl" label={t("replay.fig.detected")} value={`${s.detected}/${s.frauds}`} />
        <Figure size="text-3xl md:text-5xl" label={t("replay.fig.exposure")} color="var(--amber)" value={money(s.exposure)} />
      </div>
    </>
  );
}
