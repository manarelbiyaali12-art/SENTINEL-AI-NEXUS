import { useMutation, useQuery } from "@tanstack/react-query";
import { ChevronDown, ScanSearch, Upload } from "lucide-react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";
import { useT, type TFunction } from "../i18n";
import { CaseDrawer } from "../components/CaseFile";
import { RiskDial } from "../components/RiskDial";
import { ShapWaterfall } from "../components/ShapWaterfall";
import { Empty, ErrorState, PageHeader, Panel, RiskBadge } from "../components/ui";
import { int, pct } from "../lib/format";
import { api } from "../services/api";
import type { Explanation, Features, Prediction, Votes } from "../types";

const PCA = Array.from({ length: 28 }, (_, i) => `V${i + 1}`);
const NAMES = ["Amount", ...PCA];
const toFields = (f: Features) => Object.fromEntries(NAMES.map((n) => [n, String(f[n])]));
const STAGES = ["input", "validation", "forest", "score", "shap", "decision"];

interface Result { step: number; prediction?: Prediction; votes?: Votes; explanation?: Explanation; }

/** Empreinte des 28 composantes : une barre par variable, vers le haut ou le bas. */
function Fingerprint({ fields, t }: { fields: Record<string, string>; t: TFunction }) {
  return (
    <svg viewBox="0 0 280 60" className="w-full" role="img" aria-label={t("studio.fingerprint")}>
      <line x1="0" y1="30" x2="280" y2="30" stroke="var(--line)" />
      {PCA.map((name, i) => {
        const v = Math.max(-10, Math.min(10, Number(fields[name]) || 0));
        const h = Math.max(1, Math.abs(v) * 2.8);
        return <motion.rect key={name} x={i * 10 + 2} width="6" rx="2" fill={v < 0 ? "var(--violet)" : "var(--cyan)"}
          initial={false} animate={{ y: v >= 0 ? 30 - h : 30, height: h }}><title>{`${name} = ${v.toFixed(2)}`}</title></motion.rect>;
      })}
    </svg>
  );
}

