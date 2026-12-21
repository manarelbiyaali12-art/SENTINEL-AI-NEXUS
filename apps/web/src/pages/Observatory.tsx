import { createElement } from "react";
import { useQuery } from "@tanstack/react-query";
import { Bars } from "../components/charts";
import { Source, Table } from "../components/Insights";
import { ErrorState, Figure, PageHeader, Skeleton } from "../components/ui";
import { useT } from "../i18n";
import { dateTime, int } from "../lib/format";
import { api } from "../services/api";

const COLOR: Record<string, string> = { stable: "var(--green)", moderate: "var(--amber)", drift: "var(--red)" };

export default function Observatory() {
  const t = useT();
  const { data: d, error } = useQuery({ queryKey: ["monitoring"], queryFn: api.monitoring });
  if (error) return <ErrorState error={error} />;
  if (!d) return <Skeleton height={320} />;
  const drifted = d.features.filter((f: { level: string }) => f.level === "drift");
  const features = [...d.features].sort((a, b) => Math.max(b.psi_validation, b.psi_test) - Math.max(a.psi_validation, a.psi_test));
  const hist = (k: string) => d.score_histogram[k] as number[];
  return (
    <>
      <PageHeader title="Analytics &amp; Model Monitoring" />
      {createElement("sentinel-analytics")}
      <div className="grid gap-10 lg:grid-cols-2">
        <section className="region">
          <div className="mb-4 flex items-center justify-between"><h2 className="font-bold">{t("obs.identity")}</h2><Source kind="historical" /></div>
          <dl className="space-y-2 text-sm">
            <div><dt className="muted text-xs">{t("obs.version")}</dt><dd className="font-bold">{d.model_version}</dd></div>
            <div><dt className="muted text-xs">{t("obs.trained")}</dt><dd>{dateTime(d.trained_at)}</dd></div>
            <div><dt className="muted text-xs">{t("obs.dataset")}</dt><dd>{d.dataset_version}</dd></div>
            <details className="mt-4 rounded-xl border border-line p-3"><summary className="cursor-pointer font-bold">{t("obs.params")} / SHA-256</summary><div className="mt-3 space-y-2">
            <div><dt className="muted text-xs">{t("obs.model.sha")}</dt><dd className="break-all font-mono text-xs">{d.model_sha256}</dd></div>
            <div><dt className="muted text-xs">{t("obs.data.sha")}</dt><dd className="break-all font-mono text-xs">{d.dataset_sha256}</dd></div>
            <div><dt className="muted text-xs">{t("obs.params")}</dt><dd className="break-words font-mono text-xs">{Object.entries(d.hyperparameters).map(([k, v]) => `${k}=${v}`).join(", ")}</dd></div>
            </div></details>
          </dl>
        </section>
        <section className="region">
          <div className="mb-4 flex items-center justify-between"><h2 className="font-bold">{t("obs.latency")}</h2><Source kind="live" /></div>
          <Figure label="ms" value={d.live.inference_ms_median} note={t("obs.latency.value", { median: d.live.inference_ms_median, p95: d.live.inference_ms_p95, n: d.live.samples })} />
          <h2 className="mb-2 mt-8 font-bold">{t("obs.alerts")}</h2>
          <p className="text-sm" style={{ color: drifted.length ? "var(--red)" : "var(--green)" }}>{drifted.length ? t("obs.alerts.some", { count: drifted.length }) : t("obs.alerts.none")}</p>
          <p className="muted mt-1 text-xs">{t("obs.score.psi", { v: d.score_psi.validation, t: d.score_psi.test })}</p>
          <h2 className="mb-2 mt-8 font-bold">{t("obs.quality")}</h2>
          <ul className="grid grid-cols-2 gap-2 text-sm">
            <li>{int(d.quality.rows_raw)} {t("obs.raw")}</li><li>{int(d.quality.rows_clean)} {t("obs.clean")}</li>
            <li>{int(d.quality.duplicates_removed)} {t("obs.dups")}</li><li>{d.quality.missing_cells} {t("obs.missing")}</li><li>{d.quality.negative_amounts} {t("obs.negative")}</li>
          </ul>
        </section>
      </div>
      <section className="region mt-10">
        <h2 className="mb-2 font-bold">{t("obs.scores")}</h2>
        <Bars data={hist("train").map((_, i) => ({ label: String(i * 5), values: [hist("train")[i], hist("validation")[i], hist("test")[i]] }))}
          names={[t("sci.train"), t("sci.validation"), t("sci.test")]} colors={["var(--cyan)", "var(--violet)", "var(--amber)"]} scale={(v) => Math.log10(1 + v)} />
      </section>
      <section className="region mt-10">
        <div className="mb-1 flex items-center justify-between"><h2 className="font-bold">{t("obs.drift")}</h2><Source kind="historical" /></div>
        
        <Table head={[t("obs.feature"), t("obs.psi.val"), t("obs.psi.test"), t("obs.level")]}
          rows={features.map((f) => [<b key="f" className="font-mono">{f.feature}</b>, f.psi_validation, f.psi_test,
            <span key="l" style={{ color: COLOR[f.level] }}>{t(`obs.level.${f.level}`)}</span>])} />
      </section>
    </>
  );
}
