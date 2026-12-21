import { motion } from "motion/react";

/** Logomark : un bouclier hexagonal et un « S » tracé comme un signal. */
export function Logo({ size = 28, word = true }: { size?: number; word?: boolean }) {
  const draw = { initial: { pathLength: 0 }, animate: { pathLength: 1 }, transition: { duration: 1.2 } };
  return (
    <span className="inline-flex items-center gap-2.5">
      <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden>
        <motion.path {...draw} d="M32 5 56 18.5v27L32 59 8 45.5v-27Z" fill="none" stroke="var(--cyan)" strokeWidth="3.5" strokeLinejoin="round" />
        <motion.path {...draw} d="M42 24H27l-5 5 20 6-5 5H22" fill="none" stroke="var(--violet)" strokeWidth="4.5" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      {word && <span className="whitespace-nowrap text-sm font-extrabold tracking-[0.22em]">SENTINEL<span className="text-cyan"> AI NEXUS</span></span>}
    </span>
  );
}
