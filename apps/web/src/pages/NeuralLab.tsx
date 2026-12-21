import { useQuery } from "@tanstack/react-query";
import { Source, Table } from "../components/Insights";
import { ErrorState, PageHeader, Skeleton } from "../components/ui";
import { useT } from "../i18n";
import { pct } from "../lib/format";
import { api } from "../services/api";

export default function NeuralLab() {
  const t = useT();
  const { data: d, error } = useQuery({ queryKey: ["neural"], queryFn: api.neural });
  if (error) return <ErrorState error={error} />;
  if (!d) return <Skeleton height={320} />;
  return (
    <>
      <PageHeader title={t("neu.title")}>{t("neu.intro")}</PageHeader>
      <section className="region">
        <div className="mb-3 flex items-center justify-between"><h2 className="font-bold">{t("neu.compare")}</h2><Source kind="historical" /></div>
        <Table head={[t("neu.model"), t("neu.kind"), t("neu.ap.val"), t("neu.ap.test"), t("neu.auc"), t("neu.precision"), t("neu.recall")]}
          rows={d.rows.map((r: Record<string, number | string>) => [<b key="m">{r.model}</b>, r.kind, pct(r.ap_validation as number), pct(r.ap_test as number), pct(r.roc_auc_test as number), pct(r.precision as number), pct(r.recall as number)])} />
      </section>
      
    </>
  );
}