export default function Studio() {
  const t = useT();
  const [params, setParams] = useSearchParams();
  const scenarios = useQuery({ queryKey: ["scenarios"], queryFn: api.scenarios });
  const txId = params.get("tx") ?? scenarios.data?.find((s) => s.key === "fraud")?.id;
  const detail = useQuery({ queryKey: ["transaction", txId], queryFn: () => api.transaction(txId!), enabled: !!txId });
  const [fields, setFields] = useState<Record<string, string>>({});
  const [invalid, setInvalid] = useState("");
  const [advanced, setAdvanced] = useState(false);
  const [result, setResult] = useState<Result>({ step: 0 });
  const [failure, setFailure] = useState<Error | null>(null);
  const [drawer, setDrawer] = useState(false);
  const run = useRef(0); // identifie l'analyse en cours : toute modification l'annule
  const reduced = useReducedMotion();
  const batch = useMutation({ mutationFn: api.batch });

  const clear = () => { run.current += 1; setResult({ step: 0 }); setFailure(null); };
  useEffect(() => { if (detail.data) { setFields(toFields(detail.data.features)); setInvalid(""); clear(); } }, [detail.data]);

  /** Les appels sont enchaînés : une étape ne s'allume que lorsque sa réponse est arrivée.
      La courte pause sert seulement à laisser lire l'animation. */
  async function analyse(features: Features) {
    const id = ++run.current;
    const pause = () => new Promise((done) => setTimeout(done, reduced ? 0 : 380));
    const show = async (patch: Result) => { if (run.current === id) setResult((r) => ({ ...r, ...patch })); await pause(); };
    setFailure(null);
    setResult({ step: 2 });
    try {
      await pause();
      const prediction = await api.predict(features);   // le serveur valide puis prédit
      await show({ step: 3 });
      const votes = await api.postVotes(features);
      await show({ step: 3, votes });
      await show({ step: 4, prediction });
      const explanation = await api.explain(features);
      await show({ step: 5, explanation });
    } catch (error) {
      if (run.current === id) { setFailure(error as Error); setResult({ step: 1 }); }
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    const bad = NAMES.filter((n) => fields[n]?.trim() === "" || !Number.isFinite(Number(fields[n])));
    if (bad.length || Number(fields.Amount) < 0) {
      setInvalid(bad.length ? t("studio.invalid", { fields: bad.join(", ") }) : t("studio.amount.positive"));
      return;
    }
    setInvalid("");
    void analyse(Object.fromEntries(NAMES.map((n) => [n, Number(fields[n])])));
  }
  const change = (name: string, value: string) => { setFields({ ...fields, [name]: value }); clear(); };

  const edited = !!detail.data && NAMES.some((n) => Number(fields[n]) !== detail.data.features[n]);
  const { step, prediction, votes, explanation } = result;
  const busy = step > 0 && step < 5 && !failure;

  return (
    <>
      <PageHeader title={t("studio.title")}>{t("studio.intro")}</PageHeader>
      {(detail.error || scenarios.error) && <ErrorState error={(detail.error ?? scenarios.error)!} />}

      <div className="grid gap-10 xl:grid-cols-[360px_minmax(0,1fr)]">
        <form onSubmit={submit} noValidate>
          <div role="group" aria-label={t("studio.scenarios")}>
            {scenarios.data?.map((s) => (
              <button type="button" key={s.key} onClick={() => setParams({ tx: s.id })} className="relative flex w-full justify-between border-t border-line py-2.5 pl-3 text-left text-sm">
                {s.id === txId && <motion.span layoutId="scenario" className="absolute inset-y-0 left-0 w-0.5 bg-cyan" />}
                <span className={s.id === txId ? "font-bold" : "muted"}>{s.title}</span><span className="muted font-mono text-xs">{s.id}</span>
              </button>
            ))}
          </div>
          <label className="mt-6 block">
            <span className="muted text-xs">{t("studio.amount")}</span>
            <input className="field numeral !text-6xl" inputMode="decimal" value={fields.Amount ?? ""} onChange={(e) => change("Amount", e.target.value)} />
          </label>
          <p className="muted mt-2 text-xs">{edited ? t("studio.edited") : t("studio.authentic")}</p>

          <div className="mt-6 border-y border-line py-3">
            <button type="button" className="flex w-full items-center justify-between text-sm font-bold" aria-expanded={advanced} onClick={() => setAdvanced(!advanced)}>
              {t("studio.pca")}<motion.span animate={{ rotate: advanced ? 180 : 0 }}><ChevronDown size={16} /></motion.span>
            </button>
            <div className="mt-3"><Fingerprint fields={fields} t={t} /></div>
            <AnimatePresence initial={false}>
              {advanced && (
                <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden">
                  <p className="muted my-2 text-xs">{t("studio.pca.note")}</p>
                  <div className="grid grid-cols-4 gap-x-3 gap-y-1">
                    {PCA.map((n) => (
                      <label key={n}><span className="muted font-mono text-[11px]">{n}</span>
                        <input className="field font-mono !text-xs" inputMode="decimal" value={fields[n] ?? ""} onChange={(e) => change(n, e.target.value)} /></label>
                    ))}
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </div>
          {invalid && <p className="mt-3 text-sm text-red" role="alert">{invalid}</p>}
          <button className="btn btn-primary mt-4 w-full !py-3" disabled={busy || !fields.Amount}><ScanSearch size={15} /> {t("studio.analyse")}</button>
          <label className="btn mt-3 w-full"><Upload size={14} /> {t("studio.csv")}
            <input type="file" accept=".csv" className="sr-only" onChange={(e) => { const f = e.target.files?.[0]; if (f) batch.mutate(f); e.target.value = ""; }} />
          </label>
          {batch.data && <p className="mt-2 text-sm">{t("studio.csv.rows", { count: int(batch.data.count) })} <b className="text-red">{t("studio.csv.alerts", { count: int(batch.data.alerts) })}</b>.</p>}
          {batch.error && <p role="alert" className="mt-2 text-sm text-red">{batch.error.message}</p>}
        </form>

        <div className="stage-surface p-5 md:p-8">
          <ol className="flex" aria-label={t("studio.steps")}>
            {STAGES.map((stage, i) => (
              <li key={stage} className="relative flex-1 pt-4 text-center">
                {i > 0 && (<><span className="absolute right-1/2 top-[5px] h-px w-full bg-line" />
                  <motion.span className="absolute right-1/2 top-[5px] h-px origin-left bg-cyan" style={{ width: "100%" }} initial={false} animate={{ scaleX: i <= step ? 1 : 0 }} /></>)}
                <span className={`absolute left-1/2 top-0 z-10 h-[11px] w-[11px] -translate-x-1/2 rounded-full border ${i <= step ? "border-cyan bg-cyan" : "border-line bg-navy"} ${busy && i === step ? "animate-ping" : ""}`} />
                <span className={`hidden text-xs sm:block ${i <= step ? "font-bold" : "muted"}`}>{t(`studio.stage.${stage}`)}</span>
              </li>
            ))}
          </ol>
          {failure && <div className="mt-6"><ErrorState error={failure} /></div>}
          {step === 0 && !failure && <Empty>{t("studio.empty")}</Empty>}
          {busy && <div className="loading-line mt-8" />}

          <div className="mt-8 grid items-center gap-8 lg:grid-cols-2">
            {prediction && (
              <motion.div initial={{ opacity: 0, scale: 0.92 }} animate={{ opacity: 1, scale: 1 }} className="text-center">
                <RiskDial score={prediction.score} threshold={prediction.threshold} level={prediction.risk_level} />
                <p className="display mt-1 text-4xl" style={{ color: prediction.is_fraud ? "var(--red)" : "var(--green)" }}>
                  {prediction.is_fraud ? t("studio.suspect") : t("studio.noalert")}
                </p>
                <p className="mt-3"><RiskBadge level={prediction.risk_level} /></p>
                <p className="muted mt-2 font-mono text-xs">{t("studio.model.line", { version: prediction.model_version, ms: prediction.latency_ms })}</p>
              </motion.div>
            )}
            {votes && (
              <div className={prediction ? "" : "lg:col-span-2"}>
                <h2 className="font-bold">{t("studio.votes", { count: votes.trees.length })}</h2>
                <p className="muted mb-3 text-xs">{t("studio.votes.hint", { mean: votes.mean.toFixed(4) })}</p>
                <div className="grid grid-cols-[repeat(15,1fr)] gap-1" role="img" aria-label={t("studio.votes.aria", { mean: pct(votes.mean) })}>
                  {votes.trees.map((p, i) => (
                    <motion.span key={i} title={t("studio.votes.tree", { n: i + 1, value: pct(p) })} className="aspect-square rounded-[3px]"
                      style={{ background: `color-mix(in srgb, var(--red) ${Math.round(p * 100)}%, color-mix(in srgb, var(--cyan) 18%, var(--surface)))` }}
                      initial={{ opacity: 0, scale: 0 }} animate={{ opacity: 1, scale: 1 }} transition={{ delay: i * 0.004 }} />
                  ))}
                </div>
              </div>
            )}
          </div>

          {explanation && prediction && (
            <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} className="mt-10 grid gap-10 lg:grid-cols-[1.5fr_1fr]">
              <Panel title={t("studio.why")} className="!bg-transparent"><ShapWaterfall data={explanation} /></Panel>
              <Panel title={t("studio.analyst")} className="!bg-transparent">
                <p className="text-sm">{prediction.is_fraud ? t("studio.recommend.fraud") : t("studio.recommend.ok")}</p>
                {detail.data && !edited ? (<>
                  <p className="muted mt-3 text-sm">{t("studio.label.prefix")} <b className="text-text">{detail.data.label ? t("studio.label.fraud") : t("studio.label.legit")}</b></p>
                  <button className="btn btn-primary mt-4" onClick={() => setDrawer(true)}>{t("studio.examine")}</button>
                </>) : <p className="muted mt-3 text-sm">{t("studio.synthetic")}</p>}
              </Panel>
            </motion.div>
          )}
        </div>
      </div>
      <AnimatePresence>{drawer && txId && <CaseDrawer txId={txId} onClose={() => setDrawer(false)} />}</AnimatePresence>
    </>
  );
}
