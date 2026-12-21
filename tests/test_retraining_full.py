import json
import numpy as np
from ml import config
from fastapi.testclient import TestClient
from apps.api.app.main import app
from ml.inference.predictor import FraudPredictor
from ml.evaluation import metrics as M

def test_retraining_protected(lifespan_app):
    c=TestClient(app)
    assert c.get('/api/v1/operations/retraining').status_code==401
    assert c.get('/api/v1/operations/retraining/compare?tx_id=TX-00001').status_code==401

def test_strict_report_and_scores(as_role):
    r=as_role('viewer').get('/api/v1/operations/retraining');assert r.status_code==200
    d=r.json();assert d['raw_rows']==284807 and d['raw_frauds']==492
    assert d['strict_feature_dedup'] and all(x==0 for x in d['feature_hash_overlap'].values())
    assert len(d['trials'])==7
    assert d['splits']['train']['last']<d['splits']['validation']['first']<d['splits']['test']['first']

def test_candidate_real_inference_and_rbac(as_role,service):
    assert as_role('viewer').get('/api/v1/operations/retraining/compare?tx_id=TX-00001').status_code==403
    c=as_role('fraud_analyst');r=c.get('/api/v1/operations/retraining/compare?tx_id=TX-00001');assert r.status_code==200
    d=r.json();p=FraudPredictor(config.MODEL_PATH.parent/'candidates'/'strict_forest.joblib')
    assert len(p.model.estimators_)==150 and d['candidate']['model_version']!=d['active']['model_version']
    assert np.isclose(d['candidate']['score'],p.predict_one(service.features_of('TX-00001'))['score'])
    assert c.get('/api/v1/operations/retraining/compare?tx_id=unknown').status_code==404

def test_strict_scores_reproduce_metrics():
    import pandas as pd
    d=json.loads((config.REPORTS/'retraining_strict.json').read_text());v=pd.read_csv(config.REPORTS/'retraining_strict'/'test_scores.csv')
    assert len(v)==d['splits']['test']['rows']
    assert np.isclose(M.ranking_metrics(v.y,v.score)['average_precision'],d['test']['average_precision'])
    assert M.threshold_metrics(v.y,v.score,d['test']['threshold'])['tp']==d['test']['tp']
