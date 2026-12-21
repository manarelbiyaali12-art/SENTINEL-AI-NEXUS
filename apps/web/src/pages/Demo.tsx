import { useQuery } from "@tanstack/react-query";
import { ChevronLeft, ChevronRight, Pause, Play, RotateCcw, X } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import AICore from "../components/AICore";
import { Aggregation } from "../components/Aggregation";
import { LineChart } from "../components/charts";
import { Logo } from "../components/Logo";
import { FlowGate, RiskRadar } from "../components/OpsVisuals";
import { RiskDial } from "../components/RiskDial";
import { ShapWaterfall } from "../components/ShapWaterfall";
import { TreeCanvas } from "../components/TreeCanvas";
import { useAuth } from "../auth/AuthContext";
import { useT } from "../i18n";
import { Figure, Skeleton } from "../components/ui";
import { money, int, pct } from "../lib/format";
import { summarize } from "../lib/summary";
import { api } from "../services/api";
import type { LiveTransaction } from "../types";

/* Démo guidée de 60 secondes. Une seule horloge pilote tout : mettre en pause
   fige l'histoire. Les scores affichés sont ceux du modèle réel. */

export const CHAPTERS = [
  { at: 0, title: "demo.ch.0" },
  { at: 5, title: "demo.ch.1" },
  { at: 12, title: "demo.ch.2" },
  { at: 20, title: "demo.ch.3" },
  { at: 28, title: "demo.ch.4" },
  { at: 38, title: "demo.ch.5" },
  { at: 48, title: "demo.ch.6" },
  { at: 55, title: "demo.ch.7" },
];
const END = 60;
const STACK = ["React", "TypeScript", "FastAPI", "scikit-learn", "SHAP", "Three.js", "SQLite"];

