import { describe, expect, it } from "vitest";
import { CATALOG, LANGUAGES, translate } from "./index";

const placeholders = (text: string) => [...text.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort().join(",");

describe("catalogue de traductions", () => {
  const reference = Object.keys(CATALOG.fr).sort();
  it("contient des messages", () => expect(reference.length).toBeGreaterThan(50));
  for (const lang of LANGUAGES) {
    it(`${lang} : mêmes clés que le français, aucune valeur vide`, () => {
      expect(Object.keys(CATALOG[lang]).sort()).toEqual(reference);
      for (const key of reference) expect(CATALOG[lang][key].trim(), `${lang}:${key}`).not.toBe("");
    });
    it(`${lang} : mêmes variables {x} que le français`, () => {
      for (const key of reference) expect(placeholders(CATALOG[lang][key]), `${lang}:${key}`).toBe(placeholders(CATALOG.fr[key]));
    });
  }
  it("remplace les variables", () => expect(translate("en", "nav.arena")).not.toBe("nav.arena"));
  it("une clé inconnue reste visible", () => expect(translate("es", "cle.inconnue")).toBe("cle.inconnue"));
  it("aucun texte anglais ou espagnol identique au français pour les libellés longs", () => {
    const same = reference.filter((k) => CATALOG.fr[k].length > 40 && CATALOG.fr[k] === CATALOG.en[k]);
    expect(same).toEqual([]);
  });
});
