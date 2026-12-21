import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { X } from "lucide-react";
import { motion } from "motion/react";
import { useEffect, useState, type FormEvent } from "react";
import { createPortal } from "react-dom";
import { Link } from "react-router-dom";
import { money, pct } from "../lib/format";
import { api } from "../services/api";
import type { Alert, AlertStatus } from "../types";
import { ShapWaterfall } from "./ShapWaterfall";
import { ErrorState, Skeleton } from "./ui";

import { useAuth } from "../auth/AuthContext";
import { useT } from "../i18n";
import { STATUS_ORDER, dateTime } from "../lib/format";
import type { Resolution } from "../types";

/** Transitions autorisées : miroir de l'API, qui reste l'autorité (elle refuse tout le reste). */
const NEXT: Record<AlertStatus, AlertStatus[]> = {
  new: ["assigned", "under_review"], assigned: ["under_review", "escalated"], under_review: ["escalated", "resolved"],
  escalated: ["under_review", "resolved"], resolved: ["under_review"],
};

/** Parcours de revue : chaque étape est un statut réel enregistré en base. */
function Steps({ status }: { status: AlertStatus }) {
  const t = useT();
  const reached = STATUS_ORDER.indexOf(status);
  return (
    <ol className="grid grid-cols-5 gap-1" aria-label={t("case.workflow")}>
      {STATUS_ORDER.map((s, i) => (
        <li key={s} aria-current={s === status ? "step" : undefined} className="border-t-2 pt-2 text-[11px]"
          style={{ borderColor: i <= reached ? "var(--cyan)" : "var(--line)", fontWeight: s === status ? 700 : 400 }}>{t(`status.${s}`)}</li>
      ))}
    </ol>
  );
}

