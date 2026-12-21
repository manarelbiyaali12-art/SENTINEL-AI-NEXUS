import type { Catalog } from "../index";

const catalog: Catalog = {
  fr: {
    "scenarios.title": "Face à face",
    "scenarios.intro": "Deux transactions historiques · Même seuil",
    "scenarios.threshold": "Seuil expérimental",
    "scenarios.official": "Seuil officiel ({value})",
    "scenarios.pick": "Scénario {name}",
    "scenarios.alert": "Alerte", "scenarios.noalert": "Pas d'alerte",
    "scenarios.truth": "{amount}, label réel : {label}",
    "scenarios.fraud": "fraude", "scenarios.legit": "légitime",
    "scenarios.diff": "Les composantes qui les séparent le plus",
    "scenarios.diff.hint": "Cyan : transaction A. Violet : transaction B.",
  },
  en: {
    "scenarios.title": "Head to head",
    "scenarios.intro": "Two historical transactions · Same threshold",
    "scenarios.threshold": "Experimental threshold",
    "scenarios.official": "Official threshold ({value})",
    "scenarios.pick": "Scenario {name}",
    "scenarios.alert": "Alert", "scenarios.noalert": "No alert",
    "scenarios.truth": "{amount}, actual label: {label}",
    "scenarios.fraud": "fraud", "scenarios.legit": "legitimate",
    "scenarios.diff": "The components that set them furthest apart",
    "scenarios.diff.hint": "Cyan: transaction A. Violet: transaction B.",
  },
  es: {
    "scenarios.title": "Cara a cara",
    "scenarios.intro": "Dos transacciones históricas · Mismo umbral",
    "scenarios.threshold": "Umbral experimental",
    "scenarios.official": "Umbral oficial ({value})",
    "scenarios.pick": "Escenario {name}",
    "scenarios.alert": "Alerta", "scenarios.noalert": "Sin alerta",
    "scenarios.truth": "{amount}, etiqueta real: {label}",
    "scenarios.fraud": "fraude", "scenarios.legit": "legítima",
    "scenarios.diff": "Los componentes que más las separan",
    "scenarios.diff.hint": "Cian: transacción A. Violeta: transacción B.",
  },
};
export default catalog;
