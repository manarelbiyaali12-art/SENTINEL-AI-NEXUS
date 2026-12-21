"""Entraînement complet et reproductible : python -m ml.training.train

Règles scientifiques :
  - les hyperparamètres sont choisis par validation croisée temporelle sur le TRAIN ;
  - le seuil de décision est choisi sur la VALIDATION ;
  - le TEST n'est utilisé qu'à la fin, pour mesurer.
"""
import hashlib
import json
import platform
import time

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from sklearn.model_selection import ParameterSampler, TimeSeriesSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from ml import config
from ml.inference import integrity
from ml.evaluation import metrics as M
from ml.preprocessing import data as D

SEARCH_SPACE = {
    "max_depth": [8, 12, 16],
    "min_samples_leaf": [1, 2, 5],
    "max_features": ["sqrt", 0.3],
    "class_weight": [None, "balanced_subsample"],
}


def make_forest(n_estimators: int, **params) -> RandomForestClassifier:
    return RandomForestClassifier(n_estimators=n_estimators, n_jobs=-1,
                                  random_state=config.RANDOM_STATE, **params)


def search_forest(x_train, y_train, n_iter: int = 8):
    """Recherche aléatoire avec TimeSeriesSplit (on prédit toujours le futur)."""
    splitter = TimeSeriesSplit(n_splits=3)
    results = []
    for params in ParameterSampler(SEARCH_SPACE, n_iter=n_iter, random_state=config.RANDOM_STATE):
        scores = []
        for fit_idx, val_idx in splitter.split(x_train):
            model = make_forest(60, **params).fit(x_train.iloc[fit_idx], y_train.iloc[fit_idx])
            proba = model.predict_proba(x_train.iloc[val_idx])[:, 1]
            scores.append(average_precision_score(y_train.iloc[val_idx], proba))
        results.append({"params": params, "cv_ap_mean": float(np.mean(scores)),
                        "cv_ap_std": float(np.std(scores))})
        print(f"  AP={np.mean(scores):.4f} {params}", flush=True)
    results.sort(key=lambda r: r["cv_ap_mean"], reverse=True)
    return results


def evaluate(model, x_train, y_train, x_valid, y_valid, x_test, y_test) -> dict:
    """Entraîne un modèle et mesure ses performances sur validation et test."""
    start = time.perf_counter()
    model.fit(x_train, y_train)
    train_seconds = time.perf_counter() - start

    valid_scores = model.predict_proba(x_valid)[:, 1]
    # DummyClassifier donne un score constant : aucun seuil à optimiser.
    threshold = 0.5 if isinstance(model, DummyClassifier) else M.best_threshold_f2(y_valid, valid_scores)

    one_row = x_test.iloc[:1]
    timings = []
    for _ in range(15):
        start = time.perf_counter()
        model.predict_proba(one_row)
        timings.append((time.perf_counter() - start) * 1000)

    test_scores = model.predict_proba(x_test)[:, 1]
    train_scores = model.predict_proba(x_train)[:, 1]
    return {
        "threshold": threshold,
        "train_seconds": train_seconds,
        "latency_ms": float(np.median(timings)),
        "train_average_precision": float(average_precision_score(y_train, train_scores)),
        "validation": {**M.ranking_metrics(y_valid, valid_scores),
                       **M.threshold_metrics(y_valid, valid_scores, threshold)},
        "test": {**M.ranking_metrics(y_test, test_scores),
                 **M.threshold_metrics(y_test, test_scores, threshold)},
        "curves": M.curves(y_test, test_scores),
        "calibration": M.calibration_bins(y_test, test_scores),
        "test_ap_interval": M.bootstrap_ap_interval(y_test, test_scores),
    }


def dataset_summary(raw, clean, parts) -> dict:
    bins = [0, 1, 10, 50, 100, 500, 1000, np.inf]
    labels = ["0-1", "1-10", "10-50", "50-100", "100-500", "500-1k", "1k+"]
    grouped = pd.cut(clean["Amount"], bins=bins, labels=labels, right=False)
    return {
        "name": "Credit Card Fraud Detection (ULB Machine Learning Group)",
        "license": "Open Database License (ODbL) 1.0",
        "sha256": hashlib.sha256(config.RAW_CSV.read_bytes()).hexdigest(),
        "raw_rows": len(raw), "raw_frauds": int(raw[config.TARGET].sum()),
        "duplicates_removed": len(raw) - len(clean),
        "rows": len(clean), "frauds": int(clean[config.TARGET].sum()),
        "missing_values": int(raw.isna().sum().sum()),
        "splits": {name: {"rows": len(p), "frauds": int(p[config.TARGET].sum())}
                   for name, p in zip(["train", "validation", "test"], parts)},
        "amount_histogram": [
            {"bin": lab, "legit": int(((grouped == lab) & (clean[config.TARGET] == 0)).sum()),
             "fraud": int(((grouped == lab) & (clean[config.TARGET] == 1)).sum())}
            for lab in labels],
    }


