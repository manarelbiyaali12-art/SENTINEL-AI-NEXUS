"""Banking contract: SQLite integration tests, not a PostgreSQL/TLS deployment."""
import time
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from apps.api.app import config, totp
from apps.api.app.database import SessionLocal, User, SessionRow
from apps.api.app.main import app
from apps.api.app.security import hash_password, hash_token, limiter
from scripts.bank_account import provision

PW = 'Test-Only-Banking-72'

def otp(secret, step):
    return totp.primitive(secret).generate(step*30).decode()

@pytest.fixture
def bank(lifespan_app, monkeypatch):
    monkeypatch.setattr(config, 'ENV', 'banking')
    step = int(time.time()//30)
    monkeypatch.setattr(totp.time, 'time', lambda: step*30+2)
    return step

def account(name, role, step):
    secret=totp.new_secret()
    provision(name, role, PW, secret, otp(secret,step-1))
    return secret

def login(c, name, secret, step, **extra):
    return c.post('/api/v1/auth/login',json={'username':name,'password':PW,'totp':otp(secret,step),**extra})

def test_named_mfa_and_replay(bank):
    secret=account('bank.analyst','fraud_analyst',bank)
    c=TestClient(app)
    assert c.post('/api/v1/auth/demo',json={'role':'fraud_analyst'}).status_code==403
    assert c.post('/api/v1/auth/login',json={'username':'bank.analyst','password':PW}).status_code==401
    assert c.get('/api/v1/auth/me').status_code==401
    r=login(c,'bank.analyst',secret,bank);assert r.status_code==200,r.text
    assert c.get('/api/v1/admin/users').status_code==403
    assert c.get('/api/v1/auth/me').json()['user']['mfa_enabled'] is True
    assert login(TestClient(app),'bank.analyst',secret,bank).status_code==401
    assert c.post('/api/v1/auth/logout',headers={'X-CSRF-Token':r.json()['csrf']}).status_code==200
    assert c.get('/api/v1/auth/me').status_code==401

def test_no_mfa_no_login(bank):
    with SessionLocal() as s:
        s.add(User(username='bank.unenrolled',role='viewer',password_hash=hash_password(PW)));s.commit()
    c=TestClient(app)
    assert c.post('/api/v1/auth/login',json={'username':'bank.unenrolled','password':PW}).status_code==401
    assert c.post('/api/v1/auth/login',json={'username':'admin.demo','password':'Sentinel-Demo-2026'}).status_code==401
    assert c.get('/api/v1/auth/me').status_code==401
    assert c.get('/account-recovery/index.html').status_code==404

@pytest.mark.parametrize('name,role,password',[('foo.demo','viewer',PW),('admin','administrator',PW),('bank.student','student',PW),('bank.short','viewer','ShortPass1')])
def test_invalid_provisioning(bank,name,role,password):
    secret=totp.new_secret()
    with pytest.raises(Exception):provision(name,role,password,secret,otp(secret,bank))

def test_admin_and_rotation(bank):
    secret=account('bank.adminperson','administrator',bank)
    c=TestClient(app);r=login(c,'bank.adminperson',secret,bank);assert r.status_code==200
    headers={'X-CSRF-Token':r.json()['csrf']}
    assert c.get('/api/v1/admin/users').status_code==200
    assert c.post('/api/v1/admin/users',headers=headers,json={'username':'bank.created','role':'viewer','password':PW}).status_code==403
    assert c.post('/api/v1/auth/reauth',headers=headers,json={'password':PW}).status_code==403
    assert c.post('/api/v1/auth/reauth',headers=headers,json={'password':PW,'totp':otp(secret,bank+1)}).status_code==200
    new_secret=totp.new_secret();provision('bank.adminperson','administrator',PW,new_secret,otp(new_secret,bank-1),rotate=True)
    assert c.get('/api/v1/auth/me').status_code==401
    assert login(TestClient(app),'bank.adminperson',new_secret,bank).status_code==200

def test_legacy_password_session_blocked(bank):
    secret=account('bank.legacy','viewer',bank)
    c=TestClient(app);r=login(c,'bank.legacy',secret,bank);assert r.status_code==200
    with SessionLocal() as s:
        row=s.scalar(select(SessionRow).where(SessionRow.token_hash==hash_token(c.cookies.get('sentinel_session'))))
        row.mfa_verified=False;s.commit()
    assert c.get('/api/v1/auth/me').status_code==401


def test_prediction_requires_banking_session(bank):
    c=TestClient(app)
    assert c.post('/api/v1/predict',json={}).status_code in (401,403)
    secret=account('bank.predictor','fraud_analyst',bank)
    r=login(c,'bank.predictor',secret,bank); assert r.status_code==200
    feature=c.get('/api/v1/transactions/TX-00001').json()['features']
    assert c.post('/api/v1/predict',json=feature).status_code==403
    response=c.post('/api/v1/predict',json=feature,headers={'X-CSRF-Token':r.json()['csrf']})
    assert response.status_code==200,response.text
    assert 0 <= response.json()['score'] <= 1


def test_banking_names_and_last_eligible_admin(bank):
    from apps.api.app.routes.auth import last_admin
    assert not config.professional_username('Admin')
    assert not config.professional_username('User.DEMO')
    with SessionLocal() as s:
        admins=s.scalars(select(User).where(User.role=='administrator',User.active.is_(True),User.is_demo.is_(False),User.totp_enabled.is_(True))).all()
        # Legacy demo administrators and unenrolled accounts must not count as alternatives.
        s.add(User(username='bank.oldadmin',role='administrator',password_hash=hash_password(PW)));s.commit()
        if not admins: assert last_admin(s,-1)
        else: assert not last_admin(s,-1)
