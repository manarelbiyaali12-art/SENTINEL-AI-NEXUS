"""Laboratoire de réseaux de neurones seul (étape 5 de extra_studies). Lancement : PYTHONPATH=. python -m ml.experiments.neural_lab"""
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



train_df = None
r = lambda v, n=4: round(float(v), n)
s_va = rf.predict_proba(Xva)[:, 1]; s_te = rf.predict_proba(Xte)[:, 1]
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
