"""Retrospective comparison. Historical test labels never enter model selection."""
import argparse
import json
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import precision_recall_curve
from ml.config import FEATURES
from ml.training.compare import candidates, measure
from ml.training.selection import prepare, strict_feature_parts
from ml.inference.predictor import FraudPredictor


def choose_threshold(y, scores):
    precision, recall, thresholds = precision_recall_curve(y, scores)
    eligible = np.flatnonzero(precision[:-1] >= .85)
    if not len(eligible):
        return None
    i = max(eligible, key=lambda j: (recall[j], precision[j], thresholds[j]))
    return float(thresholds[i])


def matrix(models, data):
    return np.column_stack([model.predict_proba(data[FEATURES])[:, 1] for model in models.values()])


def combine(models, stack, data):
    scores = matrix(models, data)
    result = dict(zip(models, scores.T))
    result['Soft voting'] = scores.mean(axis=1)
    result['Stacking'] = stack.predict_proba(scores)[:, 1]
    return result


def run(source, folder):
    train, meta, val, test = strict_feature_parts(prepare(pd.read_csv(source)), [.6,.7,.8])
    models = candidates()
    del models['Random Forest']
    params = json.loads((folder/'params.json').read_text())
    models['Forêt optimisée'] = RandomForestClassifier(**params, random_state=42, n_jobs=6)
    for name, model in models.items():
        print('Fitting',name,flush=True)
        model.fit(train[FEATURES], train.Class)
    stack = LogisticRegression(class_weight='balanced', max_iter=1000)
    stack.fit(matrix(models, meta), meta.Class)
    baseline = FraudPredictor()
    valid = combine(models, stack, val)
    valid['Forêt active'] = baseline.scores(val[FEATURES])
    limits = {'Forêt active':float(baseline.threshold)}
    results = {}
    for name, scores in valid.items():
        threshold = limits.get(name, choose_threshold(val.Class,scores))
        if threshold is None:
            continue
        limits[name] = threshold
        results[name] = dict(threshold=threshold,validation=measure(val.Class,scores,threshold))
    eligible = [k for k in results if k!='Forêt active' and results[k]['validation']['precision']>=.85]
    selected = max(eligible,key=lambda k:tuple(results[k]['validation'][m] for m in ['recall','precision','ap']),default=None)
    print('Locked before test',selected,limits,flush=True)
    report = dict(selected=selected, models=results, rows=[len(d) for d in (train,meta,val,test)],
                  frauds=[int(d.Class.sum()) for d in (train,meta,val,test)], params=params)
    (folder/'selection.json').write_text(json.dumps(report,indent=2))
    if selected:
        bundle = dict(name=selected, threshold=limits[selected], features=FEATURES)
        if selected in models:
            bundle['model']=models[selected]
        else:
            bundle.update(models=models, stack=stack if selected=='Stacking' else None)
        joblib.dump(bundle,folder/'challenger.joblib',compress=3)
    final = combine(models, stack, test)
    final['Forêt active'] = baseline.scores(test[FEATURES])
    missed = (test.Class.to_numpy()==1) & (final['Forêt active']<baseline.threshold)
    for name, entry in results.items():
        scores = final[name]
        entry['test'] = measure(test.Class, scores, limits[name])
        entry['recovered'] = int((missed & (scores>=limits[name])).sum())
        entry['lost'] = int(((~missed) & (test.Class.to_numpy()==1) & (scores<limits[name])).sum())
        print(name, entry['test'],flush=True)
    (folder/'study.json').write_text(json.dumps(report,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('source')
    parser.add_argument('folder',type=Path)
    args=parser.parse_args()
    run(args.source,args.folder)