def main():
    np.random.seed(config.RANDOM_STATE)
    for folder in (config.REPORTS, config.FIGURES, config.DATA_DIR, config.MODEL_PATH.parent):
        folder.mkdir(parents=True, exist_ok=True)

    raw = D.load_raw()
    clean = D.clean(raw)
    train, valid, test = D.chronological_split(clean)
    x_train, y_train = D.xy(train)
    x_valid, y_valid = D.xy(valid)
    x_test, y_test = D.xy(test)
    splits = (x_train, y_train, x_valid, y_valid, x_test, y_test)

    print("1/4 recherche des hyperparamètres (train uniquement)", flush=True)
    search = search_forest(x_train, y_train)
    best = search[0]["params"]

    print("2/4 comparaison des modèles", flush=True)
    candidates = {
        "Dummy (référence)": DummyClassifier(strategy="prior"),
        "Régression logistique": Pipeline([
            ("scaler", StandardScaler()),  # appris sur le train seulement
            ("model", LogisticRegression(max_iter=2000, class_weight="balanced"))]),
        "Gradient Boosting": HistGradientBoostingClassifier(
            max_depth=6, learning_rate=0.05, max_iter=150, min_samples_leaf=100,
            l2_regularization=1.0, early_stopping=False, random_state=config.RANDOM_STATE),
        "Random Forest": make_forest(150, **best),
    }
    results = {}
    for name, model in candidates.items():
        results[name] = evaluate(model, *splits)
        t = results[name]["test"]
        print(f"  {name}: AP={t['average_precision']:.4f} P={t['precision']:.3f} R={t['recall']:.3f}", flush=True)

    rf_test = candidates["Random Forest"].predict_proba(x_test)[:, 1]
    comparisons = {name: M.paired_bootstrap_ap_difference(y_test, rf_test, model.predict_proba(x_test)[:, 1])
                   for name, model in candidates.items() if name != "Random Forest"}

    forest = candidates["Random Forest"]
    forest.n_jobs = 1  # pour une seule transaction, le parallélisme ralentit
    one = x_test.iloc[:1]
    timings = []
    for _ in range(30):
        start = time.perf_counter()
        forest.predict_proba(one)
        timings.append((time.perf_counter() - start) * 1000)
    results["Random Forest"]["latency_ms"] = float(np.median(timings))

    threshold = results["Random Forest"]["threshold"]
    bundle = {"model": forest, "features": config.FEATURES, "threshold": threshold,
              "version": "rf-1.0.0", "sklearn": sklearn.__version__}
    joblib.dump(bundle, config.MODEL_PATH, compress=3)
    integrity.write_digest(config.MODEL_PATH)

    print("3/4 importance des variables", flush=True)
    # Permutation mesurée sur la validation (échantillon : toutes les fraudes + 8000 légitimes).
    sample = pd.concat([valid[valid.Class == 1],
                        valid[valid.Class == 0].sample(8000, random_state=config.RANDOM_STATE)])
    perm = permutation_importance(forest, *D.xy(sample), scoring="average_precision",
                                  n_repeats=3, random_state=config.RANDOM_STATE, n_jobs=1)
    importance = sorted(
        [{"feature": f, "gini": float(g), "permutation": float(p)}
         for f, g, p in zip(config.FEATURES, forest.feature_importances_, perm.importances_mean)],
        key=lambda r: r["gini"], reverse=True)

    print("4/4 export des résultats", flush=True)
    valid_scores = forest.predict_proba(x_valid)[:, 1]
    pd.DataFrame({"y": y_valid.values, "score": valid_scores, "amount": valid["Amount"].values}).to_csv(
        config.DATA_DIR / "validation_scores.csv", index=False)

    # Ensemble de démonstration : tiré du TEST (jamais vu à l'entraînement).
    # Il contient toutes les fraudes et toutes les fausses alertes du test, plus
    # 1500 transactions légitimes : il est donc enrichi et ne sert qu'à la démo,
    # jamais à mesurer les performances.
    flagged = forest.predict_proba(x_test)[:, 1] >= threshold
    false_alerts = test[flagged & (test.Class == 0)]
    others = test[(~flagged) & (test.Class == 0)].sample(1500, random_state=config.RANDOM_STATE)
    demo = pd.concat([test[test.Class == 1], false_alerts, others])
    demo = demo.sort_values("Time").reset_index(drop=True)
    demo.insert(0, "id", [f"TX-{i:05d}" for i in range(1, len(demo) + 1)])
    demo.to_csv(config.DATA_DIR / "demo_transactions.csv", index=False)

    test_scores = forest.predict_proba(x_test)[:, 1]
    edges = np.linspace(0, 1, 21)
    distribution = [
        {"score": float(lo), "legit": int(np.histogram(test_scores[y_test == 0], bins=[lo, hi])[0][0]),
         "fraud": int(np.histogram(test_scores[y_test == 1], bins=[lo, hi])[0][0])}
        for lo, hi in zip(edges[:-1], edges[1:])]

    report = {
        "generated_at": time.strftime("%Y-%m-%d"),
        "environment": {"python": platform.python_version(), "scikit_learn": sklearn.__version__},
        "model_version": "rf-1.0.0",
        "official_threshold": threshold,
        "best_params": {**best, "n_estimators": 150},
        "search": search,
        "dataset": dataset_summary(raw, clean, (train, valid, test)),
        "models": results,
        "comparisons": comparisons,
        "importance": importance,
        "score_distribution": distribution,
    }
    (config.REPORTS / "metrics.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    print("Terminé.", flush=True)


if __name__ == "__main__":
    main()