/** Dossier d'une transaction : preuves, explication, décision humaine, historique. */
export function CaseFile({ txId, columns = false }: { txId: string; columns?: boolean }) {
  const t = useT();
  const { user, can } = useAuth();
  const client = useQueryClient();
  const refresh = () => client.invalidateQueries({ queryKey: ["alerts"] });
  const detail = useQuery({ queryKey: ["transaction", txId], queryFn: () => api.transaction(txId) });
  const explanation = useQuery({ queryKey: ["explain", txId], queryFn: () => api.explainTransaction(txId), enabled: !!detail.data });
  const alerts = useQuery({ queryKey: ["alerts"], queryFn: api.alerts });
  const threshold = useQuery({ queryKey: ["health"], queryFn: api.health }).data?.threshold;
  const alert: Alert | undefined = alerts.data?.find((a) => a.transaction_id === txId);
  const open = useMutation({ mutationFn: () => api.openCase(txId), onSuccess: refresh });
  const update = useMutation({ mutationFn: (body: { status?: AlertStatus; assignee?: string; resolution?: Resolution; reason?: string }) => api.updateAlert(alert!.id, body), onSuccess: refresh });
  const assignees = useQuery({ queryKey: ["assignees"], queryFn: api.assignees, enabled: can("alerts:work_own") });
  const [resolution, setResolution] = useState<Resolution>("confirmed_fraud");
  const [reason, setReason] = useState("");
  const note = useMutation({ mutationFn: (text: string) => api.addNote(alert!.id, text), onSuccess: refresh });
  const [text, setText] = useState("");
  const [assignee, setAssignee] = useState("");
  useEffect(() => { setAssignee(alert?.assignee ?? ""); setText(""); setReason(""); }, [alert?.id, alert?.assignee]);
  const mine = !!alert && alert.assignee === user?.username;
  const canWork = can("alerts:work_any") || (can("alerts:work_own") && mine);
  const canClaim = !!alert && alert.status === "new" && !alert.assignee && can("alerts:work_own");

  function addNote(e: FormEvent) {
    e.preventDefault();
    if (text.trim()) note.mutate(text.trim(), { onSuccess: () => setText("") });
  }
  const tx = detail.data;
  if (detail.error) return <ErrorState error={detail.error} />;
  if (!tx) return <Skeleton height={220} />;
  const failure = open.error ?? update.error ?? note.error;

  return (
    <div className={columns ? "grid gap-10 xl:grid-cols-[1.15fr_1fr]" : "space-y-8"}>
      <div className="min-w-0 space-y-6">
        <div>
          <p className="numeral text-6xl" style={{ color: tx.is_fraud ? "var(--red)" : "var(--text)" }}>{pct(tx.score)}</p>
          <p className="mt-2 text-sm"><b className="font-mono">{tx.id}</b> · {money(tx.amount)}
            {can("predict") && <Link className="ml-3 font-semibold text-cyan" to={`/studio?tx=${tx.id}`}>{t("case.studio")}</Link>}</p>
        </div>
        <dl className="grid grid-cols-3 border-y border-line py-3 text-sm">
          <div><dt className="muted text-xs">{t("case.model", { threshold: threshold ?? "" })}</dt><dd className="font-bold">{tx.is_fraud ? t("case.alert") : t("case.noalert")}</dd></div>
          <div><dt className="muted text-xs">{t("case.analyst")}</dt><dd className="font-bold">{alert ? t(`status.${alert.status}`) : t("case.nocase")}</dd></div>
          <div><dt className="muted text-xs">{t("case.label")}</dt><dd className="font-bold">{tx.label ? t("case.fraud") : t("case.legit")}</dd></div>
        </dl>
        {explanation.error ? <ErrorState error={explanation.error} /> : explanation.data ? <ShapWaterfall data={explanation.data} /> : <Skeleton height={140} />}
      </div>

      <div className="min-w-0 space-y-5">
        <h3 className="font-bold">{t("case.human")}</h3>
        {!alert ? (
          <div>
            <p className="muted text-sm">{t("case.none")}</p>
            {can("alerts:create") && <button className="btn btn-primary mt-3" onClick={() => open.mutate()} disabled={open.isPending}>{t("case.open")}</button>}
          </div>
        ) : (<>
          <Steps status={alert.status} />
          {alert.status === "resolved" && <p className="text-sm font-semibold">{t("case.resolved.as", { resolution: t(`resolution.${alert.resolution}`) })} <span className="muted font-normal">{alert.reason}</span></p>}
          {alert.assignee && <p className="muted text-sm">{t("case.analyst")} : <b className="text-text">{alert.assignee}</b></p>}
          {!canWork && !canClaim && <p className="muted text-xs">{t("case.locked")}</p>}

          {(canClaim || (canWork && can("alerts:assign"))) && (
            <form className="flex items-end gap-2" onSubmit={(e) => { e.preventDefault(); if (assignee) update.mutate({ assignee }); }}>
              <label className="block flex-1 text-xs muted">{t("case.assign")}
                <select className="field mt-1" value={assignee} onChange={(e) => setAssignee(e.target.value)}>
                  <option value="">{t("case.assign.none")}</option>
                  {(assignees.data ?? []).filter((n) => can("alerts:assign") || n === user?.username).map((n) => <option key={n} value={n}>{n}</option>)}
                </select>
              </label>
              <button className="btn" disabled={!assignee || assignee === alert.assignee}>{t("case.assign.btn")}</button>
            </form>
          )}
          {canClaim && <button className="btn btn-primary" onClick={() => update.mutate({ assignee: user!.username })}>{t("case.take")}</button>}

          {canWork && alert.assignee && (
            <div className="flex flex-wrap gap-2">
              {NEXT[alert.status].filter((s) => s !== "resolved" && s !== "assigned").map((s) => (
                <button key={s} className="btn" onClick={() => update.mutate({ status: s })} disabled={update.isPending}>
                  {alert.status === "resolved" ? t("case.reopen") : t("case.to", { status: t(`status.${s}`) })}
                </button>
              ))}
            </div>
          )}
          {canWork && alert.assignee && NEXT[alert.status].includes("resolved") && (
            <form className="space-y-2 border-t border-line pt-4" onSubmit={(e) => { e.preventDefault(); update.mutate({ status: "resolved", resolution, reason: reason.trim() }); }}>
              <h4 className="text-sm font-bold">{t("case.resolve")}</h4>
              <label className="block text-xs muted">{t("case.resolution")}
                <select className="field mt-1" value={resolution} onChange={(e) => setResolution(e.target.value as Resolution)}>
                  <option value="confirmed_fraud">{t("resolution.confirmed_fraud")}</option>
                  <option value="false_positive">{t("resolution.false_positive")}</option>
                </select>
              </label>
              <input className="field" aria-label={t("case.reason")} placeholder={t("case.reason.ph")} maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} />
              <button className="btn btn-primary" disabled={reason.trim().length < 3 || update.isPending}>{t("case.resolve.confirm")}</button>
            </form>
          )}

          <h3 className="pt-2 font-bold">{t("case.log")}</h3>
          <ol className="relative ml-1 border-l border-line">
            {alert.events.map((ev, i) => (
              <motion.li key={i} initial={{ opacity: 0, x: 8 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.05 }} className="relative pb-4 pl-5 text-sm">
                <span className="absolute -left-[4.5px] top-1.5 h-2 w-2 rounded-full" style={{ background: ev.kind === "note" ? "var(--violet)" : "var(--cyan)" }} />
                <p>{ev.kind === "note" ? t("case.note.prefix", { text: ev.text }) : ev.text}</p>
                <p className="muted font-mono text-[11px]">{dateTime(ev.created_at)} · {t("case.by", { actor: ev.actor })}</p>
              </motion.li>
            ))}
          </ol>
          {canWork && (
            <form className="flex items-end gap-2" onSubmit={addNote}>
              <input className="field" placeholder={t("case.note")} aria-label={t("case.note")} maxLength={1000} value={text} onChange={(e) => setText(e.target.value)} />
              <button className="btn" disabled={!text.trim()}>{t("case.note.add")}</button>
            </form>
          )}
        </>)}
        {failure && <ErrorState error={failure} />}
      </div>
    </div>
  );
}

/** Le même dossier en tiroir, pour enquêter sans quitter l'écran courant. */
export function CaseDrawer({ txId, onClose }: { txId: string; onClose: () => void }) {
  const t = useT();
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  // Portail : la page animée (filtre CSS) piégerait sinon un élément « fixed ».
  return createPortal(
    <>
      <motion.button aria-label={t("inv.close")} tabIndex={-1} className="fixed inset-0 z-30 bg-black/50"
        initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onClick={onClose} />
      <motion.aside role="dialog" aria-label={txId} initial={{ x: "105%" }} animate={{ x: 0 }} exit={{ x: "105%" }}
        transition={{ type: "spring", damping: 30, stiffness: 260 }} className="sheet fixed inset-y-2 right-2 z-40 w-[calc(100%-1rem)] max-w-lg overflow-auto p-6">
        <button className="btn btn-icon absolute right-4 top-4" aria-label={t("ui.close")} onClick={onClose}><X size={16} /></button>
        <CaseFile txId={txId} />
      </motion.aside>
    </>,
    document.body,
  );
}
