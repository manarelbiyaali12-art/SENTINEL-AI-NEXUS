import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useAuth } from "../auth/AuthContext";
import { Table } from "../components/Insights";
import { ErrorState, Figure, PageHeader, Skeleton } from "../components/ui";
import { useT } from "../i18n";
import { dateTime } from "../lib/format";
import { api } from "../services/api";
import type { Role } from "../types";

const ROLES: Role[] = ["viewer", "fraud_analyst", "senior_analyst", "risk_manager", "auditor", "administrator", "security_officer", "ml_engineer", "student", "demo_guest"];
type Tab = "overview" | "users" | "sessions" | "audit" | "matrix";

function Overview() {
  const t = useT();
  const { data: s, error } = useQuery({ queryKey: ["security"], queryFn: api.security });
  if (error) return <ErrorState error={error} />;
  if (!s) return <Skeleton height={240} />;
  return (
    <div className="grid gap-10 lg:grid-cols-2">
      <section className="region space-y-2 text-sm">
        <p>{t("gov.demo")} : <b>{s.demo_login_enabled ? t("gov.demo.on") : t("gov.demo.off")}</b></p>
        <p className="muted text-xs">{t("gov.users.count", { n: s.users, s: s.active_sessions })}</p>
        <details className="security-fold"><summary>{({"Environnement":"Paramètres de sécurité","Entorno":"Configuración de seguridad"} as Record<string,string>)[t("gov.env")] || "Security settings"}</summary>
        <p><span className="muted">{t("gov.env")} :</span> <b>{s.environment}</b> · <span className="muted">{t("gov.version")} :</span> <b>{s.api_version}</b></p>
        <p><span className="muted">{t("gov.hash")} :</span> <b>{s.password_hash}</b></p>
        <p>{t("gov.session", { minutes: s.session_minutes })}</p>
        <p>{t("gov.lockout", { n: s.lockout.after_failures, m: s.lockout.minutes })}</p>
        <p>{t("gov.rate", { n: s.rate_limit_per_minute })}</p>
        <p className="muted text-xs">{t("gov.retention")} : {s.retention_policy}</p>
        </details>
      </section>
      <section className="region">
        <h2 className="mb-4 font-bold">{t("gov.24h")}</h2>
        <div className="grid grid-cols-2 gap-6">
          <Figure size="text-3xl" label={t("gov.login.ok")} color="var(--green)" value={s.last_24h.login_success} />
          <Figure size="text-3xl" label={t("gov.login.fail")} color="var(--amber)" value={s.last_24h.login_failure} />
          <Figure size="text-3xl" label={t("gov.login.locked")} value={s.last_24h.login_locked} />
          <Figure size="text-3xl" label={t("gov.denied")} color="var(--red)" value={s.last_24h.access_denied} />
        </div>
      </section>
    </div>
  );
}

function Users() {
  const t = useT();
  const { can, user: me } = useAuth();
  const client = useQueryClient();
  const { data, error } = useQuery({ queryKey: ["admin-users"], queryFn: api.users, enabled: can("users:manage") });
  const patch = useMutation({ mutationFn: (v: { id: number; role?: Role; active?: boolean }) => api.patchUser(v.id, { role: v.role, active: v.active }),
    onSuccess: () => client.invalidateQueries({ queryKey: ["admin-users"] }) });
  if (!can("users:manage")) return <p className="muted text-sm">{t("ui.forbidden")}</p>;
  if (error) return <ErrorState error={error} />;
  if (!data) return <Skeleton height={240} />;
  return (
    <>
      <Table head={[t("gov.user"), t("gov.role"), t("gov.active"), t("gov.mfa"), t("gov.locked")]}
        rows={data.map((u) => [<b key="u">{u.username}</b>,
          <select key="r" className="field !py-1" aria-label={t("gov.change.role", { user: u.username })} value={u.role} disabled={u.username === me?.username}
            onChange={(e) => patch.mutate({ id: u.id, role: e.target.value as Role })}>{ROLES.map((r) => <option key={r} value={r}>{t(`role.${r}`)}</option>)}</select>,
          <input key="a" type="checkbox" aria-label={t("gov.toggle", { user: u.username })} checked={u.active} disabled={u.username === me?.username}
            onChange={(e) => patch.mutate({ id: u.id, active: e.target.checked })} />,
          u.mfa_enabled ? t("gov.yes") : t("gov.no"), u.locked ? t("gov.yes") : t("gov.no")])} />
      {patch.error && <ErrorState error={patch.error} />}
    </>
  );
}

function Sessions() {
  const t = useT();
  const { data, error } = useQuery({ queryKey: ["sessions"], queryFn: api.sessions });
  if (error) return <ErrorState error={error} />;
  if (!data) return <Skeleton height={240} />;
  return <Table head={[t("gov.sess.user"), t("gov.sess.created"), t("gov.sess.expires"), t("gov.sess.ip"), t("gov.sess.state")]}
    rows={data.map((s) => [s.user, dateTime(s.created_at), dateTime(s.expires_at), s.ip, s.state])} />;
}

