import { useQuery } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { CaseDrawer, CaseFile } from "../components/CaseFile";
import { Empty, ErrorState, PageHeader, Skeleton } from "../components/ui";
import { useAuth } from "../auth/AuthContext";
import { useT } from "../i18n";
import { API } from "../services/api";
import { money, pct, STATUS_ORDER } from "../lib/format";
import { api } from "../services/api";
import type { AlertStatus } from "../types";

const STATUSES: AlertStatus[] = STATUS_ORDER;
const PER_PAGE = 8;

export default function Investigation() {
  const t = useT();
  const { can } = useAuth();
  const { data, error, isLoading } = useQuery({ queryKey: ["alerts"], queryFn: api.alerts });
  const [params, setParams] = useSearchParams();
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState(() => { try { return localStorage.getItem("sentinel-filter") ?? ""; } catch { return ""; } });
  const [board, setBoard] = useState(false);
  const [page, setPage] = useState(0);
  useEffect(() => { try { localStorage.setItem("sentinel-filter", status); } catch { /* filtre non mémorisé */ } setPage(0); }, [status, search]);

  const rows = (data ?? []).filter((a) => (!status || a.status === status) &&
    `${a.transaction_id} ${a.assignee}`.toLowerCase().includes(search.toLowerCase()));
  const pages = Math.max(1, Math.ceil(rows.length / PER_PAGE));
  const current = data?.find((a) => a.id === Number(params.get("alert")));
  const open = (id: number) => setParams({ alert: String(id) });
  const waiting = (data ?? []).filter((a) => a.status === "new").length;

  return (
    <>
      <PageHeader title={t("inv.title")}
        actions={<div className="flex flex-wrap gap-2">
          <button className={`btn ${board ? "" : "btn-active"}`} onClick={() => setBoard(false)}>{t("inv.queue")}</button>
          <button className={`btn ${board ? "btn-active" : ""}`} onClick={() => setBoard(true)}>{t("inv.kanban")}</button>
          {can("alerts:export") && <a className="btn" href={`${API}/alerts/export.csv`}><Download size={14} /> {t("inv.export")}</a>}
        </div>}>
        {data?.length ? t("inv.summary", { count: data.length, waiting }) : ""}
      </PageHeader>
      {error && <ErrorState error={error} />}
      {isLoading && <Skeleton />}
      {data && !data.length && <Empty>{t("inv.empty")} <Link className="text-cyan" to="/command">{t("inv.start")}</Link> {t("inv.empty.tail")}</Empty>}

      {!!data?.length && !board && (
        <div className="grid gap-10 lg:grid-cols-[300px_minmax(0,1fr)]">
          <section aria-label={t("inv.queue")}>
            <input className="field" placeholder={t("inv.search")} aria-label={t("inv.search.label")} value={search} onChange={(e) => setSearch(e.target.value)} />
            <select className="field mt-3" value={status} onChange={(e) => setStatus(e.target.value)} aria-label={t("inv.status")}>
              <option value="">{t("inv.status.all")}</option>
              {STATUSES.map((s) => <option key={s} value={s}>{t(`status.${s}`)}</option>)}
            </select>
            <ul className="mt-3">
              {rows.slice(page * PER_PAGE, (page + 1) * PER_PAGE).map((a) => (
                <li key={a.id} className="relative border-t border-line">
                  {current?.id === a.id && <motion.span layoutId="case" className="absolute inset-0 bg-surface" />}
                  <button onClick={() => open(a.id)} className="relative flex w-full items-center justify-between gap-2 px-3 py-3 text-left" aria-label={t("inv.examine", { id: a.transaction_id })} aria-pressed={current?.id === a.id}>
                    <span><span className="block font-mono text-sm">{a.transaction_id}</span><span className="muted text-xs">{money(a.amount)}, {t(`status.${a.status}`).toLowerCase()}</span></span>
                    <span className="numeral text-2xl text-red">{pct(a.score, 0)}</span>
                  </button>
                </li>
              ))}
            </ul>
            <div className="mt-3 flex items-center justify-between text-xs">
              <button className="btn" disabled={page === 0} onClick={() => setPage(page - 1)}>{t("ui.previous")}</button>
              <span className="muted">{t("ui.page.of", { page: page + 1, pages })}</span>
              <button className="btn" disabled={page >= pages - 1} onClick={() => setPage(page + 1)}>{t("ui.next")}</button>
            </div>
          </section>
          <section className="min-w-0">
            {current ? (
              <motion.div key={current.id} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}><CaseFile txId={current.transaction_id} columns /></motion.div>
            ) : (
              <div className="stage-surface grid min-h-80 place-items-center p-8 text-center">
                <div><p className="display text-3xl">{t("inv.pick")}</p>
                  <p className="muted mt-2 text-sm">{t("inv.sorted")}</p>
                  {rows[0] && <button className="btn btn-primary mt-5" onClick={() => open(rows[0].id)}>{t("inv.urgent")}</button>}</div>
              </div>
            )}
          </section>
        </div>
      )}

      {!!data?.length && board && (
        <div className="grid gap-5 md:grid-cols-5">
          {STATUSES.map((s) => (
            <section key={s} className="region">
              <h2 className="mb-3 text-sm font-bold">{t(`status.${s}`)} <span className="muted">{data.filter((a) => a.status === s).length}</span></h2>
              <div className="max-h-[60vh] space-y-2 overflow-auto">
                {data.filter((a) => a.status === s).map((a) => (
                  <motion.button layoutId={`card-${a.id}`} key={a.id} className="flex w-full justify-between rounded-xl bg-surface px-3 py-3 font-mono text-xs" onClick={() => open(a.id)}>
                    <span>{a.transaction_id}</span><span className="text-red">{pct(a.score, 0)}</span>
                  </motion.button>
                ))}
              </div>
            </section>
          ))}
        </div>
      )}
      <AnimatePresence>{board && current && <CaseDrawer key={current.id} txId={current.transaction_id} onClose={() => setParams({})} />}</AnimatePresence>
    </>
  );
}
