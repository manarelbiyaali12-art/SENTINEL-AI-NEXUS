"""Création des comptes. Jamais de compte par défaut en production."""
import logging

from sqlalchemy import select

from apps.api.app import config
from apps.api.app.database import SessionLocal, User
from apps.api.app.permissions import ROLES
from apps.api.app.security import hash_password

log = logging.getLogger("sentinel")
DEMO_USERS = {"viewer": "viewer.demo", "fraud_analyst": "analyst.demo", "senior_analyst": "senior.demo",
              "risk_manager": "manager.demo", "auditor": "auditor.demo", "administrator": "admin.demo",
              "security_officer": "security.demo", "ml_engineer": "mlops.demo", "student": "student.demo",
              "demo_guest": "guest.demo"}


def retire_demo_accounts() -> int:
    """Passage en production avec une base créée en local : les comptes démo (mot de passe connu) sont
    désactivés et toutes leurs sessions révoquées. Appelé à chaque démarrage."""
    from apps.api.app import audit
    from apps.api.app.database import SessionRow
    count = 0
    with SessionLocal() as session:
        demo_ids = []
        for user in session.scalars(select(User).where(User.is_demo.is_(True))):
            demo_ids.append(user.id)
            if user.active:
                user.active, count = False, count + 1
        for row in session.scalars(select(SessionRow).where(SessionRow.revoked.is_(False))):
            if row.is_demo or row.user_id in demo_ids:
                row.revoked = True
        session.commit()
        if count:
            audit.record(session, "system", "", "demo.retire", f"{count} comptes", "success", "")
    return count


def seed() -> None:
    if not config.demo_enabled():
        retire_demo_accounts()
    with SessionLocal() as session:
        if config.banking_enabled():
            admins = session.scalars(select(User).where(User.role == "administrator", User.active.is_(True), User.is_demo.is_(False), User.totp_enabled.is_(True)))
            if not any(config.professional_username(u.username) and u.totp_secret_enc for u in admins):
                raise RuntimeError("Banking: provision a named administrator with MFA via scripts.bank_account before starting.")
            return
        if not config.demo_enabled():
            if session.scalar(select(User).limit(1)):
                return
            if not config.ADMIN_PASSWORD:
                if config.PRODUCTION:
                    raise RuntimeError("Production: initial admin password required for a new database.")
                log.warning("Aucun utilisateur et SENTINEL_ADMIN_PASSWORD absent, aucun compte créé.")
                return
            if config.PRODUCTION and config.ADMIN_PASSWORD.startswith("REPLACE_"):
                raise RuntimeError("Replace the example administrator password.")
            from apps.api.app.security import check_password_policy
            check_password_policy(config.ADMIN_PASSWORD)
            session.add(User(username="admin", password_hash=hash_password(config.ADMIN_PASSWORD), role="administrator"))
        else:
            existing = set(session.scalars(select(User.username)))
            for role in ROLES:  # local seulement ; ne jamais modifier un compte existant
                if DEMO_USERS[role] not in existing:
                    session.add(User(username=DEMO_USERS[role], password_hash=hash_password(config.DEMO_PASSWORD),
                                     role=role, is_demo=True))
            log.info("Comptes de démonstration créés (environnement local).")
        session.commit()
