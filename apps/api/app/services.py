"""Logique applicative : modèle, données de démonstration et analyses."""
import json
from functools import cached_property

import pandas as pd

from ml import config
from ml.evaluation import metrics as M
from ml.evaluation.threshold_policy import optimal_cost
from ml.explainability.explainer import ForestExplainer
from ml.inference.predictor import FraudPredictor


class SentinelService:
    def __init__(self):
        self.predictor = FraudPredictor()
        self.explainer = ForestExplainer(self.predictor)
        self.report = json.loads((config.REPORTS / "metrics.json").read_text(encoding="utf-8"))
        self.validation = pd.read_csv(config.DATA_DIR / "validation_scores.csv")
        self.demo = pd.read_csv(config.DATA_DIR / "demo_transactions.csv")
        self.demo_scores = self.predictor.scores(self.demo)  # un seul appel vectorisé
        self.index = {tx_id: i for i, tx_id in enumerate(self.demo["id"])}

    # --- transactions de démonstration ---------------------------------
    def summary(self, i: int) -> dict:
        row = self.demo.iloc[i]
        score = float(self.demo_scores[i])
        return {
            "id": row["id"], "time": float(row["Time"]), "amount": float(row["Amount"]),
            "score": score, "is_fraud": score >= self.predictor.threshold,
            "risk_level": self.predictor.risk_level(score),
            "label": int(row["Class"]),  # vérité du dataset, jamais donnée au modèle
        }

    def transactions(self) -> list[dict]:
        return [self.summary(i) for i in range(len(self.demo))]

    def features_of(self, tx_id: str) -> dict:
        """KeyError si l'identifiant n'existe pas."""
        row = self.demo.iloc[self.index[tx_id]]
        return {f: float(row[f]) for f in self.predictor.features}

    def score_live(self, i: int) -> dict:
        """Prédiction unitaire réelle (avec latence mesurée) pour le flux."""
        result = self.predictor.predict_one(self.features_of(self.demo.iloc[i]["id"]))
        return {**self.summary(i), **result, "index": i}

    def scenarios(self) -> list[dict]:
        """Exemples authentiques du test, choisis selon la réponse du modèle."""
        d = self.demo.assign(score=self.demo_scores)
        t = self.predictor.threshold
        legit, fraud = d[d.Class == 0], d[d.Class == 1]
        picks = [
            ("normal", "Transaction habituelle", legit.sort_values(["score", "Amount"]).iloc[:1]),
            ("amount", "Montant élevé légitime", legit[legit.score < t].sort_values("Amount", ascending=False).iloc[:1]),
            ("fraud", "Fraude détectée", fraud[fraud.score >= t].sort_values("score", ascending=False).iloc[:1]),
            ("border", "Cas proche du seuil", d.iloc[(d.score - t).abs().argsort().iloc[:1]]),
            ("fp", "Faux positif", legit[legit.score >= t].sort_values("score", ascending=False).iloc[:1]),
            ("fn", "Faux négatif", fraud[fraud.score < t].sort_values("score").iloc[:1]),
        ]
        return [{"key": key, "title": title, **self.summary(self.index[rows.iloc[0]["id"]])}
                for key, title, rows in picks if len(rows)]

    # --- analyses ------------------------------------------------------
    def threshold_analysis(self, threshold: float, cost_fp: float, cost_fn: float) -> dict:
        """Calculé sur la VALIDATION : le test n'est pas réutilisé pour choisir."""
        y, scores = self.validation["y"], self.validation["score"]
        amount = self.validation["amount"]

        def at(t: float) -> dict:
            m = M.threshold_metrics(y, scores, t)
            m["cost"] = m["fp"] * cost_fp + m["fn"] * cost_fn
            return m

        curve = [at(round(i / 100, 2)) for i in range(1, 100)]
        missed = (y == 1) & (scores < threshold)
        return {
            "current": at(threshold),
            "official": at(self.predictor.threshold),
            "recommended": optimal_cost(y, scores, self.predictor.threshold, cost_fp, cost_fn),
            "missed_amount": float(amount[missed].sum()),
            "curve": curve,
            "histogram": self.validation_histogram,
        }

    @cached_property
    def validation_histogram(self) -> list[dict]:
        """40 tranches de score, comptées séparément pour les deux classes."""
        bucket = (self.validation["score"] * 40).astype(int).clip(upper=39)
        counts = self.validation.groupby([bucket, "y"]).size()
        return [{"score": i / 40, "legit": int(counts.get((i, 0), 0)), "fraud": int(counts.get((i, 1), 0))}
                for i in range(40)]

    @cached_property
    def shap_summary(self) -> dict:
        """Calculé à la première demande puis gardé en mémoire."""
        sample = pd.concat([self.demo[self.demo.Class == 1],
                            self.demo[self.demo.Class == 0].sample(150, random_state=config.RANDOM_STATE)])
        return self.explainer.summary(sample)
