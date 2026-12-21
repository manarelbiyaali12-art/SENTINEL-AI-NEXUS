"""Études complémentaires 3.0 : monitoring/dérive, profil des données, calibration, courbes d'apprentissage, stabilité,
laboratoire de réseaux de neurones. Le modèle officiel rf-1.0.0 n'est PAS modifié.

Protocole : tout choix (architecture, seuil, calibrateur) se fait sur le train et la validation. Le test n'est utilisé
que pour mesurer, et il a déjà été observé lors de la version 1 : il n'est pas un holdout vierge pour ces expériences.
Lancement : PYTHONPATH=. python -m ml.experiments.extra_studies
"""
import hashlib, json, time
import joblib, numpy as np, pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.ensemble import RandomForestClassifier
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import average_precision_score, brier_score_loss, confusion_matrix, fbeta_score, roc_auc_score
from sklearn.neural_network import MLPClassifier, MLPRegressor
from sklearn.preprocessing import StandardScaler

from ml import config
from ml.inference import integrity
from ml.preprocessing import data

OUT = config.REPORTS
raw = data.load_raw()
df = data.clean(raw)
train, valid, test = data.chronological_split(df)
Xtr, ytr = data.xy(train); Xva, yva = data.xy(valid); Xte, yte = data.xy(test)
bundle = joblib.load(integrity.verify(config.MODEL_PATH) and config.MODEL_PATH)
rf, THR = bundle["model"], bundle["threshold"]
s_tr, s_va, s_te = (rf.predict_proba(X)[:, 1] for X in (Xtr, Xva, Xte))
r = lambda v, n=4: round(float(v), n)


def psi(expected, actual, bins=10):
    edges = np.unique(np.quantile(expected, np.linspace(0, 1, bins + 1)))
    edges[0], edges[-1] = -np.inf, np.inf
    e = np.histogram(expected, edges)[0] / len(expected); a = np.histogram(actual, edges)[0] / len(actual)
    e, a = np.clip(e, 1e-4, None), np.clip(a, 1e-4, None)
    return float(np.sum((a - e) * np.log(a / e)))


def level(v): return "drift" if v >= 0.25 else "moderate" if v >= 0.10 else "stable"


# ---------- 1. monitoring ----------
features = []
for f in config.FEATURES:
    a, b = psi(Xtr[f], Xva[f]), psi(Xtr[f], Xte[f])
    features.append({"feature": f, "psi_validation": r(a), "psi_test": r(b), "level": level(max(a, b)),
                     "missing": r(raw[f].isna().mean())})
ref = json.load(open(OUT / "metrics.json"))
monitoring = {
    "source": "historical", "note": "Comparaison train -> validation/test sur le jeu historique. Ce n'est pas une surveillance de transactions en production.",
    "model_version": bundle["version"], "model_sha256": integrity.sha256_of(config.MODEL_PATH), "trained_at": ref["generated_at"],
    "dataset_sha256": hashlib.sha256(config.RAW_CSV.read_bytes()).hexdigest(), "dataset_version": "creditcard.csv (ULB, 2013) après suppression des doublons",
    "hyperparameters": ref["best_params"], "threshold": THR,
    "score_psi": {"validation": r(psi(s_tr, s_va)), "test": r(psi(s_tr, s_te))},
    "features": features,
    "quality": {"rows_raw": len(raw), "rows_clean": len(df), "duplicates_removed": len(raw) - len(df),
                "missing_cells": int(raw[config.FEATURES + [config.TARGET]].isna().sum().sum()), "negative_amounts": int((raw.Amount < 0).sum())},
    "score_histogram": {s: np.histogram(v, bins=20, range=(0, 1))[0].tolist() for s, v in (("train", s_tr), ("validation", s_va), ("test", s_te))},
    "supervised_note": "Les performances supervisées ne peuvent être recalculées sur de nouvelles transactions qu'une fois leurs labels connus.",
}
json.dump(monitoring, open(OUT / "monitoring.json", "w"), indent=1, ensure_ascii=False)
print("monitoring ok", flush=True)

