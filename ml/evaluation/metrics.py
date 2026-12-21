"""Calcul des métriques à partir des labels réels et des scores du modèle."""
import numpy as np
from sklearn.metrics import (average_precision_score, brier_score_loss,
                             precision_recall_curve, roc_auc_score, roc_curve)


def confusion(y, scores, threshold: float) -> dict:
    """Matrice de confusion : une alerte est levée si score >= seuil."""
    y = np.asarray(y)
    alert = np.asarray(scores) >= threshold
    return {
        "tp": int(np.sum(alert & (y == 1))),
        "fp": int(np.sum(alert & (y == 0))),
        "tn": int(np.sum(~alert & (y == 0))),
        "fn": int(np.sum(~alert & (y == 1))),
    }


def threshold_metrics(y, scores, threshold: float) -> dict:
    """Métriques qui dépendent du seuil."""
    c = confusion(y, scores, threshold)
    tp, fp, tn, fn = c["tp"], c["fp"], c["tn"], c["fn"]
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        **c,
        "threshold": float(threshold),
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "accuracy": (tp + tn) / (tp + tn + fp + fn),
        "specificity": tn / (tn + fp) if tn + fp else 0.0,
        "fpr": fp / (fp + tn) if fp + tn else 0.0,
        "alerts": tp + fp,
    }


def best_threshold_f2(y, scores) -> float:
    """Seuil qui maximise F2 (le rappel compte 2 fois plus que la précision)."""
    candidates = np.round(np.arange(0.01, 1.00, 0.01), 2)

    def f2(t):
        m = threshold_metrics(y, scores, t)
        p, r = m["precision"], m["recall"]
        return 5 * p * r / (4 * p + r) if p + r else 0.0

    return float(max(candidates, key=f2))


def ranking_metrics(y, scores) -> dict:
    """Métriques indépendantes du seuil."""
    return {
        "average_precision": float(average_precision_score(y, scores)),
        "roc_auc": float(roc_auc_score(y, scores)),
        "brier": float(brier_score_loss(y, scores)),
    }


def curves(y, scores) -> dict:
    """Courbes ROC et précision-rappel, réduites SANS changer leur géométrie.

    ROC : segments de droite entre les points ; l'aire (trapèzes) vaut roc_auc.
    PR  : courbe en ESCALIER (pas d'interpolation linéaire, qui serait trop optimiste).
          La précision d'un point vaut sur tout l'intervalle de rappel qui précède ;
          l'aire sous l'escalier vaut exactement l'Average Precision.
    """
    fpr, tpr, _ = roc_curve(y, scores)
    precision, recall, _ = precision_recall_curve(y, scores)

    roc = []
    for level in np.unique(tpr):
        xs = fpr[tpr == level]
        roc.append({"x": float(xs.min()), "y": float(level)})
        if xs.max() > xs.min():
            roc.append({"x": float(xs.max()), "y": float(level)})
    # Pour un même rappel, la première fois qu'on l'atteint a la meilleure précision.
    pr = [{"x": float(level), "y": float(precision[recall == level].max())} for level in np.unique(recall)]
    return {"roc": roc, "pr": pr}


def calibration_bins(y, scores) -> list:
    """Compare le score moyen à la fréquence réelle de fraude, par tranche."""
    y, scores = np.asarray(y), np.asarray(scores)
    edges = [0, 0.05, 0.2, 0.4, 0.6, 0.8, 1.0000001]
    out = []
    for low, high in zip(edges[:-1], edges[1:]):
        mask = (scores >= low) & (scores < high)
        if mask.any():
            out.append({"mean_score": float(scores[mask].mean()),
                        "fraud_rate": float(y[mask].mean()),
                        "count": int(mask.sum())})
    return out


def bootstrap_ap_interval(y, scores, n: int = 1000, seed: int = 42) -> list:
    """Intervalle à 95 % de l'Average Precision par rééchantillonnage du test."""
    y, scores = np.asarray(y), np.asarray(scores)
    rng = np.random.default_rng(seed)
    values = []
    for _ in range(n):
        idx = rng.integers(0, len(y), len(y))
        values.append(average_precision_score(y[idx], scores[idx]))
    return [float(np.percentile(values, 2.5)), float(np.percentile(values, 97.5))]


def paired_bootstrap_ap_difference(y, scores_a, scores_b, n: int = 1000, seed: int = 42) -> dict:
    """Écart d'AP entre deux modèles, mesuré sur les MÊMES tirages du test.

    Deux intervalles qui se chevauchent ne prouvent rien : c'est l'intervalle de la
    différence qu'il faut regarder. S'il contient 0, l'écart n'est pas démontré.
    """
    y, scores_a, scores_b = np.asarray(y), np.asarray(scores_a), np.asarray(scores_b)
    rng = np.random.default_rng(seed)
    diffs = []
    for _ in range(n):
        idx = rng.integers(0, len(y), len(y))
        diffs.append(average_precision_score(y[idx], scores_a[idx]) - average_precision_score(y[idx], scores_b[idx]))
    return {"difference": float(average_precision_score(y, scores_a) - average_precision_score(y, scores_b)),
            "low": float(np.percentile(diffs, 2.5)), "high": float(np.percentile(diffs, 97.5))}
