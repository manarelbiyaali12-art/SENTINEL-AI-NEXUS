import os
import tempfile

# Les tests utilisent une base temporaire, jamais la base de la démo.
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/test.db"
os.environ["SENTINEL_ENV"] = "test"

import pytest
from fastapi.testclient import TestClient

from apps.api.app.dependencies import get_service
from apps.api.app.main import app
from apps.api.app.security import limiter

PASSWORD = "Sentinel-Demo-2026"
USERS = {"viewer": "viewer.demo", "fraud_analyst": "analyst.demo", "senior_analyst": "senior.demo",
         "risk_manager": "manager.demo", "auditor": "auditor.demo", "administrator": "admin.demo",
         "security_officer": "security.demo", "ml_engineer": "mlops.demo", "student": "student.demo", "demo_guest": "guest.demo"}


def logged_in(role: str) -> TestClient:
    """Client déjà connecté avec le rôle demandé (cookie de session + jeton CSRF)."""
    limiter.reset()
    c = TestClient(app)
    response = c.post("/api/v1/auth/login", json={"username": USERS[role], "password": PASSWORD})
    assert response.status_code == 200, response.text
    c.headers["X-CSRF-Token"] = response.json()["csrf"]
    return c


@pytest.fixture(scope="session")
def lifespan_app():
    with TestClient(app):  # exécute le démarrage (base, comptes, modèle) une seule fois
        yield


@pytest.fixture(scope="session")
def client(lifespan_app):
    """Gestionnaire de risques : toutes les actions métier, pas la gestion des comptes."""
    return logged_in("risk_manager")


@pytest.fixture(scope="session")
def as_role(lifespan_app):
    cache = {}
    return lambda role: cache.setdefault(role, logged_in(role))


@pytest.fixture(autouse=True)
def fresh_limits():
    limiter.reset()


@pytest.fixture(scope="session")
def service():
    return get_service()
