import { motion } from "motion/react";
import { useT } from "../i18n";
import { pct, riskColor } from "../lib/format";
import type { RiskLevel } from "../types";

const R = 80;
const LENGTH = 2 * Math.PI * R * 0.75; // arc de 270 degrés

/** Jauge radiale : arc = score du modèle, trait traversant = seuil de décision. */
export function RiskDial({ score, threshold, level }: { score: number; threshold: number; level: RiskLevel }) {
  const t = useT();
  const polar = (value: number, radius: number) => {
    const angle = ((135 + 270 * value) * Math.PI) / 180;
    return { x: 100 + radius * Math.cos(angle), y: 100 + radius * Math.sin(angle) };
  };
  const arc = { cx: 100, cy: 100, r: R, fill: "none", transform: "rotate(135 100 100)" };
  const mark = polar(threshold, R + 20);
  return (
    <svg viewBox="-14 -6 228 192" className="mx-auto w-full max-w-80" role="img" aria-label={t("studio.dial.aria", { score: pct(score), threshold: pct(threshold, 0) })}>
      {Array.from({ length: 55 }, (_, i) => {
        const v = i / 54, a = polar(v, R - 13), b = polar(v, R - (i % 9 === 0 ? 19 : 16));
        return <line key={i} x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke={v <= score ? riskColor[level] : "var(--line)"} />;
      })}
      <circle {...arc} stroke="var(--line)" strokeWidth="3" strokeDasharray={`${LENGTH} 999`} />
      <motion.circle {...arc} stroke={riskColor[level]} strokeWidth="9" strokeLinecap="round"
        initial={{ strokeDasharray: "0 999" }} animate={{ strokeDasharray: `${Math.max(score * LENGTH, 0.1)} 999` }}
        transition={{ duration: 0.9, ease: [0.2, 0.7, 0.2, 1] }} />
      <line x1={polar(threshold, R - 24).x} y1={polar(threshold, R - 24).y} x2={polar(threshold, R + 14).x} y2={polar(threshold, R + 14).y} stroke="var(--text)" strokeWidth="1.5" />
      <text x={mark.x} y={mark.y} textAnchor="middle" fontSize="9" fill="var(--muted)">{t("studio.dial.threshold", { threshold })}</text>
      <text x="100" y="108" textAnchor="middle" fill="var(--text)" fontSize="38" fontWeight="200" letterSpacing="-1.5">{pct(score)}</text>
      <text x="100" y="128" textAnchor="middle" fill="var(--muted)" fontSize="9">{t("studio.dial.uncalibrated")}</text>
    </svg>
  );
}
