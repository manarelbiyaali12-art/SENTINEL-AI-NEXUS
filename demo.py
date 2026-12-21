"""Démonstration locale du modèle sur les 100 transactions fournies."""
from pathlib import Path
import pandas as pd
from ml.inference.predictor import FraudPredictor

def main():
    model = FraudPredictor()
    rows = pd.read_csv(Path(__file__).parent / "examples/REJEU_100_TRANSACTIONS.csv")
    scores = model.scores(model.frame(rows.to_dict("records")))
    print(f"Modèle {model.version} | Seuil {model.threshold:.5f}")
    print(f"{sum(scores >= model.threshold)} transactions signalées sur {len(rows)}")
    for i in (scores.argmin(), scores.argmax()):
        result = model.predict_one(rows.iloc[i].to_dict())
        print(f"Transaction {i+1} | montant {rows.iloc[i]['Amount']:.2f} | score {result['score']:.5f} | risque {result['risk_level']}")
    print("Une alerte ne prouve pas une fraude. Cet exemple ne contient pas les étiquettes réelles.")

if __name__ == "__main__":
    main()
