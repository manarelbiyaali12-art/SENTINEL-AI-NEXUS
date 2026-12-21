/** Internationalisation légère : fichiers de messages par domaine, changement instantané, langue mémorisée. */
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { setFormatLocale } from "../lib/format";

export const LANGUAGES = ["fr", "en", "es"] as const;
export type Lang = (typeof LANGUAGES)[number];
export type Messages = Record<string, string>;
export type Catalog = Record<Lang, Messages>;
export const LANGUAGE_NAMES: Record<Lang, string> = { fr: "Français", en: "English", es: "Español" };
const LOCALES: Record<Lang, string> = { fr: "fr-FR", en: "en-GB", es: "es-ES" };

// Chaque fichier de messages/ exporte { fr, en, es } ; ils sont tous fusionnés ici.
const modules = import.meta.glob<{ default: Catalog }>("./messages/*.ts", { eager: true });
export const CATALOG: Catalog = { fr: {}, en: {}, es: {} };
for (const mod of Object.values(modules)) for (const lang of LANGUAGES) Object.assign(CATALOG[lang], mod.default[lang]);

function initialLanguage(): Lang {
  try {
    const saved = localStorage.getItem("sentinel-lang");
    if (saved && (LANGUAGES as readonly string[]).includes(saved)) return saved as Lang;
  } catch { /* stockage indisponible */ }
  const browser = navigator.language.slice(0, 2);
  return (LANGUAGES as readonly string[]).includes(browser) ? (browser as Lang) : "en";
}

export type TFunction = (key: string, vars?: Record<string, string | number>) => string;
interface I18n { lang: Lang; setLang: (l: Lang) => void; t: TFunction; locale: string }
const Context = createContext<I18n | null>(null);

export function translate(lang: Lang, key: string, vars?: Record<string, string | number>): string {
  const text = CATALOG[lang][key] ?? CATALOG.en[key] ?? key; // une clé manquante reste visible : elle est détectée par les tests
  return vars ? text.replace(/\{(\w+)\}/g, (_, name) => String(vars[name] ?? `{${name}}`)) : text;
}

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(initialLanguage);
  const setLang = useCallback((l: Lang) => {
    setLangState(l);
    try { localStorage.setItem("sentinel-lang", l); } catch { /* langue non mémorisée */ }
  }, []);
  setFormatLocale(LOCALES[lang]); // avant le rendu des enfants : nombres et dates suivent la langue
  useEffect(() => { document.documentElement.lang = lang; }, [lang]);
  const value = useMemo<I18n>(() => ({ lang, setLang, locale: LOCALES[lang], t: (key, vars) => translate(lang, key, vars) }), [lang, setLang]);
  return <Context.Provider value={value}>{children}</Context.Provider>;
}

export function useI18n(): I18n {
  const ctx = useContext(Context);
  if (!ctx) throw new Error("I18nProvider manquant");
  return ctx;
}
export const useT = () => useI18n().t;
