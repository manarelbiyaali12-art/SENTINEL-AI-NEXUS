import { useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { motion } from "motion/react";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { useT } from "../i18n";
import { NAV } from "../layouts/navigation";
import { money } from "../lib/format";
import { api } from "../services/api";

/** Ctrl+K : navigation et recherche d'une transaction par identifiant. */
export function CommandPalette({ onClose }: { onClose: () => void }) {
  const t = useT();
  const { can } = useAuth();
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const navigate = useNavigate();
  const { data } = useQuery({ queryKey: ["transactions"], queryFn: api.transactions });
  const q = query.trim().toLowerCase();
  const results = [
    ...NAV.filter((n) => can(n.perm) && t(`nav.${n.key}`).toLowerCase().includes(q)).map((n) => ({ label: t(`nav.${n.key}`), detail: t("palette.page"), to: n.to })),
    ...(q.length >= 2 ? (data ?? []).filter((x) => x.id.toLowerCase().includes(q)).slice(0, 6)
      .map((x) => ({ label: x.id, detail: money(x.amount), to: `/studio?tx=${x.id}` })) : []),
  ];
  useEffect(() => setActive(0), [query]);
  const go = (to: string) => { navigate(to); onClose(); };

  return (
    <div className="fixed inset-0 z-50 bg-black/60 p-4 pt-[12vh]" onClick={onClose}>
      <motion.div initial={{ opacity: 0, y: -12 }} animate={{ opacity: 1, y: 0 }} role="dialog" aria-modal aria-label={t("palette.title")}
        className="sheet mx-auto max-w-lg overflow-hidden" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center gap-2 border-b border-line px-4">
          <Search size={16} className="text-muted" />
          <input autoFocus className="w-full bg-transparent py-3 text-sm outline-none" value={query}
            placeholder={t("palette.placeholder")} onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Escape") onClose();
              if (e.key === "ArrowDown") { e.preventDefault(); setActive((i) => Math.min(i + 1, results.length - 1)); }
              if (e.key === "ArrowUp") { e.preventDefault(); setActive((i) => Math.max(i - 1, 0)); }
              if (e.key === "Enter" && results[active]) go(results[active].to);
            }} />
        </div>
        <ul className="max-h-80 overflow-auto p-2">
          {results.map((r, i) => (
            <li key={r.to + r.label}>
              <button className={`flex w-full justify-between rounded-lg px-3 py-2 text-sm ${i === active ? "bg-surface" : ""}`}
                onMouseEnter={() => setActive(i)} onClick={() => go(r.to)}>
                <span>{r.label}</span><span className="text-muted">{r.detail}</span>
              </button>
            </li>
          ))}
          {!results.length && <li className="p-4 text-center text-sm text-muted">{t("palette.none")}</li>}
        </ul>
      </motion.div>
    </div>
  );
}
