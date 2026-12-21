"""Sécurité 4.0 : comptes de démonstration, cycle de vie des sessions, réauthentification, nouveaux rôles, MFA de secours."""
from tests.otp_reference import code_at
import time
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update

from apps.api.app import config
from apps.api.app.database import SessionLocal, SessionRow, User
from apps.api.app.main import app
from apps.api.app.seed import retire_demo_accounts
from apps.api.app.security import limiter
from tests.conftest import PASSWORD, logged_in

V1 = "/api/v1"
STRONG = "Correct-Horse-2026"


def anon() -> TestClient:
    limiter.reset()
    return TestClient(app)


def login(username: str, password: str, **extra) -> TestClient:
    c = anon()
    r = c.post(f"{V1}/auth/login", json={"username": username, "password": password, **extra})
    assert r.status_code == 200, r.text
    c.headers["X-CSRF-Token"] = r.json()["csrf"]
    return c


def token_hash_of(c: TestClient) -> str:
    from apps.api.app.security import COOKIE, hash_token
    return hash_token(c.cookies[COOKIE])


def make_user(admin: TestClient, name: str, role: str) -> str:
    r = admin.post(f"{V1}/admin/users", json={"username": name, "password": STRONG, "role": role})
    assert r.status_code == 201, r.text
    return STRONG


def edit_session(c: TestClient, **values):
    with SessionLocal() as s:
        s.execute(update(SessionRow).where(SessionRow.token_hash == token_hash_of(c)).values(**values))
        s.commit()


# ---------- cycle de vie des sessions ----------
def test_idle_timeout_revokes_session(lifespan_app):
    c = logged_in("viewer")
    assert c.get(f"{V1}/auth/me").status_code == 200
    edit_session(c, last_seen="2000-01-01T00:00:00+00:00")
    assert c.get(f"{V1}/auth/me").status_code == 401
    edit_session(c, last_seen="")  # la session est révoquée définitivement, pas seulement refusée
    assert c.get(f"{V1}/auth/me").status_code == 401


def test_absolute_lifetime_is_enforced(lifespan_app):
    c = logged_in("viewer")
    edit_session(c, expires_at="2000-01-01T00:00:00+00:00")
    assert c.get(f"{V1}/auth/me").status_code == 401


def test_login_rotates_session_and_revokes_presented_cookie(lifespan_app):
    c = logged_in("viewer")
    old = token_hash_of(c)
    r = c.post(f"{V1}/auth/login", json={"username": "viewer.demo", "password": PASSWORD})
    assert r.status_code == 200 and token_hash_of(c) != old
    with SessionLocal() as s:
        assert s.scalar(select(SessionRow.revoked).where(SessionRow.token_hash == old)) is True


def test_passwordless_entry_is_disabled(lifespan_app):
    c = anon()
    r = c.post(f"{V1}/auth/demo", json={"role": "fraud_analyst"})
    assert r.status_code == 403 and not c.cookies
    assert c.get(f"{V1}/auth/me").status_code == 401


# ---------- comptes de démonstration et changement de profil ----------
def test_switching_to_production_blocks_old_demo_sessions_and_demo_login(lifespan_app, monkeypatch):
    c = anon()
    assert c.post(f"{V1}/auth/demo", json={"role": "viewer"}).status_code == 403
    pw = logged_in("viewer")  # session ouverte par mot de passe sur un compte is_demo
    assert c.get(f"{V1}/auth/me").status_code == 401
    monkeypatch.setattr(config, "PRODUCTION", True)
    assert c.get(f"{V1}/auth/me").status_code == 401          # ancienne session démo
    assert pw.get(f"{V1}/auth/me").status_code == 401          # compte démo : aucune session valide en production
    assert anon().post(f"{V1}/auth/demo", json={"role": "viewer"}).status_code == 403
    assert anon().post(f"{V1}/auth/login", json={"username": "viewer.demo", "password": PASSWORD}).status_code == 401


def test_retire_demo_accounts_deactivates_and_revokes():
    with SessionLocal() as s:  # préparation : un compte démo temporaire et sa session
        s.add(User(username="tmp.demo", password_hash="x", role="viewer", is_demo=True))
        s.commit()
    assert retire_demo_accounts() >= 1
    with SessionLocal() as s:
        assert s.scalar(select(User.active).where(User.username == "tmp.demo")) is False
        s.execute(update(User).where(User.is_demo.is_(True)).values(active=True))  # remet les comptes pour les autres tests
        s.execute(update(SessionRow).values(revoked=False))
        s.commit()


def test_demo_role_cannot_be_elevated_and_demo_cannot_reauth(lifespan_app):
    admin = logged_in("administrator")
    with SessionLocal() as s:
        uid = s.scalar(select(User.id).where(User.username == "viewer.demo"))
    admin_pw = admin.post(f"{V1}/auth/reauth", json={"password": PASSWORD})
    assert admin_pw.status_code == 403  # admin.demo est un compte démo : ne peut pas réauthentifier
    r = admin.patch(f"{V1}/admin/users/{uid}", json={"role": "administrator"})
    assert r.status_code in (403, 409)


