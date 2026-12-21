import { useQuery } from "@tanstack/react-query";
import { Bell, LogOut, Menu, Moon, PanelLeft, Presentation, Search, Sun, X } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { Suspense, useEffect, useState } from "react";
import { Link, NavLink, Navigate, useLocation, useNavigate, useOutlet } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { LanguageSwitch } from "../components/LanguageSwitch";
import { useT } from "../i18n";
import { CommandPalette } from "../components/CommandPalette";
import { Logo } from "../components/Logo";
import { PresentationBar } from "../components/PresentationBar";
import { ErrorBoundary, Skeleton } from "../components/ui";
import { money, pct } from "../lib/format";
import { api } from "../services/api";
import { StreamProvider, useStream } from "../stores/stream";
import { NAV } from "./navigation";

/** Lecture/écriture protégée : le stockage peut être bloqué par le navigateur. */
function usePreference(key: string, initial: string) {
  const [value, setValue] = useState(() => { try { return localStorage.getItem(key) ?? initial; } catch { return initial; } });
  useEffect(() => { try { localStorage.setItem(key, value); } catch { /* préférence non persistée */ } }, [key, value]);
  return [value, setValue] as const;
}

function Toast() {
  const t = useT();
  const { toast, dismissToast } = useStream();
  const { can } = useAuth();
  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(dismissToast, 4000);
    return () => clearTimeout(timer);
  }, [toast, dismissToast]);
  return (
    <AnimatePresence>
      {toast && (
        <motion.div key={toast.id} role="status" initial={{ opacity: 0, x: 40 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0 }}
          className="sheet fixed right-4 top-20 z-40 w-72 !border-red p-4 text-sm">
          <p className="font-bold text-red">{t("toast.alert", { id: toast.id })}</p>
          <p className="text-muted">{money(toast.amount)} · {t("toast.score")} {pct(toast.score)}</p>
          {(toast.alert_id || can("predict")) && <Link className="mt-1 inline-block font-semibold text-cyan" to={toast.alert_id ? `/investigation?alert=${toast.alert_id}` : `/studio?tx=${toast.id}`} onClick={dismissToast}>{t("toast.explain")}</Link>}
        </motion.div>
      )}
    </AnimatePresence>
  );
}

/** Refuse l'affichage d'une page dont la permission manque (le serveur applique de toute façon la règle). */
function PermissionGuard({ children }: { children: React.ReactNode }) {
  const { can } = useAuth();
  const { pathname } = useLocation();
  const required = NAV.find((n) => pathname.startsWith(n.to));
  return required && !can(required.perm) ? <Navigate to="/command" replace /> : <>{children}</>;
}

