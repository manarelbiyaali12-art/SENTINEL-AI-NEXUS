import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { Bars } from "../components/charts";
import { ErrorState, Figure, PageHeader, Panel, Skeleton } from "../components/ui";
import { int, pct } from "../lib/format";
import { api } from "../services/api";
import { useT } from "../i18n";


export default function About({ notFound = false }: { notFound?: boolean }) {
  const t = useT();
  const { data, error } = useQuery({ queryKey: ["metrics"], queryFn: api.metrics, enabled: !notFound });
  if (notFound) return <Panel><p>{t("about.notfound")} <Link className="text-cyan" to="/command">{t("about.notfound.back")}</Link></p></Panel>;
  if (error) return <ErrorState error={error} />;
  if (!data) return <Skeleton height={400} />;
  const d = data.dataset;

  return (
    <>
      <PageHeader title={t("about.title")}>
        {d.name + " · " + d.license}
      </PageHeader>
      <div className="grid gap-8 border-y border-line py-8 md:grid-cols-[2fr_1fr_1fr_1fr]">
        <Figure size="text-7xl" label={t("about.fig.transactions")} note={t("about.fig.duplicates", { count: int(d.duplicates_removed) })} value={int(d.rows)} />
        <Figure size="text-5xl" label={t("about.fig.frauds")} color="var(--red)" value={int(d.frauds)} />
        <Figure size="text-5xl" label={t("about.fig.rate")} note={t("about.fig.rate.note")} value={pct(d.frauds / d.rows, 3)} />
        <Figure size="text-5xl" label={t("about.fig.missing")} value={int(d.missing_values)} />
      </div>

      <Panel title={t("about.split.title")} hint={t("about.split.hint")} className="mt-10 !border-0">
        <div className="flex flex-col gap-1 md:flex-row">
          {([["train", t("about.split.train"), 60, "var(--violet)"], ["validation", t("about.split.validation"), 20, "var(--cyan)"], ["test", t("about.split.test"), 20, "var(--text)"]] as const).map(([k, role, share, color]) => (
            <div key={k} style={{ flex: share }} className="border-t-4 pt-3" >
              <span className="block h-1 -translate-y-4" style={{ background: color }} />
              <p className="font-bold">{role}</p>
              <p className="muted text-sm">{t("about.split.line", { name: t(`about.split.name.${k}`), rows: int(d.splits[k].rows), frauds: d.splits[k].frauds })}</p>
            </div>
          ))}
        </div>
      </Panel>

      <div className="mt-10 grid gap-10 lg:grid-cols-2">
        <Panel title={t("about.amounts.title")} hint={t("about.amounts.hint")}>
          <Bars data={d.amount_histogram.map((h) => ({ label: h.bin, values: [(h.legit / (d.rows - d.frauds)) * 100, (h.fraud / d.frauds) * 100] }))}
            names={[t("about.amounts.legit"), t("about.amounts.fraud")]} colors={["var(--cyan)", "var(--red)"]} format={(v) => pct(v / 100)} />
        </Panel>
        
      </div>
    </>
  );
}
