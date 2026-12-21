"""New RC2 integration tests; no training or model promotion."""
import json
import numpy as np
import pandas as pd
import pytest
from ml import config
from ml.inference import integrity
from ml.evaluation import metrics as M

@pytest.mark.parametrize('name',['strict','retrospective'])
def test_packaged_candidate_provenance_and_prediction(name,as_role,service):
    p=config.MODEL_PATH.parent/'candidates'/f'{name}_forest.joblib'
    meta=json.loads((config.REPORTS/f'retraining_{name}'/'candidate_report.json').read_text(encoding='utf-8'))
    assert integrity.verify(p)==meta['model_sha256']
    c=as_role('fraud_analyst')
    report=c.get(f'/api/v1/operations/retraining?candidate={name}').json()
    assert report['strict_feature_dedup']==(name=='strict')
    r=c.get(f'/api/v1/operations/retraining/compare?tx_id=TX-00001&candidate={name}')
    assert r.status_code==200 and r.json()['candidate_name']==name
    assert r.json()['active']['model_version']==service.predictor.version
    assert r.json()['candidate']['model_version']!=service.predictor.version
    scores=pd.read_csv(config.REPORTS/f'retraining_{name}'/'test_scores.csv')
    assert np.isclose(M.ranking_metrics(scores.y,scores.score)['average_precision'],report['test']['average_precision'])
    assert np.isclose(M.ranking_metrics(scores.y,scores.historical_score)['average_precision'],report['historical_test']['average_precision'])


def test_fused_permissions_and_reject_unknown_candidates(as_role):
    v=as_role('viewer');c=as_role('fraud_analyst')
    assert v.get('/api/v1/operations/retraining?candidate=retrospective').status_code==200
    assert v.get('/api/v1/operations/retraining/compare?tx_id=TX-00001&candidate=retrospective').status_code==403
    assert c.get('/api/v1/operations/retraining?candidate=unknown').status_code==422
    assert c.get('/api/v1/operations/retraining/compare?tx_id=TX-00001&candidate=unknown').status_code==422
    assert c.get('/api/v1/operations/business-policy?capacity=0').json()['recommended']['alerts']==0
    assert c.get('/api/v1/operations/diagnostics').status_code==200


def test_fused_frontend_and_cinema(as_role):
    root=config.ROOT
    for f in ('index.html','operations.js','operations.css','diagnostics.js','platinum.js'):
        assert (root/'apps/web/public/operations'/f).read_bytes()==(root/'apps/web/dist/operations'/f).read_bytes()
    s=(root/'apps/web/dist/operations/index.html').read_text(encoding='utf-8')
    for id in ('realDataPanel','candidateChoice','retrainKpis','validationDiagnostic','policySimulator'):
        assert s.count('id="'+id+'"')==1
    c=as_role('fraud_analyst');assert c.get('/operations/index.html').status_code==200
    assert not (root/'cinema').exists()
    assert c.get('/cinema/index.html').status_code == 404
    assert c.get('/analyse.html').status_code == 200


def test_strict_feature_parts_no_overlap():
    from ml.training.selection import strict_feature_parts
    x=pd.DataFrame(np.random.default_rng(42).normal(size=(100,29)),columns=config.FEATURES)
    x['Amount']=x.Amount.abs();x['Time']=range(100);x['Class']=np.arange(100)%2
    x.loc[75,config.FEATURES]=x.loc[0,config.FEATURES].values
    parts=strict_feature_parts(x,[.6,.7,.8]);assert sum(map(len,parts))==99
    hashes=[set(pd.util.hash_pandas_object(p[config.FEATURES],index=False)) for p in parts]
    assert all(not a&b for i,a in enumerate(hashes) for b in hashes[i+1:])