function useClock(initial: number, autoPlay: boolean) {
  const [time, setTime] = useState(initial);
  const [playing, setPlaying] = useState(autoPlay);
  useEffect(() => {
    if (!playing) return;
    let frame = 0, last = performance.now();
    const tick = (now: number) => {
      const delta = Math.min((now - last) / 1000, 0.25);
      last = now;
      setTime((t) => Math.min(END, t + delta));
      frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [playing]);
  useEffect(() => { if (time >= END) setPlaying(false); }, [time]);
  return { time, setTime, playing, setPlaying };
}

/** Charge à l'avance tout ce que les chapitres afficheront. */
function useDemoData() {
  const transactions = useQuery({ queryKey: ["transactions"], queryFn: api.transactions });
  const scenarios = useQuery({ queryKey: ["scenarios"], queryFn: api.scenarios });
  const report = useQuery({ queryKey: ["metrics"], queryFn: api.metrics });
  const fraud = scenarios.data?.find((s) => s.key === "fraud");
  const detail = useQuery({ queryKey: ["transaction", fraud?.id], queryFn: () => api.transaction(fraud!.id), enabled: !!fraud });
  const explanation = useQuery({ queryKey: ["explain", fraud?.id], queryFn: () => api.explainTransaction(fraud!.id), enabled: !!detail.data });
  const votes = useQuery({ queryKey: ["votes", fraud?.id], queryFn: () => api.votes(fraud!.id), enabled: !!fraud });
  const tree = useQuery({ queryKey: ["tree", 0, fraud?.id, 3], queryFn: () => api.tree(0, fraud!.id, 3), enabled: !!fraud });

  /** Fenêtre de 90 transactions consécutives contenant plusieurs alertes. */
  const stream = useMemo<LiveTransaction[]>(() => {
    const all = transactions.data ?? [];
    let start = 0;
    while (start + 90 < all.length && all.slice(start, start + 90).filter((t) => t.is_fraud).length < 4) start += 10;
    return all.slice(start, start + 90).map((t, index) => ({ ...t, index, latency_ms: 0, model_version: report.data?.model_version ?? "" }));
  }, [transactions.data, report.data]);

  const ready = stream.length && report.data && detail.data && explanation.data && votes.data && tree.data;
  return {
    error: transactions.error ?? report.error ?? scenarios.error ?? detail.error ?? explanation.error ?? votes.error ?? tree.error,
    data: ready ? { stream, report: report.data!, detail: detail.data!, explanation: explanation.data!, votes: votes.data!, tree: tree.data! } : null,
  };
}

type Data = NonNullable<ReturnType<typeof useDemoData>["data"]>;

function Scene({ chapter, local, data }: { chapter: number; local: number; data: Data }) {
  const t = useT();
  const { stream, report, detail, explanation, votes, tree } = data;
  const threshold = report.official_threshold;
  const rf = report.models["Random Forest"];

  if (chapter === 0) return (
    <motion.div className="text-center" initial={{ opacity: 0, scale: 0.7, filter: "blur(20px)" }} animate={{ opacity: 1, scale: 1, filter: "blur(0px)" }} transition={{ duration: 1.6 }}>
      <Logo size={120} />
      <p className="display muted mt-8 text-3xl md:text-5xl">{t("demo.kicker")}</p>
    </motion.div>
  );
  if (chapter === 1) return (
    <div className="w-full max-w-3xl self-center">
      <p className="display text-5xl md:text-8xl">{t("demo.headline")}</p>
      <p className="muted mt-8 text-xl">{t("demo.intro", { rows: int(report.dataset.rows), frauds: report.dataset.frauds })}</p>
    </div>
  );
  if (chapter === 2 || chapter === 3) {
    const alertAt = stream.findIndex((t, i) => i > 30 && t.is_fraud);
    const shown = chapter === 2 ? stream.slice(0, Math.max(1, Math.round((local / 8) * alertAt))) : stream.slice(0, alertAt + 1 + Math.floor(local));
    const s = summarize(shown);
    const alert = stream[alertAt];
    return (
      <div className="grid w-full items-center gap-8 lg:grid-cols-[1fr_1.4fr]">
        {chapter === 2 ? (
          <div className="grid grid-cols-2 gap-8">
            <Figure size="text-7xl" label={t("demo.analysed")} value={int(s.count)} />
            <Figure size="text-7xl" label={t("demo.alerts")} color="var(--red)" value={int(s.alerts)} />
            <Figure label={t("demo.volume")} value={money(s.volume)} />
            <Figure label={t("demo.exposure")} color="var(--amber)" value={money(s.exposure)} />
          </div>
        ) : (
          <motion.div initial={{ opacity: 0, x: -40 }} animate={{ opacity: 1, x: 0 }}>
            <p className="numeral text-8xl text-red md:text-9xl">{pct(alert.score, 0)}</p>
            <p className="display mt-4 text-4xl">{t("demo.above", { threshold })}</p>
            <p className="mt-4 font-mono">{alert.id}, {money(alert.amount)}</p>
            <p className="muted mt-2">{t("demo.sent")}</p>
          </motion.div>
        )}
        <div className="mx-auto w-full" style={{ maxWidth: "max(320px, 78vh)" }}>
          <div className="mx-auto" style={{ maxWidth: "52vh" }}><RiskRadar items={shown} threshold={threshold} onSelect={() => undefined} /></div>
          <FlowGate items={shown} onSelect={() => undefined} />
        </div>
      </div>
    );
  }
  if (chapter === 4) return (
    <div className="grid w-full items-center gap-12 lg:grid-cols-[1fr_1.3fr]">
      <div className="text-center">
        <RiskDial score={detail.score} threshold={threshold} level={detail.risk_level} />
        <p className="mt-2 font-mono">{detail.id}, {money(detail.amount)}</p>
      </div>
      {local > 2 ? <ShapWaterfall data={explanation} /> : <p className="display muted text-4xl">{t("demo.why")}</p>}
    </div>
  );
  if (chapter === 5) return (
    <div className="grid w-full items-center gap-8 lg:grid-cols-[1.2fr_1fr]">
      <TreeCanvas root={tree.root} selected={null} onSelect={() => undefined} revealed={Math.floor(local / 1.1)} focus={null} bare />
      <Aggregation votes={votes} threshold={threshold} progress={(local - 2.5) / 6} />
    </div>
  );
  if (chapter === 6) return (
    <div className="grid w-full items-center gap-12 lg:grid-cols-[1.3fr_1fr]">
      <LineChart xLabel={t("demo.recall")} yLabel={t("demo.precision")} series={Object.entries(report.models).map(([name, m], i) => ({
        name, step: true, color: ["var(--muted)", "var(--amber)", "var(--violet)", "var(--cyan)"][i], points: m.curves.pr, area: name === "Random Forest" }))} />
      <div className="space-y-8">
        <Figure size="text-8xl" color="var(--cyan)" label={t("demo.ap.label")} value={pct(rf.test.average_precision)} />
        <div className="flex gap-10">
          <Figure label={t("demo.precision.label")} value={pct(rf.test.precision)} />
          <Figure label={t("demo.recall.label")} value={pct(rf.test.recall)} />
        </div>
        <p className="muted text-sm">{t("demo.interval", { low: pct(rf.test_ap_interval[0], 0), high: pct(rf.test_ap_interval[1], 0) })}</p>
      </div>
    </div>
  );
  return (
    <div className="text-center">
      <Logo size={90} />
      <p className="display mt-8 text-4xl md:text-6xl">{t("demo.caught", { tp: rf.test.tp, total: rf.test.tp + rf.test.fn })}</p>
      <ul className="mt-10 flex flex-wrap justify-center gap-3">
        {STACK.map((s, i) => <motion.li key={s} className="btn" initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.12 }}>{s}</motion.li>)}
      </ul>
      <p className="muted mt-8">{t("demo.academic")}</p>
    </div>
  );
}

