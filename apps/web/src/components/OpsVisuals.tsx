import { AnimatePresence, motion } from "motion/react";
import { money, pct } from "../lib/format";
import type { LiveTransaction } from "../types";
import { useT } from "../i18n";

const R = 190;
/** Échelle comprimée (score puissance 0,3) : les très petits scores restent distincts. */
const radius = (score: number) => 18 + Math.pow(score, 0.3) * (R - 18);
const SWEEP = 120; // nombre de transactions par tour de radar

export function RiskRadar({ items, threshold, onSelect }: { items: LiveTransaction[]; threshold: number; onSelect: (id: string) => void }) {
  const t = useT();
  const visible = items.slice(-SWEEP);
  const lastAlert = [...visible].reverse().find((x) => x.is_fraud);
  const at = (tx: LiveTransaction) => {
    const angle = ((tx.index % SWEEP) / SWEEP) * 2 * Math.PI - Math.PI / 2;
    return { x: Math.cos(angle) * radius(tx.score), y: Math.sin(angle) * radius(tx.score) };
  };
  const head = visible.length ? ((visible[visible.length - 1].index % SWEEP) / SWEEP) * 360 - 90 : -90;
  return (
    <svg viewBox="-215 -215 430 430" className="mx-auto w-full max-w-[560px]" role="img"
      aria-label={t("command.radar.aria", { count: visible.length, frauds: visible.filter((x) => x.is_fraud).length })}>
      {[0.01, 0.1, 1].map((s) => (
        <g key={s}>
          <circle r={radius(s)} fill="none" stroke="var(--line)" />
          <text y={-radius(s) - 4} textAnchor="middle" fontSize="9" fill="var(--muted)">{pct(s, 0)}</text>
        </g>
      ))}
      <circle r={radius(threshold)} fill="none" stroke="var(--red)" strokeDasharray="3 5" strokeWidth="1.2" />
      <text x={radius(threshold) + 4} y="-4" fontSize="9" fill="var(--red)">{t("command.threshold", { threshold })}</text>
      <motion.g animate={{ rotate: head }} transition={{ ease: "linear", duration: 0.3 }}>
        <rect x="-0.5" y="-0.5" width="1" height="1" fill="none" />
        <line x2={R} stroke="var(--cyan)" opacity="0.7" />
        <path d={`M0,0 L${R * Math.cos(-0.5)},${R * Math.sin(-0.5)} A${R},${R} 0 0 1 ${R},0 Z`} fill="var(--cyan)" opacity="0.07" />
      </motion.g>
      <AnimatePresence>
        {lastAlert && (
          <motion.circle key={lastAlert.id} cx={at(lastAlert).x} cy={at(lastAlert).y} fill="none" stroke="var(--red)"
            initial={{ r: 4, opacity: 1 }} animate={{ r: 48, opacity: 0 }} transition={{ duration: 1.2, repeat: 1 }} />
        )}
      </AnimatePresence>
      {visible.map((tx, i) => {
        const p = at(tx);
        return (
          <motion.circle key={tx.id} cx={p.x} cy={p.y} role="button" tabIndex={tx.is_fraud ? 0 : -1} aria-label={t("command.point.aria", { id: tx.id, score: pct(tx.score) })}
            initial={{ r: 0 }} animate={{ r: tx.is_fraud ? 6 : 3 }} fill={tx.is_fraud ? "var(--red)" : "var(--cyan)"}
            opacity={tx.is_fraud ? 1 : 0.2 + 0.7 * (i / visible.length)} className="cursor-pointer"
            onClick={() => onSelect(tx.id)} onKeyDown={(e) => e.key === "Enter" && onSelect(tx.id)}>
            <title>{t("command.point.title", { id: tx.id, amount: money(tx.amount), score: pct(tx.score) })}</title>
          </motion.circle>
        );
      })}
    </svg>
  );
}

/** Flux : chaque transaction traverse le modèle ; au-dessus du seuil elle est déviée. */
export function FlowGate({ items, onSelect }: { items: LiveTransaction[]; onSelect: (id: string) => void }) {
  const t = useT();
  const recent = items.slice(-16);
  return (
    <svg viewBox="0 0 1000 190" className="w-full" role="img" aria-label={t("command.flow.aria")}>
      <line x1="0" y1="128" x2="1000" y2="128" stroke="var(--line)" />
      <path d="M520,128 C610,128 610,42 700,42 H1000" fill="none" stroke="var(--red)" opacity="0.45" />
      <rect x="470" y="16" width="50" height="160" rx="25" fill="color-mix(in srgb, var(--violet) 18%, transparent)" stroke="var(--violet)" />
      <text x="495" y="188" textAnchor="middle" fontSize="12" fill="var(--muted)">{t("command.flow.trees")}</text>
      <text x="1000" y="28" textAnchor="end" fontSize="12" fill="var(--red)">{t("command.flow.above")}</text>
      <text x="1000" y="150" textAnchor="end" fontSize="12" fill="var(--muted)">{t("command.flow.below")}</text>
      <text x="0" y="150" fontSize="12" fill="var(--muted)">{t("command.flow.in")}</text>
      {recent.map((tx, i) => {
        const age = recent.length - 1 - i;                    // 0 = la plus récente
        const x = age === 0 ? 90 : age === 1 ? 270 : 570 + (age - 2) * 31;
        const y = tx.is_fraud && age >= 2 ? 42 : 128;
        const size = 4 + Math.min(9, Math.log10(tx.amount + 1) * 3);
        return (
          <motion.circle key={tx.id} role="button" aria-label={t("command.flow.dot", { id: tx.id, amount: money(tx.amount) })} className="cursor-pointer" onClick={() => onSelect(tx.id)}
            initial={{ cx: 0, cy: 128, r: 0 }} animate={{ cx: x, cy: y, r: size }} transition={{ duration: 0.45 }}
            fill={age < 2 ? "var(--muted)" : tx.is_fraud ? "var(--red)" : "var(--cyan)"}>
            <title>{t("command.point.title", { id: tx.id, amount: money(tx.amount), score: pct(tx.score) })}</title>
          </motion.circle>
        );
      })}
    </svg>
  );
}
