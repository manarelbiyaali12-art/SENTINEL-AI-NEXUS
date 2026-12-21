import type {
  Alert, AlertStatus, Resolution, Role, Explanation, Features, Prediction, Report, Scenario, ShapSummary,
  ThresholdAnalysis, Transaction, TransactionDetail, TreeData, Votes,
} from "../types";

export const API = "/api/v1";
let csrf = "";
export const setCsrf = (token: string) => { csrf = token; };

/** Erreur HTTP typée : l'interface distingue « non connecté » (401), « interdit » (403) et le reste. */
export class ApiError extends Error {
  constructor(public status: number, public detail: string) { super(`${status} — ${detail}`); }
}

/** Appel HTTP typé ; une réponse en erreur devient une exception lisible. */
async function request<T>(url: string, init: RequestInit = {}): Promise<T> {
  const method = (init.method ?? "GET").toUpperCase();
  const headers = new Headers(init.headers);
  if (method !== "GET" && csrf) headers.set("X-CSRF-Token", csrf);
  const response = await fetch(`${API}${url}`, { ...init, headers, credentials: "same-origin" });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const detail = typeof body?.detail === "string" ? body.detail : "Request refused by the API.";
    if (response.status === 401 && !url.startsWith("/auth/")) window.dispatchEvent(new Event("sentinel:unauthorized"));
    throw new ApiError(response.status, detail);
  }
  return (response.status === 204 ? undefined : await response.json()) as T;
}

const json = (method: string, body: unknown): RequestInit => ({
  method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
});

// Réponses des routes d'analyse : lues depuis des artefacts JSON, typées au plus juste.
export type Json = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any

export interface SessionUser { username: string; role: Role; permissions: string[]; mfa_enabled: boolean; demo: boolean }
export interface Session { user: SessionUser; csrf: string }
export interface AuditItem { id: number; ts: string; actor: string; role: string; action: string; resource: string; outcome: string; correlation_id: string }
export interface AdminUser { id: number; username: string; role: Role; active: boolean; demo: boolean; mfa_enabled: boolean; locked: boolean; created_at: string }
export interface SecurityOverview {
  environment: string; api_version: string; session_minutes: number; password_hash: string; min_password_length: number;
  lockout: { after_failures: number; minutes: number }; rate_limit_per_minute: number; demo_login_enabled: boolean; retention_policy: string;
  last_24h: { login_success: number; login_failure: number; login_locked: number; access_denied: number };
  users: number; active_sessions: number; permissions: Record<string, string[]>;
}

export const api = {
  health: () => request<{ status: string; model_version: string; n_trees: number; threshold: number }>("/ready"),
  login: (username: string, password: string, totp?: string) =>
    request<Session>("/auth/login", json("POST", { username, password, ...(totp ? { totp } : {}) })),
  demoLogin: (role: Role) => request<Session>("/auth/demo", json("POST", { role })),
  logout: () => request<{ ok: boolean }>("/auth/logout", { method: "POST" }),
  me: () => request<Session>("/auth/me"),
  users: () => request<AdminUser[]>("/admin/users"),
  patchUser: (id: number, body: { role?: Role; active?: boolean }) => request<{ id: number }>(`/admin/users/${id}`, json("PATCH", body)),
  audit: (params: URLSearchParams) => request<{ total: number; items: AuditItem[] }>(`/admin/audit?${params}`),
  auditVerify: () => request<{ valid: boolean; checked: number; broken_at: number | null }>("/admin/audit/verify"),
  security: () => request<SecurityOverview>("/admin/security"),
  sessions: () => request<Json[]>("/admin/sessions"),
  executive: () => request<Json>("/executive"),
  monitoring: () => request<Json>("/monitoring"),
  dataProfile: () => request<Json>("/data/profile"),
  science: () => request<Json>("/science"),
  neural: () => request<Json>("/neural"),
  metrics: () => request<Report>("/metrics"),
  transactions: () => request<Transaction[]>("/transactions"),
  transaction: (id: string) => request<TransactionDetail>(`/transactions/${id}`),
  scenarios: () => request<Scenario[]>("/scenarios"),
  predict: (features: Features) => request<Prediction>("/predict", json("POST", features)),
  batch: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<{ count: number; alerts: number; scores: number[] }>("/predict/batch", { method: "POST", body: form });
  },
  explain: (features: Features) => request<Explanation>("/explain", json("POST", features)),
  explainTransaction: (id: string) => request<Explanation>(`/explain/transaction/${encodeURIComponent(id)}`),
  shapSummary: () => request<ShapSummary>("/explain/summary"),
  tree: (index: number, txId: string, depth: number) =>
    request<TreeData>(`/forest/${index}?tx_id=${txId}&depth=${depth}`),
  votes: (txId: string) => request<Votes>(`/votes/${txId}`),
  postVotes: (features: Features) => request<Votes>("/votes", json("POST", features)),
  openCase: (transactionId: string) => request<Alert>("/alerts", json("POST", { transaction_id: transactionId })),
  threshold: (value: number, costFp: number, costFn: number) =>
    request<ThresholdAnalysis>(`/threshold?value=${value}&cost_fp=${costFp}&cost_fn=${costFn}`),
  alerts: () => request<Alert[]>("/alerts"),
  assignees: () => request<string[]>("/alerts/assignees"),
  updateAlert: (id: number, body: { status?: AlertStatus; assignee?: string; resolution?: Resolution; reason?: string }) =>
    request<Alert>(`/alerts/${id}`, json("PATCH", body)),
  addNote: (id: number, text: string) => request<Alert>(`/alerts/${id}/notes`, json("POST", { text })),
  resetAlerts: () => request<void>("/alerts", { method: "DELETE" }),
};
