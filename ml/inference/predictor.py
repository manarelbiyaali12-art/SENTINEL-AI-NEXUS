"""Chargement du modèle sauvegardé et prédiction."""
import time

import joblib
import sklearn
import os
from sklearn.exceptions import InconsistentVersionWarning
import warnings
import pandas as pd

from ml import config
from ml.inference import integrity


class FraudPredictor:
    """Enveloppe autour du Random Forest entraîné.

    Attention : joblib.load exécute du code ; on ne charge que le fichier
    produit par notre propre script d'entraînement, après vérification de son empreinte.
    """

    def __init__(self, path=config.MODEL_PATH):
        self.sha256 = integrity.verify(path)  # lève ModelIntegrityError si le fichier a été modifié
        # In production, do not deserialize an estimator with an incompatible sklearn version.
        with warnings.catch_warnings():
            if os.getenv("SENTINEL_ENV") == "production":
                warnings.simplefilter("error", InconsistentVersionWarning)
            bundle = joblib.load(path)
        if os.getenv("SENTINEL_ENV") == "production" and bundle.get("sklearn") != sklearn.__version__:
            raise RuntimeError("Production requires the exact scikit-learn version recorded in the trusted model artifact.")
        self.model = bundle["model"]
        self.features: list[str] = bundle["features"]
        self.threshold: float = bundle["threshold"]
        self.version: str = bundle["version"]

    def frame(self, rows: list[dict]) -> pd.DataFrame:
        """Construit un tableau avec les colonnes dans l'ordre d'entraînement."""
        return pd.DataFrame(rows)[self.features].astype(float)

    def scores(self, x: pd.DataFrame):
        """Score = moyenne, sur tous les arbres, de la proportion de fraudes de la feuille."""
        return self.model.predict_proba(x[self.features])[:, 1]

    def risk_level(self, score: float) -> str:
        """Niveaux d'affichage définis par rapport au seuil de décision."""
        if score >= max(0.7, self.threshold):
            return "critical"
        if score >= self.threshold:
            return "high"
        if score >= self.threshold / 2:
            return "medium"
        return "low"

    def predict_one(self, values: dict) -> dict:
        x = self.frame([values])
        start = time.perf_counter()
        score = float(self.scores(x)[0])
        latency = (time.perf_counter() - start) * 1000
        return {
            "score": score,
            "threshold": self.threshold,
            "is_fraud": score >= self.threshold,
            "risk_level": self.risk_level(score),
            "model_version": self.version,
            "latency_ms": round(latency, 2),
        }
