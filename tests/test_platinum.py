import numpy as np
import pytest
from concurrent.futures import ThreadPoolExecutor
from ml.evaluation.business import operating_points, business_policy
from apps.api.app.security import local_secret, RateLimiter
from fastapi.testclient import TestClient
from apps.api.app.main import app


def test_local_key_atomic_and_persistent(tmp_path):
    p=tmp_path/'.secret_key'
    with ThreadPoolExecutor(max_workers=8) as pool:
        keys=list(pool.map(lambda _:local_secret(p),range(20)))
    assert len(set(keys))==1 and len(keys[0])>=32
    assert list(tmp_path.iterdir())==[p]
    p.write_text('broken')
    with pytest.raises(RuntimeError):local_secret(p)


def test_limiter_bounded_and_expiry(monkeypatch):
    import apps.api.app.security as sec
    clock=[0.0];monkeypatch.setattr(sec.time,'monotonic',lambda:clock[0]);l=RateLimiter(2)
    assert l.allow('a',1,10) and not l.allow('a',1,10)
    assert l.allow('b',1,10) and not l.allow('c',1,10)
    clock[0]=31
    assert l.allow('c',1,10) and len(l.hits)==1


def test_tied_thresholds_and_capacity():
    y=[0,1,1,0];s=[.9,.8,.8,.2];a=[2,30,70,4]
    p=operating_points(y,s,a)
    assert list(p['alerts'])==[0,1,3,4]
    r=business_policy(y,s,a,.8,1,10,1,2)
    assert r['recommended']['no_alerts'] and r['recommended']['fn']==2
    assert r['official']['tp']==2 and not r['official']['within_capacity']
    r=business_policy(y,s,a,.8,1,10,1,3)
    assert r['recommended']['threshold']==.8 and r['recommended']['hypothetical_cost']==3


def test_exact_points_match_bruteforce():
    rng=np.random.default_rng(42);y=rng.integers(0,2,100);s=np.round(rng.random(100),1);a=rng.random(100)*50
    p=operating_points(y,s,a)
    for i,t in enumerate(p['threshold']):
        mask=s>=t
        assert p['alerts'][i]==mask.sum()
        assert p['fp'][i]==((y==0)&mask).sum()
        assert p['missed_amount'][i]==pytest.approx(a[(y==1)&~mask].sum())


def test_policy_api_auth_capacity_and_bad_inputs(client):
    assert TestClient(app).get('/api/v1/operations/business-policy').status_code==401
    r=client.get('/api/v1/operations/business-policy?capacity=0').json()
    assert r['recommended']['alerts']==0 and not r['active_model_changed']
    assert r['rows']>0 and len(r['curve'])<=123
    assert client.get('/api/v1/operations/business-policy?loss_fraction=2').status_code==422


def test_exact_f2_for_tiny_calibrated_scores():
    from ml.training.train_platinum import exact_f2_threshold
    assert exact_f2_threshold([0,0,1,1],[.0001,.0002,.001,.002])==.001

def test_prebuilt_platinum_assets_match_source():
    from ml.config import ROOT
    for name in ('index.html','operations.css','platinum.js'):
        assert (ROOT/'apps/web/public/operations'/name).read_bytes()==(ROOT/'apps/web/dist/operations'/name).read_bytes()
