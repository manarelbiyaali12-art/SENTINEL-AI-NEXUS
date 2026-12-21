import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { ChevronLeft, ChevronRight, Footprints } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useState } from "react";
import { Aggregation } from "../components/Aggregation";
import { TreeCanvas } from "../components/TreeCanvas";
import { ErrorState, PageHeader, Panel, Skeleton } from "../components/ui";
import { useT } from "../i18n";
import { api } from "../services/api";
import type { TreeNode } from "../types";



function onPath(root: TreeNode): TreeNode[] {
  const next = root.children.find((c) => c.on_path);
  return [root, ...(next ? onPath(next) : [])];
}

/** Fiche du nœud sélectionné : tout vient du modèle sauvegardé. */
function Inspector({ node }: { node: TreeNode }) {
  const t = useT();

  return (
    <motion.div key={node.id} initial={{ opacity: 0, x: 12 }} animate={{ opacity: 1, x: 0 }}>
      <p className="display text-3xl">{node.leaf ? t("forest.inspector.leaf") : `${node.feature} ≤ ${node.threshold!.toFixed(4)}`}</p>
      {!node.leaf && node.value !== undefined && node.on_path && (
        <p className="mt-2 text-sm">{t("forest.inspector.this")} <b className="font-mono">{node.feature} = {node.value.toFixed(4)}</b>, {t("forest.inspector.so")} <b className="text-cyan">{node.value <= node.threshold! ? t("forest.yes") : t("forest.no")}</b>.</p>
      )}
      {!node.on_path && <p className="muted mt-2 text-sm">{t("forest.inspector.offPath")}</p>}

    </motion.div>
  );
}

export default function Forest() {
  const t = useT();
  const scenarios = useQuery({ queryKey: ["scenarios"], queryFn: api.scenarios });
  const [chosen, setChosen] = useState("");
  const [index, setIndex] = useState(0);
  const [depth, setDepth] = useState(3);
  const [node, setNode] = useState<TreeNode | null>(null);
  const [step, setStep] = useState<number | null>(null);
  const txId = chosen || scenarios.data?.find((s) => s.key === "fraud")?.id;
  const tree = useQuery({ queryKey: ["tree", index, txId, depth], queryFn: () => api.tree(index, txId!, depth), enabled: !!txId, placeholderData: keepPreviousData });
  const votes = useQuery({ queryKey: ["votes", txId], queryFn: () => api.votes(txId!), enabled: !!txId });
  const threshold = useQuery({ queryKey: ["health"], queryFn: api.health }).data?.threshold ?? 0.35;
  const route = tree.data ? onPath(tree.data.root) : [];
  const n = tree.data?.n_trees ?? 150;

  useEffect(() => { setNode(null); setStep(null); }, [index, txId, depth]);
  useEffect(() => {
    if (step === null || step >= route.length - 1) return;
    const timer = setTimeout(() => { setStep(step + 1); setNode(route[step + 1]); }, 1500);
    return () => clearTimeout(timer);
  }, [step, route]);
  const walk = (to: number) => { setStep(to); setNode(route[to]); };

  return (
    <>
      <PageHeader title={t("forest.title")}>
        {t("forest.intro")}
      </PageHeader>
      {(tree.error || scenarios.error) && <ErrorState error={(tree.error ?? scenarios.error)!} />}

      <div className="mb-4 flex flex-wrap items-center gap-3 text-sm">
        <select className="field !w-auto" aria-label={t("forest.tx")} value={txId ?? ""} onChange={(e) => setChosen(e.target.value)}>
          {scenarios.data?.map((s) => <option key={s.key} value={s.id}>{s.title} ({s.id})</option>)}
        </select>
        <div className="flex items-center gap-2">
          <button className="btn btn-icon" aria-label={t("forest.prev")} disabled={index === 0} onClick={() => setIndex(index - 1)}><ChevronLeft size={15} /></button>
          <span className="w-28 text-center font-mono">{t("forest.treeOf", { i: index + 1, n })}</span>
          <button className="btn btn-icon" aria-label={t("forest.next")} disabled={index >= n - 1} onClick={() => setIndex(index + 1)}><ChevronRight size={15} /></button>
          <input type="range" className="w-40 accent-cyan" aria-label={t("forest.treeNumber")} min={0} max={n - 1} value={index} onChange={(e) => setIndex(Number(e.target.value))} />
        </div>
        <label className="flex items-center gap-2">{t("forest.levels")}
          <select className="field !w-auto" value={depth} onChange={(e) => setDepth(Number(e.target.value))}>{[1, 2, 3, 4, 5].map((d) => <option key={d}>{d}</option>)}</select>
        </label>
        <button className="btn btn-primary" disabled={!route.length} onClick={() => walk(0)}><Footprints size={14} /> {t("forest.follow")}</button>
      </div>

      <div className="grid gap-8 xl:grid-cols-[minmax(0,1fr)_320px]">
        <div className="min-w-0">
          {tree.data ? <TreeCanvas root={tree.data.root} selected={node?.id ?? null} onSelect={(x) => { setStep(null); setNode(x); }} revealed={step} focus={step === null ? null : route[step]?.id ?? null} />
            : <Skeleton height={560} />}
          <AnimatePresence>
            {step !== null && (
              <motion.ol initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="mt-3 flex flex-wrap gap-2" aria-label={t("forest.steps")}>
                {route.map((r, i) => (
                  <li key={r.id}><button className={`btn font-mono ${i === step ? "btn-active" : ""}`} onClick={() => walk(i)}>
                    {r.leaf ? t("forest.leaf") : r.truncated ? t("forest.hidden") : `${r.feature} ${r.value! <= r.threshold! ? "≤" : ">"} ${r.threshold!.toFixed(2)}`}
                  </button></li>
                ))}
              </motion.ol>
            )}
          </AnimatePresence>
        </div>
        <section className="region" aria-live="polite">
          {node ? <Inspector node={node} /> : tree.data && <Inspector node={tree.data.root} />}
        </section>
      </div>

      <Panel title={t("forest.agg.title", { n: 150 })} hint={t("forest.agg.hint")} className="mt-10">
        {votes.data ? <Aggregation votes={votes.data} index={index} threshold={threshold} onPick={setIndex} /> : <Skeleton />}
      </Panel>


    </>
  );
}
