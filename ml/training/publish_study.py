"""Build a static, aggregate-only dashboard with local SHAP explanations."""
import json
from pathlib import Path
import pandas as pd
import numpy as np
from ml.config import ROOT
from ml.inference.integrity import verify
from ml.config import MODEL_PATH


def build():
    folder = ROOT/'reports/study'
    audit = json.loads((folder/'audit.json').read_text())
    assert audit['model_sha']==verify(MODEL_PATH)
    study = json.loads((folder/'study.json').read_text())
    scores = pd.read_csv(ROOT/'reports/retraining_retrospective/test_scores.csv')
    assert len(scores)==audit['n']
    cutoffs = np.arange(1001)/1000
    def counts(label):
        values = np.sort(scores.loc[scores.y==label,'historical_score'].to_numpy())
        return len(values)-np.searchsorted(values,cutoffs,side='left')
    curve = np.column_stack([counts(1),counts(0)]).tolist()
    assert curve[350]==[audit['tp'],audit['fp']]
    payload = json.dumps(dict(study=study,audit=audit,curve=curve),allow_nan=False)
    for tree in ['public','dist']:
        (ROOT/'apps/web'/tree/'operations/study.json').write_text(payload,encoding='utf8')


if __name__=='__main__':
    build()
