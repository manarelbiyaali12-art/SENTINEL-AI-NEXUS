import { useQuery } from "@tanstack/react-query";
import { LineChart } from "../components/charts";
import { Source } from "../components/Insights";
import { ErrorState, PageHeader, Skeleton } from "../components/ui";
import { useT } from "../i18n";
import { api } from "../services/api";

type P = { x: number; y: number };

export default function Science() {
  const t = useT();
  const { data: d, error } = useQuery({ queryKey: ["science"], queryFn: api.science });
  if (error) return <ErrorState error={error} />;
  if (!d) return <Skeleton height={320} />;
  const cal = d.calibration;
  const line = (rows: { predicted: number; observed: number }[]): P[] => rows.map((r) => ({ x: r.predicted, y: r.observed }));
  const curve = (rows: Record<string, number>[], x: string, y: string): P[] => rows.map((r) => ({ x: r[x], y: r[y] }));
  const lc = d.learning_curve;
  const depth = d.validation_curves.max_depth, leaf = d.validation_curves.min_samples_leaf;
  const dom = (rows: Record<string, number>[], key: string): [number, number] => [Math.min(...rows.map((r) => r[key])), Math.max(...rows.map((r) => r[key]))];
  
  return (
    <>
      <PageHeader title={t("sci.title")}>{t("sci.intro")}</PageHeader>
      
      <div className="grid gap-10 lg:grid-cols-2">
        <section className="region">
          <div className="mb-2 flex items-center justify-between"><h2 className="font-bold">{t("sci.calibration")}</h2><Source kind="historical" /></div>
          <p className="muted mb-3 text-xs">{t("sci.reliability")}</p>
          <LineChart xLabel={t("sci.x.score")} yLabel={t("sci.y.observed")} height={220}
            series={[{ name: t("sci.ideal"), color: "var(--muted)", points: [{ x: 0, y: 0 }, { x: 1, y: 1 }] },
                     { name: t("sci.raw"), color: "var(--cyan)", points: line(cal.reliability_raw_test) },
                     { name: t("sci.iso"), color: "var(--amber)", points: line(cal.reliability_calibrated_test) }]} />
          <p className="mt-3 text-sm">{t("sci.brier", { raw: cal.brier_raw_test, cal: cal.brier_calibrated_test })}</p>
          
        </section>
        <section className="region">
          <h2 className="mb-1 font-bold">{t("sci.learning")}</h2>
          <LineChart xLabel={t("sci.x.fraction")} yLabel={t("sci.y.ap")} height={220} xDomain={[0, 1]} yDomain={[0.6, 1]}
            series={[{ name: t("sci.train"), color: "var(--cyan)", points: curve(lc, "fraction", "ap_train") },
                     { name: t("sci.validation"), color: "var(--violet)", points: curve(lc, "fraction", "ap_validation") }]} />
        </section>
        <section className="region">
          <h2 className="mb-3 font-bold">{t("sci.valcurves")} : {t("sci.depth")}</h2>
          <LineChart xLabel={t("sci.x.depth")} yLabel={t("sci.y.ap")} height={200} xDomain={dom(depth, "value")} yDomain={[0.6, 1]}
            series={[{ name: t("sci.train"), color: "var(--cyan)", points: curve(depth, "value", "ap_train") },
                     { name: t("sci.validation"), color: "var(--violet)", points: curve(depth, "value", "ap_validation") }]} />
        </section>
        <section className="region">
          <h2 className="mb-3 font-bold">{t("sci.valcurves")} : {t("sci.leaf")}</h2>
          <LineChart xLabel={t("sci.x.leaf")} yLabel={t("sci.y.ap")} height={200} xDomain={dom(leaf, "value")} yDomain={[0.6, 1]}
            series={[{ name: t("sci.train"), color: "var(--cyan)", points: curve(leaf, "value", "ap_train") },
                     { name: t("sci.validation"), color: "var(--violet)", points: curve(leaf, "value", "ap_validation") }]} />
        </section>
      </div>
      
    </>
  );
}
