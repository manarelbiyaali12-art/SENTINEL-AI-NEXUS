import { ChevronLeft, ChevronRight, X } from "lucide-react";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useT } from "../i18n";

const ROUTES = ["/about", "/command", "/studio", "/forest", "/explain", "/arena", "/threshold", "/investigation"];
const STEPS = ROUTES.map((to, i) => ({ to, key: `shared.present.${i + 1}` }));

/** Visite guidée : navigue entre les vraies pages, sans modifier les données. */
export function PresentationBar({ onClose }: { onClose: () => void }) {
  const t = useT();
  const [step, setStep] = useState(0);
  const navigate = useNavigate();
  useEffect(() => { navigate(STEPS[step].to); }, [step, navigate]);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement).closest("input, textarea, select")) return;
      if (e.key === "PageDown") setStep((s) => Math.min(s + 1, STEPS.length - 1));
      if (e.key === "PageUp") setStep((s) => Math.max(s - 1, 0));
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div className="sheet fixed bottom-4 left-1/2 z-40 flex w-[min(40rem,calc(100%-2rem))] -translate-x-1/2 items-center gap-3 !border-cyan p-3">
      <button className="btn !p-2" aria-label={t("shared.present.prev")} disabled={step === 0} onClick={() => setStep(step - 1)}><ChevronLeft size={16} /></button>
      <div className="min-w-0 flex-1">
        <p className="muted text-xs">{t("shared.present.label", { step: step + 1, total: STEPS.length })}</p>
        <p className="text-sm font-bold">{t(`${STEPS[step].key}.title`)}</p>
        <p className="text-xs text-muted">{t(`${STEPS[step].key}.text`)}</p>
      </div>
      <button className="btn !p-2" aria-label={t("shared.present.next")} disabled={step === STEPS.length - 1} onClick={() => setStep(step + 1)}><ChevronRight size={16} /></button>
      <button className="btn !p-2" aria-label={t("shared.present.quit")} onClick={onClose}><X size={16} /></button>
    </div>
  );
}
