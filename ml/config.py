"""Configuration centrale : chemins, variables du modèle et constantes."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_CSV = ROOT / "ml" / "datasets" / "creditcard.csv"
MODEL_PATH = ROOT / "models" / "random_forest.joblib"
REPORTS = ROOT / "reports"
FIGURES = REPORTS / "figures"
DATA_DIR = ROOT / "apps" / "api" / "data"

# V1..V28 sont des composantes PCA anonymisées ; Amount est le montant.
# Time est exclu : c'est le nombre de secondes depuis le début de la capture.
# Avec une séparation chronologique, les valeurs du test ne sont jamais vues
# à l'entraînement, la variable ne peut donc pas se généraliser.
FEATURES = [f"V{i}" for i in range(1, 29)] + ["Amount"]
TARGET = "Class"
RANDOM_STATE = 42
TRAIN_FRACTION = 0.60
VALIDATION_FRACTION = 0.20  # le reste (20 %) constitue le test final
