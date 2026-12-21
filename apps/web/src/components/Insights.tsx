import type { ReactNode } from "react";
import { useT } from "../i18n";

/** Indique d'où vient un chiffre : jeu historique, simulation ou mesure du système. */
export function Source({ kind }: { kind: "historical" | "simulation" | "live" }) {
  const t = useT();
  const color = kind === "live" ? "var(--green)" : kind === "simulation" ? "var(--amber)" : "var(--cyan)";
  return <span className="inline-flex items-center gap-1.5 text-[11px] font-semibold muted"><span className="h-1.5 w-1.5 rounded-full" style={{ background: color }} />{t(`source.${kind}`)}</span>;
}

export function Table({ head, rows }: { head: string[]; rows: ReactNode[][] }) {
  return (
    <div className="overflow-x-auto">
      <table className="table w-full text-sm">
        <thead><tr>{head.map((h) => <th key={h} className="px-2 py-2 text-left text-xs font-semibold muted">{h}</th>)}</tr></thead>
        <tbody>{rows.map((r, i) => <tr key={i} className="border-t border-line">{r.map((c, j) => <td key={j} className="px-2 py-2 align-top">{c}</td>)}</tr>)}</tbody>
      </table>
    </div>
  );
}