function Shell() {
  const t = useT();
  const { user, logout, can } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const outlet = useOutlet();
  const { status } = useStream();
  const health = useQuery({ queryKey: ["health"], queryFn: api.health });
  const alerts = useQuery({ queryKey: ["alerts"], queryFn: api.alerts });
  const [theme, setTheme] = usePreference("sentinel-theme", "dark");
  const [collapsed, setCollapsed] = usePreference("sentinel-nav", "rail");
  const [mobileOpen, setMobileOpen] = useState(false);
  const [palette, setPalette] = useState(false);
  const [presenting, setPresenting] = useState(false);
  const [bell, setBell] = useState(false);
  const pending = (alerts.data ?? []).filter((a) => a.status === "new");
  const visible = NAV.filter((n) => can(n.perm));

  useEffect(() => { document.documentElement.dataset.theme = theme; }, [theme]);
  useEffect(() => { setMobileOpen(false); setBell(false); }, [location.pathname]);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setPalette((v) => !v); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const wide = collapsed === "open";
  return (
    <div className="min-h-screen lg:flex">
      <aside className={`${mobileOpen ? "block" : "hidden"} fixed inset-y-0 left-0 z-30 w-64 shrink-0 overflow-y-auto border-r border-line bg-bg p-3 lg:sticky lg:top-0 lg:block lg:h-screen ${wide ? "lg:w-60" : "lg:w-[84px]"} transition-[width]`}>
        <Link to="/" className="flex h-12 items-center justify-center" aria-label={t("ui.home")}><Logo word={wide} /></Link>
        <nav className="mt-5 space-y-1">
          {visible.map(({ to, key, icon: Icon }) => { const label = t(`nav.${key}`); const short = t(`nav.${key}.short`); return (
            <NavLink key={to} to={to} title={label} aria-label={label}
              className={({ isActive }) => `relative flex items-center gap-3 rounded-2xl px-3 py-2.5 text-[13px] font-semibold ${wide ? "" : "lg:flex-col lg:gap-1 lg:px-0"} ${isActive ? "text-text" : "muted hover:text-text"}`}>
              {({ isActive }) => (<>
                {isActive && <motion.span layoutId="nav-active" className="absolute inset-0 rounded-2xl bg-surface" />}
                <Icon size={18} strokeWidth={1.7} className={`relative shrink-0 ${isActive ? "text-cyan" : ""}`} />
                <span className={`relative ${wide ? "" : "lg:hidden"}`}>{label}</span>
                {!wide && <span className="relative hidden text-[10px] lg:block">{short}</span>}
              </>)}
            </NavLink>
          ); })}
        </nav>
      </aside>

      <div className="min-w-0 flex-1">
        <header className="sticky top-0 z-20 flex h-16 items-center gap-2 bg-bg/85 px-4 backdrop-blur md:px-8">
          <button className="btn btn-icon lg:!hidden" aria-label={t("ui.menu")} onClick={() => setMobileOpen(!mobileOpen)}>{mobileOpen ? <X size={16} /> : <Menu size={16} />}</button>
          <button className="btn btn-icon !hidden lg:!inline-flex" aria-label={t("ui.collapse")} onClick={() => setCollapsed(wide ? "rail" : "open")}><PanelLeft size={16} /></button>
          <button className="btn muted" onClick={() => setPalette(true)} aria-label={t("ui.search")}>
            <Search size={14} /><span className="hidden sm:inline">{t("ui.search")}</span><kbd className="hidden font-mono text-[10px] md:inline">Ctrl K</kbd>
          </button>
          <div className="ml-auto flex items-center gap-2 text-xs">
            <span className="muted mr-3 hidden items-center gap-2 md:flex">
              <span className={`h-1.5 w-1.5 rounded-full ${health.data ? "bg-green" : "bg-red"}`} />
              {health.data ? t("ui.model", { version: health.data.model_version, trees: health.data.n_trees }) : t("ui.model.down")}
              {status === "running" && <span className="text-cyan">{t("ui.stream.live")}</span>}
            </span>
            <button className="btn btn-icon" aria-label={t("ui.present")} title={t("ui.present")}
              onClick={() => { setPresenting(true); void document.documentElement.requestFullscreen?.().catch(() => undefined); }}><Presentation size={16} /></button>
            <LanguageSwitch />
            <button className="btn btn-icon" aria-label={t("ui.theme")} onClick={() => setTheme(theme === "dark" ? "light" : "dark")}>{theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}</button>
            <div className="relative">
              <button className="btn btn-icon" aria-label={t("ui.notifications", { count: pending.length })} onClick={() => setBell(!bell)}>
                <Bell size={16} />{pending.length > 0 && <span className="font-mono text-[11px] text-red">{pending.length}</span>}
              </button>
              {bell && (
                <motion.div initial={{ opacity: 0, y: -6 }} animate={{ opacity: 1, y: 0 }} className="sheet absolute right-0 top-11 w-64 p-2">
                  {pending.slice(0, 5).map((a) => (
                    <Link key={a.id} to={`/investigation?alert=${a.id}`} className="flex justify-between rounded-xl px-3 py-2 hover:bg-surface">
                      <span className="font-mono">{a.transaction_id}</span><span className="text-red">{pct(a.score)}</span>
                    </Link>
                  ))}
                  {!pending.length && <p className="muted p-3">{t("ui.no.pending")}</p>}
                </motion.div>
              )}
            </div>
            {user && (
              <div className="ml-1 hidden items-center gap-2 border-l border-line pl-3 md:flex">
                <span className="text-right leading-tight"><span className="block font-semibold">{user.username}</span><span className="muted text-[11px]">{t(`role.${user.role}`)}</span></span>
                <button className="btn btn-icon" aria-label={t("ui.logout")} title={t("ui.logout")} onClick={async () => { await logout(); navigate("/login"); }}><LogOut size={16} /></button>
              </div>
            )}
          </div>
        </header>

        <main className="mx-auto max-w-[1560px] px-4 pb-28 pt-4 md:px-8">
          <ErrorBoundary key={location.pathname}>
            <AnimatePresence mode="wait" initial={false}>
              <motion.div key={location.pathname} initial={{ opacity: 0, y: 14, filter: "blur(6px)" }} animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
                exit={{ opacity: 0, filter: "blur(4px)" }} transition={{ duration: 0.22 }}>
                <Suspense fallback={<Skeleton height={320} />}><PermissionGuard>{outlet}</PermissionGuard></Suspense>
              </motion.div>
            </AnimatePresence>
          </ErrorBoundary>
        </main>
      </div>

      <Toast />
      {palette && <CommandPalette onClose={() => setPalette(false)} />}
      {presenting && <PresentationBar onClose={() => { setPresenting(false); if (document.fullscreenElement) void document.exitFullscreen(); }} />}
    </div>
  );
}

export default function AppLayout() {
  return <StreamProvider><Shell /></StreamProvider>;
}