# ---------- réauthentification ----------
def test_sensitive_operations_require_recent_reauth(lifespan_app):
    admin_c = logged_in("administrator")
    with SessionLocal() as s:  # un administrateur non démo, créé directement
        from apps.api.app.security import hash_password
        s.add(User(username="root.real", password_hash=hash_password(STRONG), role="administrator"))
        s.commit()
    root = login("root.real", STRONG)
    ok = root.post(f"{V1}/admin/users", json={"username": "reauth.user", "password": STRONG, "role": "viewer"})
    assert ok.status_code == 201  # session fraîche : l'ouverture compte comme confirmation
    edit_session(root, reauth_at="2000-01-01T00:00:00+00:00")
    stale = root.post(f"{V1}/admin/users", json={"username": "reauth.two", "password": STRONG, "role": "viewer"})
    assert stale.status_code == 403 and "réauthentification" in stale.json()["detail"].lower()
    assert root.post(f"{V1}/auth/reauth", json={"password": "mauvais"}).status_code == 403
    assert root.post(f"{V1}/auth/reauth", json={"password": STRONG}).status_code == 200
    again = root.post(f"{V1}/admin/users", json={"username": "reauth.two", "password": STRONG, "role": "viewer"})
    assert again.status_code == 201
    assert admin_c.get(f"{V1}/auth/me").status_code == 200


def test_role_change_revokes_open_sessions(lifespan_app):
    with SessionLocal() as s:
        from apps.api.app.security import hash_password
        s.add(User(username="root2.real", password_hash=hash_password(STRONG), role="administrator"))
        s.commit()
    root = login("root2.real", STRONG)
    make_user(root, "promo.user", "viewer")
    victim = login("promo.user", STRONG)
    with SessionLocal() as s:
        uid = s.scalar(select(User.id).where(User.username == "promo.user"))
    assert root.patch(f"{V1}/admin/users/{uid}", json={"role": "student"}).status_code == 200
    assert victim.get(f"{V1}/auth/me").status_code == 401


# ---------- nouveaux rôles ----------
def test_student_is_separated_from_analyst_data(lifespan_app):
    st = logged_in("student")
    assert st.get(f"{V1}/alerts").status_code == 403
    assert st.post(f"{V1}/predict", json={"features": {}}).status_code in (403, 422)
    me = st.get(f"{V1}/auth/me").json()["user"]
    assert "academy:use" not in me["permissions"] and "alerts:read" not in me["permissions"]


def test_guest_is_read_only_and_ml_engineer_cannot_decide_alerts(lifespan_app):
    guest, ml = logged_in("demo_guest"), logged_in("ml_engineer")
    assert guest.get(f"{V1}/alerts").status_code == 200
    assert guest.post(f"{V1}/alerts", json={"transaction_id": "TX-00001"}).status_code == 403
    assert ml.get(f"{V1}/monitoring").status_code == 200
    assert ml.patch(f"{V1}/alerts/1", json={"status": "assigned"}).status_code == 403
    assert ml.get(f"{V1}/admin/users").status_code == 403


def test_security_officer_reads_security_but_manages_no_account(lifespan_app):
    so = logged_in("security_officer")
    assert so.get(f"{V1}/admin/security").status_code == 200
    assert so.get(f"{V1}/admin/audit/verify").status_code == 200
    assert so.get(f"{V1}/admin/users").status_code == 403
    assert so.post(f"{V1}/admin/users", json={"username": "x.user", "password": STRONG, "role": "viewer"}).status_code == 403


def test_no_role_except_administrator_can_manage_users():
    from apps.api.app.permissions import PERMISSIONS
    assert [r for r, p in PERMISSIONS.items() if "users:manage" in p] == ["administrator"]
    assert all("alerts:work_any" not in p for r, p in PERMISSIONS.items() if r in ("student", "demo_guest", "ml_engineer", "security_officer"))


# ---------- MFA : codes de secours ----------
def test_recovery_codes_are_hashed_single_use(lifespan_app):
    with SessionLocal() as s:
        from apps.api.app.security import hash_password
        s.add(User(username="mfa4.user", password_hash=hash_password(STRONG), role="viewer"))
        s.commit()
    c = login("mfa4.user", STRONG)
    secret = c.post(f"{V1}/auth/mfa/setup").json()["secret"]
    r = c.post(f"{V1}/auth/mfa/enable", json={"code": code_at(secret)}).json()
    codes = r["recovery_codes"]
    assert len(codes) == 8 and len(set(codes)) == 8
    with SessionLocal() as s:
        stored = s.scalar(select(User.recovery_hashes).where(User.username == "mfa4.user"))
    assert all(code not in stored for code in codes)
    assert anon().post(f"{V1}/auth/login", json={"username": "mfa4.user", "password": STRONG, "recovery": codes[0]}).status_code == 200
    assert anon().post(f"{V1}/auth/login", json={"username": "mfa4.user", "password": STRONG, "recovery": codes[0]}).status_code == 401
    assert anon().post(f"{V1}/auth/login", json={"username": "mfa4.user", "password": STRONG, "recovery": "AAAA-BBBB-CCCC"}).status_code == 401


# ---------- taille des requêtes ----------
def test_oversized_request_is_rejected(lifespan_app):
    c = logged_in("fraud_analyst")
    r = c.post(f"{V1}/predict", content=b"x" * (config.MAX_BODY_BYTES + 10), headers={"Content-Type": "application/json"})
    assert r.status_code == 413
