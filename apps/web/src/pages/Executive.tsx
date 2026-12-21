import { useQuery } from "@tanstack/react-query";
import { Bars } from "../components/charts";
import { Source } from "../components/Insights";
import { CountUp, ErrorState, Figure, PageHeader, Skeleton } from "../components/ui";
import { useT } from "../i18n";
import { int, money, pct } from "../lib/format";
import { api } from "../services/api";

export default function Executive() {
  const t = useT();
  const { data, error } = useQuery({ queryKey: ["executive"], queryFn: api.executive, refetchInterval: 15_000 });
  if (error) return <ErrorState error={error} />;
  if (!data) return <Skeleton height={320} />;
  const { simulation: s, workload: w, model: m, last_evaluation: e } = data;
  const statuses = ["new", "assigned", "under_review", "escalated", "resolved"];
  return (
    <>
      <PageHeader title={t("exec.title")}>{t("exec.intro")}</PageHeader>
      <section className="region mb-10">
        <div className="mb-4 flex items-center justify-between"><h2 className="font-bold">{t("exec.sim")}</h2><Source kind="simulation" /></div>
        <div className="grid gap-8 sm:grid-cols-2 lg:grid-cols-4">
          <Figure label={t("exec.tx")} value={<CountUp value={s.transactions} format={int} />} />
          <Figure label={t("exec.amount")} note={t("amount.unit")} value={<CountUp value={s.amount_total} format={money} />} />
          <Figure label={t("exec.flagged")} color="var(--red)" value={<CountUp value={s.flagged} format={int} />} />
          <Figure label={t("exec.rate")} value={pct(s.alert_rate, 2)} note={t("exec.caught", { total: s.labelled_frauds })} />
        </div>
        <h3 className="mb-2 mt-8 text-sm font-bold">{t("exec.hist")}</h3>
        <Bars data={s.score_histogram.map((v: number, i: number) => ({ label: `${i * 10}`, values: [v] }))} names={[t("exec.tx")]} colors={["var(--cyan)"]} scale={(v) => Math.sqrt(v)} />
      </section>
      <div className="grid gap-10 lg:grid-cols-2">
        <section className="region">
          <div className="mb-4 flex items-center justify-between"><h2 className="font-bold">{t("exec.workload")}</h2><Source kind="live" /></div>
          <Figure label={t("exec.cases")} value={w.cases} note={`${w.unassigned_open} ${t("exec.unassigned")}`} />
          <h3 className="mb-2 mt-6 text-sm font-bold">{t("exec.status")}</h3>
          <Bars data={statuses.map((k) => ({ label: t(`status.${k}`), values: [w.by_status[k] ?? 0] }))} names={[t("exec.cases")]} colors={["var(--violet)"]} />
        </section>
        <section className="region">
          <div className="mb-4 flex items-center justify-between"><h2 className="font-bold">{t("exec.eval")}</h2><Source kind="historical" /></div>
          <div className="grid grid-cols-3 gap-4">
            <Figure size="text-3xl" label={t("exec.ap")} value={pct(e.average_precision)} />
            <Figure size="text-3xl" label={t("exec.precision")} value={pct(e.precision)} />
            <Figure size="text-3xl" label={t("exec.recall")} value={pct(e.recall)} />
          </div>
          <p className="mt-4 text-sm">{t("exec.confusion", { tp: e.tp, fp: e.fp, fn: e.fn })}</p>
          <p className="muted mt-1 text-xs">{t("exec.eval.note")}</p>
          <div className="mt-6 flex items-center justify-between"><h3 className="text-sm font-bold">{t("exec.model")}</h3><Source kind="live" /></div>
          <p className="mt-1 text-sm">{m.version} · {t("ui.model", { version: m.version, trees: m.trees })} · {t("exec.backend")} : <b className="text-green">{t("exec.ready")}</b></p>
        </section>
      </div>
    </>
  );
}