function Audit() {
  const t = useT();
  const [action, setAction] = useState("");
  const [outcome, setOutcome] = useState("");
  const [offset, setOffset] = useState(0);
  const params = new URLSearchParams({ limit: "20", offset: String(offset), ...(action ? { action } : {}), ...(outcome ? { outcome } : {}) });
  const { data, error } = useQuery({ queryKey: ["audit", action, outcome, offset], queryFn: () => api.audit(params) });
  const verify = useMutation({ mutationFn: api.auditVerify });
  return (
    <>
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <input className="field max-w-xs" aria-label={t("gov.audit.filter.action")} placeholder={t("gov.audit.filter.action")} maxLength={60} value={action} onChange={(e) => { setAction(e.target.value); setOffset(0); }} />
        <select className="field max-w-xs" aria-label={t("gov.audit.outcome")} value={outcome} onChange={(e) => { setOutcome(e.target.value); setOffset(0); }}>
          <option value="">{t("gov.audit.filter.outcome")}</option>{["success", "failure", "denied", "locked"].map((o) => <option key={o} value={o}>{o}</option>)}
        </select>
        <button className="btn" onClick={() => verify.mutate()}>{t("gov.audit.verify")}</button>
        {verify.data && <span role="status" className="text-sm font-semibold" style={{ color: verify.data.valid ? "var(--green)" : "var(--red)" }}>
          {verify.data.valid ? t("gov.audit.valid", { n: verify.data.checked }) : t("gov.audit.broken", { id: verify.data.broken_at ?? 0 })}</span>}
        {data && <span className="muted ml-auto text-xs">{t("gov.audit.total", { n: data.total })}</span>}
      </div>
      {error && <ErrorState error={error} />}
      {!data ? <Skeleton height={240} /> : (<>
        <Table head={[t("gov.audit.when"), t("gov.audit.actor"), t("gov.audit.action"), t("gov.audit.resource"), t("gov.audit.outcome"), t("gov.audit.cid")]}
          rows={data.items.map((i) => [dateTime(i.ts), `${i.actor}${i.role ? ` (${i.role})` : ""}`, <span key="a" className="font-mono text-xs">{i.action}</span>, <span key="r" className="font-mono text-xs">{i.resource}</span>,
            <span key="o" style={{ color: i.outcome === "success" ? "var(--green)" : "var(--red)" }}>{i.outcome}</span>, <span key="c" className="font-mono text-[11px] muted">{i.correlation_id.slice(0, 8)}</span>])} />
        <div className="mt-3 flex items-center justify-between text-xs">
          <button className="btn" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - 20))}>{t("ui.previous")}</button>
          <button className="btn" disabled={offset + 20 >= data.total} onClick={() => setOffset(offset + 20)}>{t("ui.next")}</button>
        </div>
      </>)}
    </>
  );
}

function Matrix() {
  const t = useT();
  const { data: s, error } = useQuery({ queryKey: ["security"], queryFn: api.security });
  if (error) return <ErrorState error={error} />;
  if (!s) return <Skeleton height={240} />;
  const all = [...new Set(Object.values(s.permissions).flat())].sort();
  return (
    <>
      <p className="muted mb-3 text-xs">{t("gov.matrix.note")}</p>
      <Table head={[t("gov.perm"), ...ROLES.map((r) => t(`role.${r}`))]}
        rows={all.map((p) => [<span key="p" className="font-mono text-xs">{p}</span>, ...ROLES.map((r) => (s.permissions[r].includes(p) ? <span key={r} className="text-green" aria-label={t("gov.yes")}>●</span> : <span key={r} className="muted" aria-label={t("gov.no")}>–</span>))])} />
    </>
  );
}

export default function Governance() {
  const t = useT();
  const { can } = useAuth();
  const [tab, setTab] = useState<Tab>("overview");
  const tabs: Tab[] = ["overview", "users", "sessions", "audit", "matrix"];
  return (
    <>
      <PageHeader title={t("gov.title")}>{t("gov.intro")}</PageHeader>
      <div role="tablist" className="mb-8 flex flex-wrap gap-2">
        {tabs.filter((k) => k !== "users" || can("users:manage")).map((k) => (
          <button key={k} role="tab" aria-selected={tab === k} className={`btn ${tab === k ? "btn-active" : ""}`} onClick={() => setTab(k)}>{t(`gov.tab.${k}`)}</button>
        ))}
      </div>
      {tab === "overview" && <Overview />}{tab === "users" && <Users />}{tab === "sessions" && <Sessions />}{tab === "audit" && <Audit />}{tab === "matrix" && <Matrix />}
    </>
  );
}