# ---------- 2. profil des données ----------
amount_edges = [0, 1, 5, 10, 25, 50, 100, 250, 500, 1000, 5000, 1e9]
labels = [f"{a:g}-{b:g}" if b < 1e9 else f"≥{a:g}" for a, b in zip(amount_edges[:-1], amount_edges[1:])]
hist = lambda sub: np.histogram(sub.Amount, amount_edges)[0].tolist()
corr = df[config.FEATURES + [config.TARGET]].corr()[config.TARGET].drop(config.TARGET).sort_values(key=abs, ascending=False)
hours = (df.Time // 3600).astype(int)
profile = {
    "classes": {"legit": int((df.Class == 0).sum()), "fraud": int(df.Class.sum()), "fraud_rate": r(df.Class.mean(), 6)},
    "amount": {"bins": labels, "legit": hist(df[df.Class == 0]), "fraud": hist(df[df.Class == 1]),
               "describe": {k: r(v, 2) for k, v in df.Amount.describe().items()},
               "median_legit": r(df[df.Class == 0].Amount.median(), 2), "median_fraud": r(df[df.Class == 1].Amount.median(), 2)},
    "time": {"hours": sorted(hours.unique().tolist()), "legit": [int(((hours == h) & (df.Class == 0)).sum()) for h in sorted(hours.unique())],
             "fraud": [int(((hours == h) & (df.Class == 1)).sum()) for h in sorted(hours.unique())],
             "span_hours": r(df.Time.max() / 3600, 1)},
    "correlations": [{"feature": k, "corr_with_class": r(v)} for k, v in corr.head(12).items()],
    "splits": [{"name": n, "rows": len(p), "frauds": int(p.Class.sum()), "fraud_rate": r(p.Class.mean(), 6),
                "time_from": int(p.Time.min()), "time_to": int(p.Time.max())} for n, p in (("train", train), ("validation", valid), ("test", test))],
    "duplicates_removed": len(raw) - len(df), "missing_values": int(raw.isna().sum().sum()),
    "pca_note": "V1 à V28 sont des composantes PCA anonymisées par les auteurs du jeu de données : aucune signification bancaire ne peut leur être attribuée.",
    "license": "ODbL 1.0 (Machine Learning Group, ULB, avec Worldline)",
}
json.dump(profile, open(OUT / "data_profile.json", "w"), indent=1, ensure_ascii=False)
print("profile ok", flush=True)

# ---------- 3. calibration (calibrateur appris sur la validation, mesuré sur le test) ----------
iso = IsotonicRegression(out_of_bounds="clip").fit(s_va, yva)
cal_te = iso.predict(s_te)
def rel(y, s):
    frac, mean = calibration_curve(y, s, n_bins=8, strategy="quantile")
    return [{"predicted": r(m), "observed": r(f)} for m, f in zip(mean, frac)]
calibration = {"method": "régression isotonique ajustée sur la validation", "brier_raw_test": r(brier_score_loss(yte, s_te), 6),
               "brier_calibrated_test": r(brier_score_loss(yte, cal_te), 6), "brier_raw_validation": r(brier_score_loss(yva, s_va), 6),
               "reliability_raw_test": rel(yte, s_te), "reliability_calibrated_test": rel(yte, cal_te),
               "note": "Expérience exploratoire : le score officiel du modèle rf-1.0.0 reste non calibré. Avec 57 fraudes en validation, la calibration est instable."}
print("calibration ok", flush=True)

# ---------- 4. courbes d'apprentissage, validation, stabilité ----------
p = {k: v for k, v in rf.get_params().items() if k in ("max_depth", "min_samples_leaf", "max_features", "class_weight")}
def fit(Xa, ya, seed=42, **over):
    m = RandomForestClassifier(n_estimators=60, n_jobs=-1, random_state=seed, **{**p, **over})
    return m.fit(Xa, ya)
ap = lambda m, X, y: r(average_precision_score(y, m.predict_proba(X)[:, 1]))
learning = []
for frac in (0.1, 0.25, 0.5, 0.75, 1.0):
    n = int(len(Xtr) * frac)
    m = fit(Xtr.iloc[:n], ytr.iloc[:n])
    learning.append({"fraction": frac, "rows": n, "frauds": int(ytr.iloc[:n].sum()), "ap_train": ap(m, Xtr.iloc[:n], ytr.iloc[:n]), "ap_validation": ap(m, Xva, yva)})
print("learning ok", flush=True)
validation_curves = {}
for name, grid in (("max_depth", [3, 6, 9, 12, 18]), ("min_samples_leaf", [1, 3, 5, 10, 25])):
    validation_curves[name] = [{"value": v, "ap_train": ap(m := fit(Xtr, ytr, **{name: v}), Xtr, ytr), "ap_validation": ap(m, Xva, yva)} for v in grid]
print("validation curves ok", flush=True)
stability = []
for seed in (1, 2, 3, 4, 5):
    m = fit(Xtr, ytr, seed=seed)
    stability.append({"seed": seed, "ap_validation": ap(m, Xva, yva), "ap_test": ap(m, Xte, yte)})
sv, st = [x["ap_validation"] for x in stability], [x["ap_test"] for x in stability]
science = {"protocol": "forêts de 60 arbres, hyperparamètres de rf-1.0.0 (sauf variable étudiée), seul le train sert à l'ajustement",
           "calibration": calibration, "learning_curve": learning, "validation_curves": validation_curves,
           "stability": {"runs": stability, "ap_validation_mean": r(np.mean(sv)), "ap_validation_std": r(np.std(sv)),
                         "ap_test_mean": r(np.mean(st)), "ap_test_std": r(np.std(st)),
                         "note": "Sert à mesurer la variabilité due à l'aléa d'entraînement, pas à choisir un modèle."},
           "bootstrap_limits": "Le bootstrap ré-échantillonne les lignes comme si elles étaient indépendantes ; il ignore la dépendance temporelle et la variance d'entraînement.",
           "temporal_dependence": "Séparation chronologique : le test est postérieur au train, ce qui limite la fuite, mais deux jours de données ne permettent pas d'étudier la dérive saisonnière."}
json.dump(science, open(OUT / "science_extra.json", "w"), indent=1, ensure_ascii=False)
print("science ok", flush=True)

# ---------- 5. laboratoire de réseaux de neurones ----------
scaler = StandardScaler().fit(Xtr)           # appris sur le train uniquement
Ztr, Zva, Zte = (scaler.transform(X) for X in (Xtr, Xva, Xte))
def best_threshold(y, s):
    grid = np.unique(np.quantile(s, np.linspace(0.90, 0.9999, 300)))
    return float(max(grid, key=lambda t: fbeta_score(y, s >= t, beta=2)))
def row(name, s_val, s_tst, thr, extra=None):
    pred = s_tst >= thr; tn, fp, fn, tp = confusion_matrix(yte, pred).ravel()
    return {"model": name, **(extra or {}), "ap_validation": r(average_precision_score(yva, s_val)), "ap_test": r(average_precision_score(yte, s_tst)),
            "roc_auc_test": r(roc_auc_score(yte, s_tst)), "threshold_from_validation": r(thr, 6), "tp": int(tp), "fp": int(fp), "fn": int(fn),
            "precision": r(tp / max(tp + fp, 1)), "recall": r(tp / max(tp + fn, 1))}
# MLP : sur-échantillonnage des fraudes du train (l'implémentation n'a pas de class_weight)
rng = np.random.default_rng(42)
fraud_idx = np.flatnonzero(ytr.values == 1)
extra = rng.choice(fraud_idx, size=len(fraud_idx) * 20, replace=True)
Zbal, ybal = np.vstack([Ztr, Ztr[extra]]), np.concatenate([ytr.values, ytr.values[extra]])
trials = []
for hidden in ((32,), (64, 32), (128, 64)):
    for alpha in (1e-4, 1e-2):
        t0 = time.time()
        m = MLPClassifier(hidden_layer_sizes=hidden, alpha=alpha, early_stopping=True, n_iter_no_change=5, max_iter=60, random_state=42).fit(Zbal, ybal)
        trials.append({"hidden": list(hidden), "alpha": alpha, "ap_validation": r(average_precision_score(yva, m.predict_proba(Zva)[:, 1])),
                       "epochs": int(m.n_iter_), "seconds": r(time.time() - t0, 1), "model": m})
best = max(trials, key=lambda t: t["ap_validation"])
mlp = best["model"]; mv, mt = mlp.predict_proba(Zva)[:, 1], mlp.predict_proba(Zte)[:, 1]
# Autoencodeur (MLPRegressor) entraîné sur les seules transactions légitimes du train
legit = Ztr[ytr.values == 0]
ae_trials = []
for hidden in ((16, 8, 16), (24, 12, 24)):
    ae = MLPRegressor(hidden_layer_sizes=hidden, alpha=1e-3, early_stopping=True, n_iter_no_change=5, max_iter=60, random_state=42).fit(legit, legit)
    err = lambda Z: ((ae.predict(Z) - Z) ** 2).mean(axis=1)
    ae_trials.append({"hidden": list(hidden), "ap_validation": r(average_precision_score(yva, err(Zva))), "model": ae, "err": err})
bae = max(ae_trials, key=lambda t: t["ap_validation"])
av, at = bae["err"](Zva), bae["err"](Zte)
neural = {"protocol": "normalisation apprise sur le train ; architecture et seuil choisis sur la validation ; test = mesure finale ; même séparation chronologique que le Random Forest",
          "rows": [row("Random Forest (rf-1.0.0, officiel)", s_va, s_te, THR, {"kind": "arbres"}),
                   row(f"MLP {best['hidden']} alpha={best['alpha']}", mv, mt, best_threshold(yva, mv), {"kind": "supervisé"}),
                   row(f"Autoencodeur {bae['hidden']}", av, at, best_threshold(yva, av), {"kind": "non supervisé"})],
          "mlp_trials": [{k: v for k, v in t.items() if k != "model"} for t in trials],
          "autoencoder_trials": [{k: v for k, v in t.items() if k not in ("model", "err")} for t in ae_trials],
          "regularization": "alpha (L2) et arrêt anticipé sur 10 % du train ; fraudes du train sur-échantillonnées ×20 pour le MLP",
          "note": "Résultats réels, publiés même s'ils sont inférieurs au Random Forest. Le Random Forest reste le modèle principal du projet académique n°29. Pas de LSTM, Transformer ou GNN : les données (deux jours, variables PCA indépendantes) ne les justifient pas."}
json.dump(neural, open(OUT / "neural_lab.json", "w"), indent=1, ensure_ascii=False)
print("neural ok", flush=True)
