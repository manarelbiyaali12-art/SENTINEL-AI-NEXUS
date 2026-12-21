import { useQuery } from "@tanstack/react-query";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { lazy, Suspense, useEffect, useRef, useState, type ReactNode } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useT } from "../i18n";
import { Logo } from "../components/Logo";
import { RiskDial } from "../components/RiskDial";
import { CountUp, ErrorBoundary } from "../components/ui";
import { money, int, pct } from "../lib/format";
import { api } from "../services/api";

const AICore = lazy(() => import("../components/AICore"));

const LAYERS = [
  ["React", "landing.layer.react"],
  ["FastAPI", "landing.layer.fastapi"],
  ["Random Forest", "landing.layer.forest"],
  ["SQLite", "landing.layer.sqlite"],
];

/** Intro du logo, une seule fois par session, passable d'un clic. */
function Intro() {
  const t = useT();
  const reduced = useReducedMotion();
  const [show, setShow] = useState(() => { try { return !sessionStorage.getItem("sentinel-intro"); } catch { return false; } });
  useEffect(() => {
    if (!show) return;
    try { sessionStorage.setItem("sentinel-intro", "1"); } catch { /* sans stockage, l'intro rejouera */ }
    const timer = setTimeout(() => setShow(false), reduced ? 0 : 1700);
    return () => clearTimeout(timer);
  }, [show, reduced]);
  return (
    <AnimatePresence>
      {show && (
        <motion.button aria-label={t("landing.skip")} className="fixed inset-0 z-50 grid place-items-center bg-bg" onClick={() => setShow(false)}
          exit={{ opacity: 0, scale: 1.08 }} transition={{ duration: 0.5 }}>
          <motion.span initial={{ letterSpacing: "0.2em", opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.8 }}>
            <Logo size={84} />
          </motion.span>
        </motion.button>
      )}
    </AnimatePresence>
  );
}

function Chapter({ children }: { children: ReactNode }) {
  return (
    <section className="flex min-h-screen items-end pb-16 lg:items-center lg:pb-0">
      <motion.div className="mx-auto w-full max-w-7xl px-6" initial={{ opacity: 0.15 }} whileInView={{ opacity: 1 }} viewport={{ amount: 0.6 }}>
        <div className="max-w-xl [text-shadow:0_2px_24px_rgb(7_9_15/0.9)]">{children}</div>
      </motion.div>
    </section>
  );
}

function Preview() {
  const t = useT();
  const scenarios = useQuery({ queryKey: ["scenarios"], queryFn: api.scenarios });
  const [key, setKey] = useState("fraud");
  const tx = scenarios.data?.find((s) => s.key === key);
  const threshold = useQuery({ queryKey: ["health"], queryFn: api.health }).data?.threshold;
  if (scenarios.error) return <p className="muted">{t("landing.api.preview")}</p>;
  return (
    <div className="grid items-center gap-10 md:grid-cols-[1.2fr_1fr]">
      <div>
        {scenarios.data?.map((s) => (
          <button key={s.key} onClick={() => setKey(s.key)} className="relative flex w-full items-baseline justify-between border-t border-line py-4 text-left">
            {s.key === key && <motion.span layoutId="preview-line" className="absolute -top-px left-0 h-px w-full bg-cyan" />}
            <span className={`text-xl ${s.key === key ? "font-bold" : "muted"}`}>{s.title}</span>
            <span className="muted font-mono text-sm">{money(s.amount)}</span>
          </button>
        ))}
      </div>
      {tx && threshold !== undefined && (
        <div className="text-center">
          <RiskDial score={tx.score} threshold={threshold} level={tx.risk_level} />
          <p className="font-bold">{tx.is_fraud ? t("landing.preview.fraud") : t("landing.preview.below")}</p>
          <Link to={`/studio?tx=${tx.id}`} className="btn mt-4">{t("landing.preview.why", { id: tx.id })}</Link>
        </div>
      )}
    </div>
  );
}

