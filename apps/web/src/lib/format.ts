import type { AlertStatus, RiskLevel } from "../types";

/** Langue courante des nombres (fixée par le fournisseur i18n). */
let locale = "en";
export const setFormatLocale = (value: string) => { locale = value; };
export const currentLocale = () => locale;

/** Montant du jeu de données : la devise n'y est pas documentée, donc aucun symbole monétaire n'est inventé. */
export const money = (v: number) => new Intl.NumberFormat(locale, { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(v);
export const int = (v: number) => new Intl.NumberFormat(locale).format(Math.round(v));
export const pct = (v: number, digits = 1) =>
  new Intl.NumberFormat(locale, { style: "percent", minimumFractionDigits: digits, maximumFractionDigits: digits }).format(v);
export const dateTime = (iso: string) => new Intl.DateTimeFormat(locale, { dateStyle: "short", timeStyle: "medium" }).format(new Date(iso));

/** Temps écoulé depuis le début de la capture du dataset (pas une date réelle). */
export function elapsed(seconds: number): string {
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  const s = Math.floor(seconds % 60);
  return `T+${h}h${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

export const riskColor: Record<RiskLevel, string> = {
  low: "var(--green)", medium: "var(--amber)", high: "var(--red)", critical: "var(--red)",
};
export const riskLabel: Record<RiskLevel, string> = {
  low: "Faible", medium: "Modéré", high: "Élevé", critical: "Critique",
};
export const STATUS_ORDER: AlertStatus[] = ["new", "assigned", "under_review", "escalated", "resolved"];
