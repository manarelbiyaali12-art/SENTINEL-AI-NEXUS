import csv, io, json
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, func
from apps.api.app.main import app
from apps.api.app.database import Alert, SessionLocal
from apps.api.app import config
from ml import config as ml_config
from ml.training.selection import prepare,temporal_parts,temporal_folds
from ml.evaluation.metrics import threshold_metrics

@pytest.fixture
def labelled(service):
    f=service.demo.groupby('Class').head(3)[service.predictor.features+['Class']]
    return f

def test_public_routes_exclude_learning(lifespan_app):
    c=TestClient(app)
    for p in ['/university/index.html','/academy','/media/old.mp4','/demo','/exam']:
        assert c.get(p).status_code==404
    assert c.get('/operations/index.html',follow_redirects=False).status_code==303
    assert c.get('/api/v1/operations/model').status_code==401

def test_real_replay_evaluation_matches_predictions(as_role,service):
    r=as_role('viewer').get('/api/v1/operations/model'); assert r.status_code==200,r.text
    d=r.json();assert d['trees']==150
    y=service.demo.Class.to_numpy();s=service.predictor.scores(service.demo)
    expected=threshold_metrics(y,s,service.predictor.threshold)
    assert d['replay']['metrics']=={**d['replay']['metrics'],**expected}
    assert d['replay']['rows']==len(y) and d['candidate_promoted'] is False

def test_labelled_csv_and_permissions(as_role,labelled,service):
    f=labelled.to_csv(index=False).encode();url='/api/v1/operations/evaluate'
    r=as_role('fraud_analyst').post(url,files={'file':('labelled.csv',f,'text/csv')});assert r.status_code==200,r.text
    d=r.json();assert d['rows']==len(labelled); assert d['frauds']==int(labelled.Class.sum())
    assert d['metrics']['tp']+d['metrics']['fn']==d['frauds']
    assert d['metrics']['tp']+d['metrics']['tn']+d['metrics']['fp']+d['metrics']['fn']==len(labelled)
    assert as_role('viewer').post(url,files={'file':('x.csv',f)}).status_code==403
    bad=labelled.copy();bad.iloc[0,bad.columns.get_loc('Class')]=2
    assert as_role('fraud_analyst').post(url,files={'file':('x.csv',bad.to_csv(index=False).encode())}).status_code==422
    c=as_role('fraud_analyst');csrf=c.headers.pop('X-CSRF-Token')
    try:assert c.post(url,files={'file':('x.csv',f)}).status_code==403
    finally:c.headers['X-CSRF-Token']=csrf

def test_single_class_eval_reports_undefined_ranking(as_role,labelled):
    f=labelled[labelled.Class==0].to_csv(index=False).encode();r=as_role('fraud_analyst').post('/api/v1/operations/evaluate',files={'file':('x.csv',f)});assert r.status_code==200
    assert r.json()['metrics']['average_precision'] is None and r.json()['metrics']['roc_auc'] is None

def test_readonly_replay_cannot_create_alert(as_role,service):
    i=next(i for i in range(len(service.demo)) if service.demo_scores[i]>=service.predictor.threshold)
    with SessionLocal() as s: before=s.scalar(select(func.count()).select_from(Alert))
    c=as_role('viewer');r=c.get(f'/api/v1/stream?start={i}&limit=1&speed=10');assert r.status_code==200
    assert 'alert_id' not in r.text
    with SessionLocal() as s: assert s.scalar(select(func.count()).select_from(Alert))==before

def test_temporal_groups_and_no_target_leakage():
    # Synthetic unit-test fixture, NOT a new trained fraud model.
    n=400;df=pd.DataFrame({k:np.arange(n)*.001 for k in ml_config.FEATURES});df['Time']=np.arange(n)//4;df['Class']=np.arange(n)%2
    df=pd.concat([df,df.iloc[:2]],ignore_index=True);data=prepare(df);assert len(data)==n
    parts=temporal_parts(data,[.6,.7,.8]);assert all(a.Time.max()<b.Time.min() for a,b in zip(parts,parts[1:]))
    for a,b in temporal_folds(parts[0]):assert a.Time.max()<b.Time.min()
    bad=df.copy();bad.iloc[-1,bad.columns.get_loc('Class')]=1-bad.iloc[-1].Class
    with pytest.raises(ValueError,match='Conflicting'):prepare(bad)
    assert 'Class' not in ml_config.FEATURES and 'Time' not in ml_config.FEATURES

def test_mfa_invalid_code_does_not_enable(lifespan_app):
    from apps.api.app.database import User
    from apps.api.app.security import hash_password
    from apps.api.app import totp
    with SessionLocal() as s:
        s.add(User(username='rc1.personal',password_hash=hash_password('TestOnly-Sentinel-934'),role='viewer'));s.commit()
    c=TestClient(app);r=c.post('/api/v1/auth/login',json={'username':'rc1.personal','password':'TestOnly-Sentinel-934'});assert r.status_code==200
    c.headers['X-CSRF-Token']=r.json()['csrf'];secret=c.post('/api/v1/auth/mfa/setup').json()['secret']
    bad=next(f'{i:06d}' for i in range(10) if totp.match_step(secret,f'{i:06d}') is None)
    assert c.post('/api/v1/auth/mfa/enable',json={'code':bad}).status_code==422
    assert c.get('/api/v1/auth/me').json()['user']['mfa_enabled'] is False
