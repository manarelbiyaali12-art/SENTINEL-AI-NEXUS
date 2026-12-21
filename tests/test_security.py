"""Sécurité : authentification, rôles, IDOR, CSRF, journal d'audit, limites, intégrité du modèle."""
from tests.otp_reference import code_at
import time
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from apps.api.app import audit, middleware
from apps.api.app.database import SessionLocal, engine
from apps.api.app.main import app
from tests.conftest import PASSWORD, USERS, logged_in

V1 = "/api/v1"
PROTECTED = [("GET", "/transactions"), ("GET", "/transactions/TX-00001"), ("GET", "/metrics"), ("GET", "/alerts"),
             ("GET", "/alerts/export.csv"), ("GET", "/stream?limit=1"), ("GET", "/forest/0?tx_id=TX-00001"),
             ("GET", "/explain/summary"), ("GET", "/admin/users"), ("GET", "/admin/audit"), ("GET", "/auth/me"),
             ("GET", "/threshold")]


def anonymous():
    return TestClient(app)


def new_user(admin, name, role="fraud_analyst", password="Correct-Horse-42"):
    r = admin.post(f"{V1}/admin/users", json={"username": name, "password": password, "role": role})
    assert r.status_code == 201, r.text
    return password


@pytest.mark.parametrize("method,path", PROTECTED)
def test_every_protected_route_requires_a_session(lifespan_app, method, path):
    assert anonymous().request(method, V1 + path).status_code == 401


