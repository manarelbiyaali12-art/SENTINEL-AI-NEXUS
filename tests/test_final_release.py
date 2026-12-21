import json
import numpy as np
import pandas as pd
import pytest
from ml import config
from ml.training.evaluate_candidate import verify_cohort
from ml.training.train_candidate import digest
from scripts.check_public import NoRedirect
from fastapi.testclient import TestClient
from apps.api.app.main import app

@pytest.fixture
def cohorts(tmp_path):
    def frame(seed,t):
        x=pd.DataFrame(np.random.default_rng(seed).normal(size=(10,29)),columns=config.FEATURES)
        x['Amount']=x.Amount.abs();x['Time']=np.arange(t,t+10);x['Class']=np.arange(10)%2;return x
    a,b=frame(1,0),frame(2,100);p=tmp_path/'reference.csv';a.to_csv(p,index=False);return a,b,p

def test_independent_cohort_ok(cohorts):
    a,b,p=cohorts;assert len(verify_cohort(a,b,digest(p),p))==10

def test_independent_cohort_duplicate_retimed(cohorts):
    a,b,p=cohorts;b.loc[0,config.FEATURES]=a.loc[1,config.FEATURES].values
    with pytest.raises(ValueError,match='overlap'):verify_cohort(a,b,digest(p),p)

def test_independent_cohort_hash(cohorts):
    a,b,p=cohorts
    with pytest.raises(ValueError,match='fingerprint'):verify_cohort(a,b,'0'*64,p)

def test_independent_cohort_wrong_time(cohorts):
    a,b,p=cohorts;b.Time-=100
    with pytest.raises(ValueError,match='later'):verify_cohort(a,b,digest(p),p)

def test_independent_cohort_single_class(cohorts):
    a,b,p=cohorts;b.Class=0
    with pytest.raises(ValueError,match='Both classes'):verify_cohort(a,b,digest(p),p)

def test_public_checker_preserves_redirect():
    assert NoRedirect().redirect_request(None,None,303,'',{},'/login') is None

@pytest.mark.parametrize('path',['/cinema/FUSION/SENTINEL_FUSION_TRAILER_FR.vtt','/cinema/FUSION/SENTINEL_FUSION_TRAILER_EN.vtt','/cinema/FUSION/SENTINEL_FUSION_TRAILER_ES.vtt','/cinema/FUSION/SENTINEL_FUSION_LINKEDIN.vtt'])
def test_protected_subtitle(as_role,path):
    assert TestClient(app).get(path,follow_redirects=False).status_code==303
    response=as_role('fraud_analyst').get(path);assert response.status_code==404 and not response.text.startswith('WEBVTT')
