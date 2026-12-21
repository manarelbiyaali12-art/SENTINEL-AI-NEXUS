from fastapi.testclient import TestClient
from apps.api.app.main import app
from apps.api.app import config, middleware
from apps.api.app.database import SessionLocal, User
from apps.api.app.security import hash_password
from scripts.production_env import valid_domain

def test_recovery_ui_assets(lifespan_app):
    c=TestClient(app)
    for path in ('/account-recovery/index.html','/account-recovery/recovery.js','/account-recovery/recovery.css'):
        r=c.get(path); assert r.status_code==200 and r.headers.get('Content-Security-Policy')
    assert 'recovery' in c.get('/account-recovery/recovery.js').text

def test_production_security_contract(lifespan_app,monkeypatch):
    # HTTP contract only; SQLite fixture with production flags, NOT a real PostgreSQL deployment.
    from apps.api.app import main
    monkeypatch.setattr(config,'PRODUCTION',True);monkeypatch.setattr(middleware,'PRODUCTION',True);monkeypatch.setattr(main,'PRODUCTION',True)
    from apps.api.app import totp
    from apps.api.app.security import encrypt
    import time
    secret = totp.new_secret()
    step = int(time.time() // 30)
    monkeypatch.setattr(totp.time, 'time', lambda: step * 30 + 2)
    with SessionLocal() as s:
        s.add(User(username='tls.qa',password_hash=hash_password('Test-Only-Password-428'),role='viewer',
                   totp_enabled=True,totp_secret_enc=encrypt(secret)));s.commit()
    c=TestClient(app,base_url='https://sentinel.example.test')
    credentials={'username':'tls.qa','password':'Test-Only-Password-428'}
    assert c.post('/api/v1/auth/login',json=credentials).status_code==401
    r=c.post('/api/v1/auth/login',json={**credentials,'totp':totp.primitive(secret).generate(step*30).decode()});assert r.status_code==200
    cookie=r.headers['set-cookie'].lower();assert 'secure' in cookie and 'httponly' in cookie and 'samesite=strict' in cookie
    assert r.headers['strict-transport-security'].startswith('max-age=')
    assert c.get('/api/v1/auth/me').status_code==200
    assert c.post('/api/v1/auth/logout').status_code==403
    assert c.post('/api/v1/auth/logout',headers={'X-CSRF-Token':r.json()['csrf']}).status_code==200
    assert c.get('/api/v1/auth/me').status_code==401
    assert c.post('/api/v1/auth/demo',json={'role':'viewer'}).status_code==403

def test_domain_validation():
    assert valid_domain('sentinel.example.com')
    for d in ('localhost','bad host.com','-invalid.com','example.invalid','https://host.com','example.com:443'):
        assert not valid_domain(d)