def test_health_is_public_and_reveals_nothing_sensitive(lifespan_app):
    r = anonymous().get(f"{V1}/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}


def test_passwords_are_argon2id_and_tokens_are_hashed(as_role):
    with SessionLocal() as s:
        hashes = [h for (h,) in s.execute(text("SELECT password_hash FROM users"))]
        assert hashes and all(h.startswith("$argon2id$") for h in hashes)
        token = as_role("viewer").cookies.get("sentinel_session")
        stored = [h for (h,) in s.execute(text("SELECT token_hash FROM sessions"))]
        assert token not in stored and all(len(h) == 64 for h in stored)


def test_login_errors_do_not_reveal_which_accounts_exist(lifespan_app):
    c = anonymous()
    unknown = c.post(f"{V1}/auth/login", json={"username": "nobody", "password": "x" * 12})
    wrong = c.post(f"{V1}/auth/login", json={"username": "viewer.demo", "password": "x" * 12})
    assert unknown.status_code == wrong.status_code == 401 and unknown.json() == wrong.json()


def test_account_locks_after_repeated_failures(as_role):
    admin = as_role("administrator")
    new_user(admin, "lock.test")
    c = anonymous()
    for _ in range(5):
        assert c.post(f"{V1}/auth/login", json={"username": "lock.test", "password": "bad" * 5}).status_code == 401
    good = c.post(f"{V1}/auth/login", json={"username": "lock.test", "password": "Correct-Horse-42"})
    assert good.status_code == 423  # même avec le bon mot de passe pendant le verrouillage


def test_ip_rate_limit_on_login(lifespan_app, monkeypatch):
    monkeypatch.setattr("apps.api.app.routes.auth.config.LOGIN_LIMIT_PER_5_MIN", 3)
    c = anonymous()
    codes = [c.post(f"{V1}/auth/login", json={"username": "nobody", "password": "x" * 12}).status_code for _ in range(5)]
    assert codes[:3] == [401, 401, 401] and codes[3] == 429


def test_global_rate_limit(as_role, monkeypatch):
    monkeypatch.setattr(middleware, "RATE_LIMIT_PER_MINUTE", 5)
    c = as_role("viewer")
    codes = [c.get(f"{V1}/auth/me").status_code for _ in range(8)]
    assert 429 in codes and codes[0] == 200


def test_csrf_token_is_required_for_changes(lifespan_app):
    c = logged_in("risk_manager")
    del c.headers["X-CSRF-Token"]
    assert c.post(f"{V1}/alerts", json={"transaction_id": "TX-00001"}).status_code == 403
    c.headers["X-CSRF-Token"] = "wrong"
    assert c.post(f"{V1}/alerts", json={"transaction_id": "TX-00001"}).status_code == 403


def test_logout_revokes_the_session(lifespan_app):
    c = logged_in("viewer")
    cookie = c.cookies.get("sentinel_session")
    assert c.post(f"{V1}/auth/logout").status_code == 200
    stale = anonymous()
    stale.cookies.set("sentinel_session", cookie)
    assert stale.get(f"{V1}/auth/me").status_code == 401


def test_expired_session_is_refused(lifespan_app):
    c = logged_in("viewer")
    from apps.api.app.security import hash_token
    with engine.begin() as conn:
        conn.execute(text("UPDATE sessions SET expires_at='2000-01-01T00:00:00+00:00' WHERE token_hash=:h"),
                     {"h": hash_token(c.cookies.get("sentinel_session"))})
    assert c.get(f"{V1}/auth/me").status_code == 401


# rôle -> (action, code attendu). Les codes 403 prouvent que l'interdiction est appliquée côté serveur.
MATRIX = [
    ("viewer", "GET", "/alerts", 200), ("viewer", "GET", "/transactions", 200),
    ("viewer", "POST", "/predict", 403), ("viewer", "POST", "/alerts", 403), ("viewer", "GET", "/alerts/export.csv", 403),
    ("viewer", "GET", "/admin/audit", 403), ("viewer", "GET", "/admin/users", 403), ("viewer", "DELETE", "/alerts", 403),
    ("fraud_analyst", "POST", "/alerts", 200), ("fraud_analyst", "GET", "/alerts/export.csv", 403),
    ("fraud_analyst", "GET", "/admin/audit", 403), ("fraud_analyst", "GET", "/admin/security", 403),
    ("senior_analyst", "GET", "/alerts/export.csv", 200), ("senior_analyst", "GET", "/admin/audit", 403),
    ("risk_manager", "GET", "/admin/audit", 200), ("risk_manager", "GET", "/admin/users", 403),
    ("auditor", "GET", "/admin/audit", 200), ("auditor", "GET", "/admin/security", 200),
    ("auditor", "POST", "/alerts", 403), ("auditor", "POST", "/predict", 403), ("auditor", "GET", "/alerts/export.csv", 200),
    ("administrator", "GET", "/admin/users", 200), ("administrator", "POST", "/alerts", 403),
    ("administrator", "POST", "/predict", 403),
]


@pytest.mark.parametrize("role,method,path,expected", MATRIX)
def test_permission_matrix(as_role, role, method, path, expected):
    c = as_role(role)
    body = {"transaction_id": "TX-00001"} if path == "/alerts" and method == "POST" else None
    if path == "/predict":
        body = c.get(f"{V1}/transactions/TX-00001").json()["features"] if role != "viewer" else {"Amount": 1}
    assert c.request(method, V1 + path, json=body).status_code == expected


def prepare_alert(manager, service):
    manager.delete(f"{V1}/alerts")
    first = int((service.demo_scores >= service.predictor.threshold).argmax())
    manager.get(f"{V1}/stream", params={"start": first, "limit": 1, "speed": 10})
    return manager.get(f"{V1}/alerts").json()[0]["id"]


def test_analyst_cannot_touch_cases_it_does_not_own(as_role, service):
    manager, analyst = as_role("risk_manager"), as_role("fraud_analyst")
    alert_id = prepare_alert(manager, service)
    url = f"{V1}/alerts/{alert_id}"
    assert analyst.post(f"{url}/notes", json={"text": "intrus"}).status_code == 403        # IDOR
    assert analyst.patch(url, json={"status": "under_review"}).status_code == 403
    assert analyst.patch(url, json={"assignee": "senior.demo"}).status_code == 403         # attribuer à autrui
    assert analyst.patch(url, json={"assignee": "analyst.demo"}).status_code == 200        # se l'attribuer : permis (dossier libre)
    assert analyst.patch(url, json={"status": "under_review"}).status_code == 200
    assert analyst.patch(url, json={"status": "escalated"}).status_code == 200
    assert analyst.patch(url, json={"status": "resolved", "resolution": "false_positive", "reason": "Client joint"}).status_code == 403
    assert manager.patch(url, json={"status": "resolved", "resolution": "false_positive", "reason": "Client joint"}).status_code == 200
    assert analyst.patch(url, json={"status": "under_review"}).status_code == 403          # réouverture réservée
    manager.delete(f"{V1}/alerts")


def test_refused_actions_are_audited(as_role, service):
    as_role("viewer").post(f"{V1}/alerts", json={"transaction_id": "TX-00001"})
    items = as_role("auditor").get(f"{V1}/admin/audit", params={"action": "access.denied"}).json()["items"]
    assert any(i["actor"] == "viewer.demo" and i["outcome"] == "denied" for i in items)


def test_admin_user_management_and_mass_assignment(as_role):
    admin, manager = as_role("administrator"), as_role("risk_manager")
    new_user(admin, "mass.test")
    uid = next(u["id"] for u in admin.get(f"{V1}/admin/users").json() if u["username"] == "mass.test")
    assert admin.patch(f"{V1}/admin/users/{uid}", json={"password_hash": "x"}).status_code == 422    # champ inconnu
    assert admin.patch(f"{V1}/admin/users/{uid}", json={"role": "superuser"}).status_code == 422
    assert manager.patch(f"{V1}/admin/users/{uid}", json={"role": "administrator"}).status_code == 403
    assert admin.patch(f"{V1}/admin/users/{uid}", json={"role": "auditor"}).json()["role"] == "auditor"
    me = next(u["id"] for u in admin.get(f"{V1}/admin/users").json() if u["username"] == "admin.demo")
    assert admin.patch(f"{V1}/admin/users/{me}", json={"role": "viewer"}).status_code == 409        # pas d'auto-déclassement
    assert admin.post(f"{V1}/admin/users", json={"username": "weak.pw", "password": "short", "role": "viewer"}).status_code == 422
    assert admin.post(f"{V1}/admin/users", json={"username": "x'; DROP--", "password": "Correct-Horse-42", "role": "viewer"}).status_code == 422


def test_disabling_an_account_revokes_its_sessions(as_role):
    admin = as_role("administrator")
    pwd = new_user(admin, "gone.soon")
    c = anonymous()
    c.post(f"{V1}/auth/login", json={"username": "gone.soon", "password": pwd})
    uid = next(u["id"] for u in admin.get(f"{V1}/admin/users").json() if u["username"] == "gone.soon")
    admin.patch(f"{V1}/admin/users/{uid}", json={"active": False})
    assert c.get(f"{V1}/auth/me").status_code == 401


def test_demo_login_is_limited(lifespan_app, monkeypatch):
    c = anonymous()
    assert c.post(f"{V1}/auth/demo", json={"role": "administrator"}).status_code == 403
    assert c.post(f"{V1}/auth/demo", json={"role": "viewer"}).status_code == 403
    monkeypatch.setattr("apps.api.app.routes.auth.config.PRODUCTION", True)
    assert anonymous().post(f"{V1}/auth/demo", json={"role": "viewer"}).status_code == 403


def test_mfa_totp_flow_and_secret_is_encrypted(as_role):
    admin = as_role("administrator")
    pwd = new_user(admin, "mfa.user")
    c = anonymous()
    r = c.post(f"{V1}/auth/login", json={"username": "mfa.user", "password": pwd})
    c.headers["X-CSRF-Token"] = r.json()["csrf"]
    secret = c.post(f"{V1}/auth/mfa/setup").json()["secret"]
    with SessionLocal() as s:
        stored = s.execute(text("SELECT totp_secret_enc FROM users WHERE username='mfa.user'")).scalar()
    assert stored and secret not in stored
    now = time.time()
    from apps.api.app import totp
    from unittest.mock import patch
    wrong = next(f"{i:06d}" for i in range(10) if totp.match_step(secret, f"{i:06d}", now) is None)
    assert c.post(f"{V1}/auth/mfa/enable", json={"code": wrong}).status_code == 422
    with patch.object(totp.time, "time", return_value=now):
        assert c.post(f"{V1}/auth/mfa/enable", json={"code": code_at(secret, now)}).status_code == 200
        again = anonymous()
        assert again.post(f"{V1}/auth/login", json={"username": "mfa.user", "password": pwd}).status_code == 401
        assert again.post(f"{V1}/auth/login", json={"username": "mfa.user", "password": pwd, "totp": code_at(secret, now)}).status_code == 401
    with patch.object(totp.time, "time", return_value=now + 30):
        payload = {"username": "mfa.user", "password": pwd, "totp": code_at(secret, now + 30)}
        assert anonymous().post(f"{V1}/auth/login", json=payload).status_code == 200
        assert anonymous().post(f"{V1}/auth/login", json=payload).status_code == 401


def test_audit_chain_is_valid_then_detects_tampering(as_role):
    auditor = as_role("auditor")
    assert auditor.get(f"{V1}/admin/audit/verify").json()["valid"] is True
    with engine.begin() as conn:
        with pytest.raises(Exception, match="ajout seul"):
            conn.execute(text("UPDATE audit_log SET actor='x' WHERE id=1"))
        with pytest.raises(Exception, match="ajout seul"):
            conn.execute(text("DELETE FROM audit_log WHERE id=1"))
    with engine.begin() as conn:  # un attaquant qui contourne le déclencheur est quand même détecté
        conn.execute(text("DROP TRIGGER audit_no_update"))
        conn.execute(text("UPDATE audit_log SET outcome='success' WHERE id=(SELECT MIN(id) FROM audit_log)"))
        conn.execute(text("UPDATE audit_log SET actor='forged' WHERE id=(SELECT MIN(id) FROM audit_log)"))
    result = auditor.get(f"{V1}/admin/audit/verify").json()
    assert result["valid"] is False and result["broken_at"] is not None
    with engine.begin() as conn:  # remet le journal à zéro pour que les tests suivants repartent d'une chaîne saine
        conn.execute(text("DROP TRIGGER IF EXISTS audit_no_delete"))
        conn.execute(text("DELETE FROM audit_log"))
    from apps.api.app.database import init_db
    init_db()


def test_audit_filters_are_safe_against_sql_injection(as_role):
    r = as_role("auditor").get(f"{V1}/admin/audit", params={"actor": "' OR 1=1 --"})
    assert r.status_code == 200 and r.json()["total"] == 0


def test_security_overview_and_sessions_expose_no_secrets(as_role):
    auditor = as_role("auditor")
    blob = (auditor.get(f"{V1}/admin/security").text + auditor.get(f"{V1}/admin/sessions").text).lower()
    for forbidden in ("token_hash", "secret_key", "totp_secret", "$argon2", "sentinel-demo"):
        assert forbidden not in blob


def test_security_headers_and_correlation_id(lifespan_app):
    r = anonymous().get(f"{V1}/health", headers={"X-Request-ID": "abcd1234abcd1234"})
    assert r.headers["x-request-id"] == "abcd1234abcd1234"
    assert "default-src 'self'" in r.headers["content-security-policy"] and "script-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"
    assert r.headers["cache-control"] == "no-store"
    assert anonymous().get(f"{V1}/health", headers={"X-Request-ID": "<script>"}).headers["x-request-id"] != "<script>"


def test_cors_is_not_permissive(lifespan_app):
    r = anonymous().options(f"{V1}/alerts", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "DELETE"})
    assert "access-control-allow-origin" not in r.headers


