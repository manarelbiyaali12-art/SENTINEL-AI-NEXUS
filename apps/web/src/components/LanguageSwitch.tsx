import { Languages } from "lucide-react";
import { LANGUAGES, LANGUAGE_NAMES, useI18n } from "../i18n";

/** Changement de langue instantané, sans rechargement. */
export function LanguageSwitch() {
  const { lang, setLang, t } = useI18n();
  return (
    <label className="btn btn-icon relative gap-1 !px-2" title={t("ui.language")}>
      <Languages size={16} aria-hidden />
      <span className="sr-only">{t("ui.language")}</span>
      <select aria-label={t("ui.language")} value={lang} onChange={(e) => setLang(e.target.value as typeof lang)}
        className="cursor-pointer appearance-none bg-transparent pr-1 text-xs font-bold uppercase outline-none">
        {LANGUAGES.map((l) => <option key={l} value={l} className="bg-bg text-text">{LANGUAGE_NAMES[l]}</option>)}
      </select>
    </label>
  );
}
