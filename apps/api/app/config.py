"""Paramètres de l'API, surchargeables par variables d'environnement (voir .env.example)."""
import os
import re

from ml import config as ml_config

ENV = os.getenv("SENTINEL_ENV", "banking")  # local demo | workstation | banking | production
PRODUCTION = ENV == "production"

def banking_enabled() -> bool:
    return ENV == "banking" or PRODUCTION


def professional_role(role: str) -> bool:
    return role in {"viewer", "fraud_analyst", "senior_analyst", "risk_manager", "auditor", "administrator", "security_officer", "ml_engineer"}


def professional_username(username: str) -> bool:
    return bool(re.fullmatch(r"[a-z][a-z0-9._-]{2,39}", username)) and username != "admin" and not username.endswith(".demo")


def demo_enabled() -> bool:
    return ENV == "test" and not PRODUCTION

API_PREFIX = "/api/v1"
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{ml_config.ROOT / ('sentinel3.db' if ENV == 'local' else ('sentinel_banking.db' if ENV == 'banking' else 'sentinel_workstation.db'))}")
CORS_ORIGINS = [o for o in os.getenv("CORS_ORIGINS", "").split(",") if o]
MAX_CSV_BYTES = 2_000_000
MAX_CSV_ROWS = 5_000
WEB_DIST = ml_config.ROOT / "apps" / "web" / "dist"

SESSION_MINUTES = int(os.getenv("SENTINEL_SESSION_MINUTES", "240" if banking_enabled() else "480"))        # durée maximale absolue d'une session
SESSION_IDLE_MINUTES = int(os.getenv("SENTINEL_SESSION_IDLE_MINUTES", "15" if banking_enabled() else "30"))  # expiration par inactivité
DEMO_SESSION_MINUTES = 60                                                   # session de démonstration : plus courte
REAUTH_MINUTES = 5                                                          # fraîcheur exigée pour les opérations sensibles
MAX_BODY_BYTES = 3_000_000                                                  # taille maximale d'une requête (CSV 2 Mo + enveloppe)
LOGIN_MAX_FAILURES = 5
LOGIN_LOCK_MINUTES = 15
RATE_LIMIT_PER_MINUTE = int(os.getenv("SENTINEL_RATE_LIMIT", "600"))   # par adresse IP
HEAVY_LIMIT_PER_MINUTE = 60                                            # prédictions, import CSV, SHAP
LOGIN_LIMIT_PER_5_MIN = 20                                             # par adresse IP
MIN_PASSWORD_LENGTH = 12
# Clé de chiffrement des secrets TOTP : à définir en production (voir SECURITY.md).
SECRET_KEY = os.getenv("SENTINEL_SECRET_KEY", "")
ADMIN_PASSWORD = os.getenv("SENTINEL_ADMIN_PASSWORD", "")
DEMO_PASSWORD = os.getenv("SENTINEL_DEMO_PASSWORD", "Sentinel-Demo-2026")
