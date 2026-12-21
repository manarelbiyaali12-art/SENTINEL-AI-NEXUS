"""Chargement, validation et séparation chronologique des données."""
import pandas as pd

from ml import config


def load_raw(path=config.RAW_CSV) -> pd.DataFrame:
    """Lit le CSV et vérifie qu'il respecte le schéma attendu."""
    df = pd.read_csv(path)
    validate(df)
    return df


def validate(df: pd.DataFrame) -> None:
    """Lève une erreur claire si les données sont inutilisables."""
    expected = ["Time", *config.FEATURES, config.TARGET]
    missing = [c for c in expected if c not in df.columns]
    if missing:
        raise ValueError(f"Colonnes manquantes : {missing}")
    if df[expected].isna().any().any():
        raise ValueError("Le dataset contient des valeurs manquantes.")
    if not set(df[config.TARGET].unique()) <= {0, 1}:
        raise ValueError("La cible doit valoir 0 ou 1.")
    if (df["Amount"] < 0).any():
        raise ValueError("Un montant ne peut pas être négatif.")


def clean(df: pd.DataFrame) -> pd.DataFrame:
    """Supprime les doublons exacts et trie par ordre temporel.

    La suppression se fait AVANT la séparation : sinon une même transaction
    pourrait se retrouver à la fois dans le train et dans le test (fuite).
    """
    return df.drop_duplicates().sort_values("Time", kind="stable").reset_index(drop=True)


def chronological_split(df: pd.DataFrame):
    """60 % passé (train), 20 % suivant (validation), 20 % le plus récent (test)."""
    n = len(df)
    train_end = int(n * config.TRAIN_FRACTION)
    valid_end = int(n * (config.TRAIN_FRACTION + config.VALIDATION_FRACTION))
    return df.iloc[:train_end], df.iloc[train_end:valid_end], df.iloc[valid_end:]


def xy(df: pd.DataFrame):
    """Sépare les variables explicatives de la cible."""
    return df[config.FEATURES], df[config.TARGET]
