import { createElement } from "react";
import { useQuery } from "@tanstack/react-query";
import { Bars } from "../components/charts";
import { Source } from "../components/Insights";
import { CountUp, ErrorState, Figure, PageHeader, Skeleton } from "../components/ui";
import { useT } from "../i18n";
import { int, pct } from "../lib/format";
import { api } from "../services/api";

export default function DataIntel() {
  const t = useT();
  const { data: d, error } = useQuery({ queryKey: ["data-profile"], queryFn: api.dataProfile });
  if (error) return <ErrorState error={error} />;
  if (!d) return <Skeleton height={320} />;
  return (
    <>
      <PageHeader title="Analytics &amp; Model Monitoring" />
      <section className="region mb-10">
        <div className="mb-4 flex items-center justify-between"><h2 className="font-bold">{t("data.classes")}</h2><Source kind="historical" /></div>
        <div className="grid gap-8 sm:grid-cols-3">
          <Figure label={t("data.legit")} value={<CountUp value={d.classes.legit} format={int} />} />
          <Figure label={t("data.fraud")} color="var(--red)" value={<CountUp value={d.classes.fraud} format={int} />} />
          <Figure label={t("data.rate")} value={pct(d.classes.fraud_rate, 3)} />
        </div>
      </section>
      {createElement("sentinel-analytics", { "data-profile": JSON.stringify(d) })}
      <div className="grid gap-10 lg:grid-cols-2">
        <section className="region">
          <h2 className="mb-1 font-bold">{t("data.amount")}</h2><p className="muted mb-3 text-xs">{t("data.amount.note")}</p>
          <Bars data={d.amount.bins.map((b: string, i: number) => ({ label: b, values: [d.amount.legit[i], d.amount.fraud[i]] }))}
            names={[t("data.legit"), t("data.fraud")]} colors={["var(--cyan)", "var(--red)"]} scale={Math.sqrt} />
        </section>
        <section className="region">
          <h2 className="mb-3 font-bold">{t("data.time")}</h2>
          <Bars data={d.time.hours.map((h: number, i: number) => ({ label: String(h), values: [d.time.legit[i], d.time.fraud[i] * 50] }))}
            names={[t("data.legit"), `${t("data.fraud")} ×50`]} colors={["var(--cyan)", "var(--red)"]} />
        </section>
      </div>
    </>
  );
}