export default function Landing() {
  const t = useT();
  const navigate = useNavigate();
  const report = useQuery({ queryKey: ["metrics"], queryFn: api.metrics }).data;
  const rf = report?.models["Random Forest"].test;
  const story = useRef<HTMLDivElement>(null);
  const stage = useRef(0);
  const warp = useRef(false);
  const [leaving, setLeaving] = useState(false);
  const [layer, setLayer] = useState(2);
  const reduced = useReducedMotion();

  useEffect(() => {
    document.documentElement.dataset.theme = "dark";   // la page d'accueil est toujours sombre
    const onScroll = () => {
      const box = story.current;
      if (box) stage.current = Math.min(3, Math.max(0, -box.getBoundingClientRect().top / window.innerHeight));
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  const launch = () => {
    if (reduced) { navigate("/command"); return; }
    warp.current = true;
    setLeaving(true);
    setTimeout(() => navigate("/command"), 750);
  };

  return (
    <div className="overflow-x-clip bg-bg">
      <Intro />
      <motion.div className="pointer-events-none fixed inset-0 z-40 bg-bg" initial={false} animate={{ opacity: leaving ? 1 : 0 }} transition={{ duration: 0.7 }} />
      <header className="absolute inset-x-0 top-0 z-20 mx-auto flex max-w-7xl items-center justify-between px-6 py-6">
        <Logo />
        <div className="flex gap-2">
          <button className="btn btn-primary" onClick={launch}><span>{t("landing.nav.open")}<span className="hidden sm:inline"> {t("landing.nav.open.more")}</span></span></button>
        </div>
      </header>

      <div ref={story} className="relative">
        <div className="sticky top-0 h-screen">
          <ErrorBoundary fallback={null}><Suspense fallback={null}><AICore stage={stage} warp={warp} /></Suspense></ErrorBoundary>
        </div>
        <div className="relative -mt-[100vh]">
          <Chapter>
            <p className="mb-5 text-lg text-cyan">{t("landing.hero.kicker")}</p>
            <h1 className="display text-6xl md:text-8xl">{t("landing.hero.title")}</h1>
            <p className="muted mt-6 max-w-md text-lg">{t("landing.hero.sub")}</p>
            <div className="mt-8 flex flex-wrap gap-3">
              <button className="btn btn-primary" onClick={launch}>{t("landing.hero.launch")}</button>
              <a href="#technology" className="btn">{t("landing.hero.explore")}</a>
              <Link to="/science" className="btn">{t("landing.hero.science")}</Link>
            </div>
          </Chapter>
          <Chapter>
            <h2 id="technology" className="display text-5xl md:text-7xl">{report ? t("landing.needle", { n: int(report.dataset.rows / report.dataset.frauds) }) : t("landing.needle.unknown")}</h2>
            <p className="muted mt-6 text-lg">{t("landing.needle.sub")}</p>
          </Chapter>
          <Chapter>
            <h2 className="display text-5xl md:text-7xl">{t("landing.forest.title")}</h2>
            <p className="muted mt-6 text-lg">{t("landing.forest.sub")}</p>
            <Link to="/forest" className="btn mt-6">{t("landing.forest.cta")}</Link>
          </Chapter>
          <Chapter>
            <h2 className="display text-5xl md:text-7xl">{t("landing.threshold.title")}</h2>
            <p className="muted mt-6 text-lg">{t("landing.threshold.sub", { threshold: report ? report.official_threshold : "…" })}</p>
            <Link to="/threshold" className="btn mt-6">{t("landing.threshold.cta")}</Link>
          </Chapter>
        </div>
      </div>

      <div className="relative bg-bg">
        <section className="mx-auto max-w-7xl px-6 py-28">
          <h2 className="display mb-12 text-4xl md:text-6xl">{t("landing.ask.title")}</h2>
          <Preview />
        </section>

        <section className="border-y border-line">
          <div className="mx-auto max-w-7xl px-6 py-28">
            <h2 className="display max-w-2xl text-4xl md:text-6xl">{t("landing.proof.title")}</h2>
            {rf && report ? (<>
              <div className="mt-16 grid gap-10 md:grid-cols-[1.5fr_1fr_1fr]">
                <div><p className="numeral text-8xl text-cyan md:text-[10rem]"><CountUp value={rf.tp} format={int} /><span className="muted text-5xl">/{rf.tp + rf.fn}</span></p><p className="mt-3 font-bold">{t("landing.proof.caught")}</p></div>
                <div className="self-end"><p className="numeral text-7xl">{pct(rf.precision)}</p><p className="mt-3 font-bold">{t("landing.proof.precision")}</p></div>
                <div className="self-end"><p className="numeral text-7xl">{pct(rf.average_precision)}</p><p className="mt-3 font-bold">{t("landing.proof.ap")}</p></div>
              </div>
            </>) : <p className="muted mt-8">{t("landing.api.results")}</p>}
          </div>
        </section>

        <section className="mx-auto max-w-7xl px-6 py-28">
          <h2 className="display mb-12 text-4xl md:text-6xl">{t("landing.layers.title")}</h2>
          <div className="grid gap-px md:grid-cols-4">
            {LAYERS.map(([name], i) => (
              <button key={name} onClick={() => setLayer(i)} className={`border-t-2 pt-5 pr-5 text-left transition-colors ${i === layer ? "border-cyan" : "border-line"}`} aria-pressed={i === layer}>
                <span className="display block text-3xl">{name}</span>
              </button>
            ))}
          </div>
          <div className="mt-24 flex flex-wrap items-end justify-between gap-8">
            <p className="display text-5xl md:text-7xl">{t("landing.flow")}</p>
            <button className="btn btn-primary !px-8 !py-4 !text-base" onClick={launch}>{t("landing.hero.launch")}</button>
          </div>
        </section>

        <footer className="border-t border-line">
          <div className="muted mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-6 py-8 text-sm">
            <Logo size={22} />

          </div>
        </footer>
      </div>
    </div>
  );
}
