"""Audit the deployed forest. Never feed audit results into fitting."""
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
import shap
from ml.inference.predictor import FraudPredictor
from ml.preprocessing.data import clean, load_raw, chronological_split


def audit(source, folder):
    folder.mkdir(exist_ok=True,parents=True)
    _, validation, test = chronological_split(clean(load_raw(source)))
    forest = FraudPredictor()
    scores = forest.scores(test[forest.features])
    truth = test.Class.to_numpy().astype(bool)
    flagged = scores >= forest.threshold
    fn = truth & ~flagged
    x = test.loc[truth, forest.features]
    explainer = shap.TreeExplainer(forest.model)
    contributions = np.asarray(explainer.shap_values(x))[:,:,1]
    base = float(explainer.expected_value[1])
    np.testing.assert_allclose(base+contributions.sum(axis=1), scores[truth], atol=1e-6)
    missed = ~flagged[truth]
    rows = []
    for i in np.flatnonzero(missed):
        score = scores[truth][i]
        row = contributions[i]
        rows.append(dict(line=int(np.flatnonzero(truth)[i]+1), score=float(score),
            negatives_above=int((~truth & (scores>=score)).sum()),
            contributions={key:float(value) for key,value in zip(forest.features,row)}))
    rows.sort(key=lambda row: -row['score'])
    contrast = pd.DataFrame({'missed':contributions[missed].mean(axis=0),
        'detected':contributions[~missed].mean(axis=0)},index=forest.features)
    contrast['difference']=contrast.detected-contrast.missed
    contrast.sort_values('difference',ascending=False).to_csv(folder/'shap.csv')
    report = dict(n=len(test), base=base, threshold=forest.threshold, model_sha=forest.sha256,
                  tp=int((truth & flagged).sum()), fp=int((~truth & flagged).sum()),
                  median_missed=float(np.median(scores[fn])), median_detected=float(np.median(scores[truth & flagged])),
                  cases=rows)
    (folder/'audit.json').write_text(json.dumps(report,indent=2))
    print(len(rows), report['median_missed'],report['median_detected'])
    print(contrast.nlargest(5,'difference'))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('source')
    parser.add_argument('folder',type=Path)
    args=parser.parse_args()
    audit(args.source,args.folder)
