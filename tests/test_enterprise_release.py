from fastapi.testclient import TestClient
from apps.api.app.main import app
from apps.api.app import config
from ml import config as ml_config
from ml.inference.predictor import FraudPredictor
from sklearn.exceptions import InconsistentVersionWarning
import sklearn,joblib,pytest
from test_banking_profile import bank,account,login


def test_banking_pages_and_roles(bank):
    c=TestClient(app)
    for path in ('/command','/forest','/operations/index.html','/cinema/index.html'):
        assert c.get(path,follow_redirects=False).status_code==303
    secret=account('release.analyst','fraud_analyst',bank)
    r=login(c,'release.analyst',secret,bank);assert r.status_code==200
    for path in ('/command','/forest','/operations/index.html','/analyse.html'):
        assert c.get(path,follow_redirects=False).status_code==200
    assert c.get('/cinema/index.html').status_code==404
    assert c.get('/account-recovery/index.html').status_code==404
    assert c.get('/api/v1/admin/users').status_code==403
    assert c.get('/api/v1/profile').json()['mfa_required']
    assert c.get('/api/v1/profile').json()['demo_enabled'] is False


def test_model_version_gate(monkeypatch):
    with __import__('warnings').catch_warnings():
        __import__('warnings').simplefilter('ignore',InconsistentVersionWarning)
        version=joblib.load(ml_config.MODEL_PATH)['sklearn']
    if version==sklearn.__version__:pytest.skip('Exact training environment; mismatch unavailable')
    monkeypatch.setenv('SENTINEL_ENV','production')
    with pytest.raises((InconsistentVersionWarning,RuntimeError)):FraudPredictor()