def test_unexpected_errors_do_not_leak_details(lifespan_app, monkeypatch):
    from apps.api.app.dependencies import get_service
    class Boom:
        def transactions(self): raise RuntimeError("chemin secret /root/x")
    app.dependency_overrides[get_service] = lambda: Boom()
    try:
        c = TestClient(app, raise_server_exceptions=False)
        c.cookies = logged_in("viewer").cookies
        r = c.get(f"{V1}/transactions")
        assert r.status_code == 500 and "secret" not in r.text and r.json()["correlation_id"]
    finally:
        app.dependency_overrides.clear()


def test_static_server_blocks_path_traversal(lifespan_app):
    r = anonymous().get("/..%2f..%2f..%2fetc%2fpasswd")
    assert "root:" not in r.text


# ---------- intégrité du modèle ----------
def test_model_integrity_blocks_modified_or_foreign_files(tmp_path, monkeypatch):
    from ml import config
    from ml.inference import integrity
    folder = tmp_path / "models"
    folder.mkdir()
    monkeypatch.setattr(config, "MODEL_PATH", folder / "m.joblib")
    model = folder / "m.joblib"
    model.write_bytes(b"contenu de confiance")
    with pytest.raises(integrity.ModelIntegrityError, match="absente"):
        integrity.verify(model)
    integrity.write_digest(model)
    assert integrity.verify(model)
    model.write_bytes(b"contenu remplace")
    with pytest.raises(integrity.ModelIntegrityError, match="différente"):
        integrity.verify(model)
    outside = tmp_path / "elsewhere.joblib"
    outside.write_bytes(b"x")
    integrity.write_digest(outside)
    with pytest.raises(integrity.ModelIntegrityError, match="dossier models"):
        integrity.verify(outside)


def test_real_model_passes_integrity_check():
    from ml import config
    from ml.inference import integrity
    assert len(integrity.verify(config.MODEL_PATH)) == 64


def test_no_route_accepts_a_model_upload(lifespan_app):
    paths = [p for p in app.openapi()["paths"] if "model" in p and p != f"{V1}/model"]
    assert not any("upload" in p or "load" in p for p in paths)