function DemoInner() {
  const t = useT();
  const [params] = useSearchParams();
  const start = Math.min(END - 0.1, Math.max(0, Number(params.get("t")) || 0));
  const { data, error } = useDemoData();
  const { time, setTime, playing, setPlaying } = useClock(start, !params.has("t") && !params.has("record"));
  const clean = params.has("record"); // enregistrement vidéo : sans boutons
  const stage = useRef(0);
  const chapter = CHAPTERS.reduce((found, c, i) => (time >= c.at ? i : found), 0);
  const local = time - CHAPTERS[chapter].at;
  stage.current = chapter === 7 ? 3 : 0;
  const centered = useRef(true);
  centered.current = chapter !== 1;

  const go = (i: number) => setTime(CHAPTERS[Math.min(CHAPTERS.length - 1, Math.max(0, i))].at);
  const toggle = () => { if (time >= END) setTime(0); setPlaying((p) => !p); };

  useEffect(() => { document.documentElement.dataset.theme = "dark"; }, []);
  useEffect(() => { if (clean && data) setPlaying(true); }, [clean, data !== null]);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.code === "Space") { e.preventDefault(); toggle(); }
      if (e.key === "ArrowRight") go(chapter + 1);
      if (e.key === "ArrowLeft") go(chapter - 1);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  return (
    <div className="relative flex min-h-screen flex-col overflow-hidden bg-bg">
      <div className="pointer-events-none fixed inset-0 transition-opacity duration-700" style={{ opacity: chapter === 1 ? 1 : chapter === 0 || chapter === 7 ? 0.45 : 0.08 }}>
        <AICore stage={stage} centered={centered} />
      </div>
      <header className="relative flex min-h-16 items-center justify-between gap-4 px-6 pt-4">
        {chapter > 0 && chapter < 7 ? (
          <motion.h1 key={chapter} initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }} className="text-xl font-bold">{t(CHAPTERS[chapter].title)}</motion.h1>
        ) : <h1 className="sr-only">{t("demo.title.sr")}</h1>}
        {!clean && <Link to="/command" className="btn btn-icon ml-auto" aria-label={t("demo.exit")}><X size={16} /></Link>}
      </header>

      <main className="relative mx-auto flex w-full max-w-7xl flex-1 items-center justify-center px-6 py-6">
        {error && <p role="alert">{t("demo.api")}</p>}
        {!data && !error && <div className="w-64"><Skeleton /></div>}
        {data && (
          <AnimatePresence mode="wait">
            <motion.div key={chapter} className="flex w-full justify-center" initial={{ opacity: 0, scale: 0.97 }} animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 1.03 }} transition={{ duration: 0.35 }}>
              <Scene chapter={chapter} local={local} data={data} />
            </motion.div>
          </AnimatePresence>
        )}
      </main>

      <footer className="relative px-6 pb-5">
        <div className="flex gap-1">
          {CHAPTERS.map((c, i) => {
            const length = (CHAPTERS[i + 1]?.at ?? END) - c.at;
            return (
              <button key={c.at} style={{ flex: length }} className="py-2" aria-label={t("demo.chapter", { n: i + 1, title: t(c.title) })} onClick={() => go(i)} tabIndex={clean ? -1 : 0}>
                <span className="block h-0.5 bg-line"><span className="block h-full bg-text" style={{ width: `${Math.min(1, Math.max(0, (time - c.at) / length)) * 100}%` }} /></span>
              </button>
            );
          })}
        </div>
        {!clean && (
          <div className="mt-1 flex flex-wrap items-center justify-center gap-2">
            <button className="btn btn-icon" aria-label={t("demo.prev")} onClick={() => go(chapter - 1)}><ChevronLeft size={16} /></button>
            <button className="btn btn-primary" onClick={toggle}>{playing ? <><Pause size={14} /> {t("demo.pause")}</> : <><Play size={14} /> {t("demo.play")}</>}</button>
            <button className="btn btn-icon" aria-label={t("demo.next")} onClick={() => go(chapter + 1)}><ChevronRight size={16} /></button>
            <button className="btn btn-icon" aria-label={t("demo.restart")} onClick={() => { setTime(0); setPlaying(true); }}><RotateCcw size={15} /></button>
            <span className="muted ml-3 font-mono text-xs">{Math.floor(time)} / {END} s</span>
          </div>
        )}
      </footer>
    </div>
  );
}

/** La démo lit de vraies données : elle utilise un compte de démonstration isolé (analyste, lecture seule en pratique : elle ne crée aucun dossier). */
export default function Demo() {
  const t = useT();
  const { user, loading, can, demo } = useAuth();
  const [failed, setFailed] = useState(false);
  const allowed = !!user && can("predict");
  useEffect(() => { if (!loading && !allowed) demo("fraud_analyst").catch(() => setFailed(true)); }, [loading, allowed]); // eslint-disable-line react-hooks/exhaustive-deps
  if (failed) return <div className="grid min-h-screen place-items-center"><Link className="btn btn-primary" to="/login">{t("auth.submit")}</Link></div>;
  if (!allowed) return <div className="grid min-h-screen place-items-center muted" role="status">…</div>;
  return <DemoInner />;
}
