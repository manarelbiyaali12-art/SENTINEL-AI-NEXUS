import { useState, type FormEvent } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { LanguageSwitch } from "../components/LanguageSwitch";
import { Logo } from "../components/Logo";
import { useT } from "../i18n";
import { ApiError } from "../services/api";

export default function Login() {
  const t = useT();
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const from = (useLocation().state as { from?: string } | null)?.from ?? "/command";
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [totp, setTotp] = useState("");
  const [needTotp, setNeedTotp] = useState(true);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  if (user) return <Navigate to={from} replace />;

  function explain(e: unknown) {
    const status = e instanceof ApiError ? e.status : 0;
    setError(status === 423 ? t("auth.err.locked") : status === 429 ? t("auth.err.rate") : needTotp ? t("auth.err.mfa") : t("auth.err.invalid"));
    if (status === 401) setNeedTotp(true); // le serveur ne dit pas si la MFA existe : on propose le champ après un premier refus
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true); setError("");
    try { await login(username.trim(), password, totp || undefined); navigate(from, { replace: true }); }
    catch (err) { explain(err); }
    finally { setBusy(false); }
  }

  return (
    <main className="grid min-h-screen lg:grid-cols-[1.1fr_1fr]">
      <section className="stage-surface relative hidden flex-col justify-between overflow-hidden p-12 lg:flex" aria-hidden>
        <Logo word />
        <div>
          <p className="display max-w-md text-5xl">{t("app.tagline")}</p>
        </div>
        <div style={{ height: "1rem" }} />
      </section>
      <section className="flex flex-col justify-center px-6 py-12 md:px-16">
        <div className="mx-auto w-full max-w-md">
          <div className="mb-10 flex items-center justify-between">
            <Link to="/" className="text-sm font-semibold text-cyan">{t("auth.back")}</Link>
            <LanguageSwitch />
          </div>
          <h1 className="display text-4xl">{t("auth.title")}</h1>
          <p className="muted mt-2 text-sm">{t("auth.subtitle")}</p>
          <form className="mt-8 space-y-4" onSubmit={submit} noValidate>
            <label className="block text-sm font-semibold">{t("auth.username")}
              <input className="field mt-1" autoComplete="username" required maxLength={60} value={username} onChange={(e) => setUsername(e.target.value)} />
            </label>
            <label className="block text-sm font-semibold">{t("auth.password")}
              <input className="field mt-1" type="password" autoComplete="current-password" required maxLength={200} value={password} onChange={(e) => setPassword(e.target.value)} />
            </label>
            {needTotp && (
              <label className="block text-sm font-semibold">{t("auth.totp")}
                <input className="field mt-1" inputMode="numeric" pattern="\d{6}" maxLength={6} autoComplete="one-time-code" value={totp} onChange={(e) => setTotp(e.target.value)} />
              </label>
            )}
            {error && <p role="alert" className="text-sm font-semibold text-red">{error}</p>}
            <button className="btn btn-primary w-full !py-3" disabled={busy || !username || !password}>{busy ? t("auth.submitting") : t("auth.submit")}</button>
          </form>

        </div>
      </section>
    </main>
  );
}
