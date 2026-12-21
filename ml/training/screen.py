"""Temporal screening on training data only. Refit on full training in study.py."""
import argparse
import json
from pathlib import Path
import pandas as pd
from sklearn.model_selection import RandomizedSearchCV
from sklearn.ensemble import RandomForestClassifier
from ml.training.selection import prepare, strict_feature_parts, temporal_folds
from ml.config import FEATURES

GRID = dict(n_estimators=[150,300,500], max_depth=[8,12,20,None],
            min_samples_leaf=[1,3,5,10], class_weight=['balanced','balanced_subsample'],
            max_features=['sqrt','log2'])

def run(source, folder):
    train = strict_feature_parts(prepare(pd.read_csv(source)), [.6,.7,.8])[0].reset_index(drop=True)
    splits = []
    for fit, hold in temporal_folds(train):
        # Uniform chronological subsample for screening, preserve every validation row.
        fit = fit.sample(n=15000, random_state=42).sort_index()
        assert fit.Time.max() < hold.Time.min() and fit.Class.nunique()==2
        splits.append((fit.index.to_numpy(), hold.index.to_numpy()))
    search = RandomizedSearchCV(RandomForestClassifier(random_state=42,n_jobs=6),
        GRID, n_iter=6, scoring='average_precision', cv=splits, random_state=42,
        refit=False, error_score='raise',verbose=2)
    search.fit(train[FEATURES],train.Class)
    folder.mkdir(exist_ok=True,parents=True)
    pd.DataFrame(search.cv_results_).to_csv(folder/'search.csv',index=False)
    (folder/'params.json').write_text(json.dumps(search.best_params_,indent=2))
    print(search.best_params_)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('source')
    parser.add_argument('folder',type=Path)
    args=parser.parse_args()
    run(args.source,args.folder)
