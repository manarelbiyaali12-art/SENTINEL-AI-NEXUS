import type { Catalog } from "../index";

const catalog: Catalog = {
  fr: {
    "explain.title": "Ce qui pousse le score",
    "explain.intro": "SHAP · {count} transactions · Échantillon enrichi en fraudes",
    "explain.lower": "diminue le score", "explain.raise": "augmente le score",
    "explain.legend": "Un point par transaction · Valeur faible en cyan, élevée en rouge",
    "explain.aria": "Contributions de {feature}",
    "explain.mean": "Contribution moyenne en valeur absolue :",
    "explain.note": "Visualisez l’influence de chaque variable sur le score de risque.",
    "explain.link": "Expliquer une transaction précise",
  },
  en: {
    "explain.title": "What drives the score",
    "explain.intro": "SHAP · {count} transactions · Fraud-enriched sample",
    "explain.lower": "lowers the score", "explain.raise": "raises the score",
    "explain.legend": "One point per transaction · Low in cyan, high in red",
    "explain.aria": "Contributions of {feature}",
    "explain.mean": "Mean absolute contribution:",
    "explain.note": "See how each variable affects the risk score.",
    "explain.link": "Explain a specific transaction",
  },
  es: {
    "explain.title": "Qué impulsa la puntuación",
    "explain.intro": "SHAP · {count} transacciones · Muestra con mayor proporción de fraudes",
    "explain.lower": "reduce la puntuación", "explain.raise": "aumenta la puntuación",
    "explain.legend": "Un punto por transacción · Valor bajo en cian, alto en rojo",
    "explain.aria": "Contribuciones de {feature}",
    "explain.mean": "Contribución media en valor absoluto:",
    "explain.note": "Vea cómo influye cada variable en la puntuación de riesgo.",
    "explain.link": "Explicar una transacción concreta",
  },
};
export default catalog;
