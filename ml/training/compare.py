"""Reproducible chronological comparison. No deployment or changes to the active model."""
import argparse
import json
from pathlib import Path
import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import average_precision_score, confusion_matrix
from ml.config import FEATURES
from ml.training.selection import prepare, strict_feature_parts
from ml.training.train_platinum import exact_f2_threshold


def candidates():
    from xgboost import XGBClassifier
    from lightgbm import LGBMClassifier
    from catboost import CatBoostClassifier

    shared = dict(random_state=42, n_jobs=3)
    return {
        "Random Forest": RandomForestClassifier(**shared, n_estimators=150, max_depth=12,
            min_samples_leaf=5, class_weight="balanced_subsample"),
        "XGBoost": XGBClassifier(**shared, n_estimators=120, max_depth=3,
            learning_rate=.06, reg_lambda=5, subsample=.8, colsample_bytree=.8, tree_method="hist"),
        "LightGBM": LGBMClassifier(**shared, n_estimators=120, num_leaves=12,
            learning_rate=.04, min_child_samples=40, reg_lambda=5, verbosity=-1),
        "CatBoost": CatBoostClassifier(iterations=150, depth=5, random_seed=42, thread_count=3,
            learning_rate=.06, l2_leaf_reg=5, verbose=False, allow_writing_files=False),
    }


def measure(y, scores, threshold):
    tn, fp, fn, tp = map(int, confusion_matrix(y, scores >= threshold, labels=[0, 1]).ravel())
    return dict(tp=tp, fp=fp, fn=fn, tn=tn, ap=float(average_precision_score(y, scores)),
                precision=tp/max(1, tp+fp), recall=tp/max(1, tp+fn),
                f2=5*tp/max(1, 5*tp+4*fn+fp))


def run(source, output):
    train, calibration, validation, test = strict_feature_parts(prepare(pd.read_csv(source)), [.6,.7,.8])
    output.mkdir(exist_ok=False, parents=True)
    models = candidates()
    results = {}
    for name, model in models.items():
        print("Training", name, flush=True)
        model.fit(train[FEATURES], train.Class)
        threshold = exact_f2_threshold(calibration.Class, model.predict_proba(calibration[FEATURES])[:, 1])
        results[name] = dict(threshold=threshold, validation=measure(
            validation.Class, model.predict_proba(validation[FEATURES])[:, 1], threshold))
    selected = max(results, key=lambda name: results[name]["validation"]["ap"])
    joblib.dump(dict(model=models[selected], features=FEATURES, threshold=results[selected]["threshold"],
                     name=selected), output/"candidate.joblib", compress=3)
    for name, model in models.items():
        scores = model.predict_proba(test[FEATURES])[:, 1]
        results[name]["test"] = measure(test.Class, scores, results[name]["threshold"])
        if name == "Random Forest":
            results[name]["reference"] = measure(test.Class, scores, .35)
    report = dict(rows=[len(p) for p in (train, calibration, validation, test)],
                  selected=selected, results=results)
    (output/"comparison.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print(json.dumps(report))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.source, args.output)
