"""Routes : connexion, session, MFA TOTP, administration des comptes et consultation du journal."""
from datetime import datetime, timedelta, timezone

import secrets

from apps.api.app import totp
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from apps.api.app import audit, config
from apps.api.app.database import AuditLog, SessionRow, User, get_session
from apps.api.app.permissions import PERMISSIONS, ROLES
from apps.api.app.security import (COOKIE, Principal, check_password_policy, client_ip, create_session, current_user, hash_token, sensitive, session_minutes,
                                   decrypt, encrypt, hash_password, limiter, require, verify_password)

router = APIRouter(tags=["authentification"])


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Login(Strict):
    username: str = Field(min_length=1, max_length=60)
    password: str = Field(min_length=1, max_length=200)
    totp: str | None = Field(default=None, pattern=r"^\d{6}$")
    recovery: str | None = Field(default=None, pattern=r"^[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}$")


class DemoLogin(Strict):
    role: str


class NewUser(Strict):
    username: str = Field(pattern=r"^[a-z][a-z0-9._-]{2,39}$")
    password: str = Field(max_length=200)
    role: str


class UserPatch(Strict):
    role: str | None = None
    active: bool | None = None


class Reauth(Strict):
    password: str = Field(min_length=1, max_length=200)
    totp: str | None = Field(default=None, pattern=r"^\d{6}$")


class Code(Strict):
    code: str = Field(pattern=r"^\d{6}$")


def cid(request: Request) -> str:
    return getattr(request.state, "correlation_id", "")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def public(user: User) -> dict:
    return {"username": user.username, "role": user.role, "permissions": sorted(PERMISSIONS[user.role]),
            "mfa_enabled": user.totp_enabled, "demo": user.is_demo}


def open_session(response: Response, session: Session, user: User, request: Request, demo: bool = False, mfa_verified: bool = False) -> dict:
    token, csrf = create_session(session, user, client_ip(request), demo=demo, old_token=request.cookies.get(COOKIE), mfa_verified=mfa_verified)
    minutes = session_minutes(demo)
    response.set_cookie(COOKIE, token, httponly=True, samesite="strict", secure=config.PRODUCTION,
                        max_age=minutes * 60, path="/")
    return {"user": public(user), "csrf": csrf, "expires_in": minutes * 60, "idle_timeout": config.SESSION_IDLE_MINUTES * 60}


def consume_recovery(session: Session, user: User, code: str) -> bool:
    digest = hash_token(code)
    previous = user.recovery_hashes
    hashes = [h for h in previous.split(",") if h]
    if digest not in hashes:
        return False
    hashes.remove(digest)
    result = session.execute(update(User).where(User.id == user.id, User.recovery_hashes == previous).values(recovery_hashes=",".join(hashes)))
    return result.rowcount == 1


def consume_totp(session: Session, user: User, code: str) -> bool:
    step = totp.match_step(decrypt(user.totp_secret_enc), code)
    if step is None:
        return False
    result = session.execute(update(User).where(User.id == user.id, User.totp_last_step < step).values(totp_last_step=step))
    return result.rowcount == 1


@router.post("/auth/login")
def login(body: Login, request: Request, response: Response, session: Session = Depends(get_session)):
    ip = client_ip(request)
    if not limiter.allow(f"login:{ip}", config.LOGIN_LIMIT_PER_5_MIN, 300):
        raise HTTPException(429, "Trop de tentatives de connexion. Patientez quelques minutes.")
    query = select(User).where(User.username == body.username)
    if config.banking_enabled():
        query = query.with_for_update()
    user = session.scalar(query)
    generic = HTTPException(401, "Identifiants invalides.")  # même message pour compte inconnu et mauvais mot de passe
    if user and user.locked_until > utc_now():
        audit.record(session, body.username, "", "auth.login", "", "locked", cid(request))
        raise HTTPException(423, "Compte verrouillé temporairement après des échecs répétés.")
    ok = verify_password(user.password_hash if user else None, body.password)
    mfa_verified = False
    if ok and user.active and config.banking_enabled():
        ok = (not user.is_demo and config.professional_username(user.username) and config.professional_role(user.role)
              and user.totp_enabled and bool(body.totp) and consume_totp(session, user, body.totp))
        mfa_verified = bool(ok)
    elif ok and user.active and not (user.is_demo and not config.demo_enabled()) and user.totp_enabled:
        ok = (bool(body.totp) and consume_totp(session, user, body.totp)) or \
             (bool(body.recovery) and consume_recovery(session, user, body.recovery))
        mfa_verified = bool(ok)
    if user and ok and (not config.demo_enabled() and user.is_demo):  # compte démo : jamais de connexion normale en production
        ok = False
    if not ok or not user.active:
        if user:
            user.failed_attempts += 1
            if user.failed_attempts >= config.LOGIN_MAX_FAILURES:
                user.locked_until = (datetime.now(timezone.utc) + timedelta(minutes=config.LOGIN_LOCK_MINUTES)).isoformat(timespec="seconds")
                user.failed_attempts = 0
            session.commit()
        audit.record(session, body.username[:60], "", "auth.login", "", "failure", cid(request))
        raise generic
    user.failed_attempts, user.locked_until = 0, ""
    result = open_session(response, session, user, request, mfa_verified=mfa_verified)
    audit.record(session, user.username, user.role, "auth.login", "", "success", cid(request))
    return result


@router.post("/auth/demo")
def demo_login(body: DemoLogin, request: Request, response: Response, session: Session = Depends(get_session)):
    """Legacy endpoint deliberately disabled in every profile."""
    raise HTTPException(403, "Authentification personnelle obligatoire.")


@router.post("/auth/reauth")
def reauth(body: Reauth, request: Request, user: Principal = Depends(current_user), session: Session = Depends(get_session)):
    """Confirme le mot de passe pour les opérations sensibles. Les sessions de démonstration ne peuvent pas se réauthentifier."""
    record = session.get(User, user.id)
    if not limiter.allow(f"reauth:{user.id}", 5, 300):
        raise HTTPException(429, "Trop de tentatives.")
    if (record.is_demo or not verify_password(record.password_hash, body.password)
        or (config.banking_enabled() and not (body.totp and consume_totp(session, record, body.totp)))):
        audit.record(session, user.username, user.role, "auth.reauth", "", "failure", cid(request))
        raise HTTPException(403, "Mot de passe incorrect.")
    session.get(SessionRow, user.session_id).reauth_at = utc_now()
    session.commit()
    audit.record(session, user.username, user.role, "auth.reauth", "", "success", cid(request))
    return {"ok": True, "valid_minutes": config.REAUTH_MINUTES}


@router.post("/auth/logout")
def logout(request: Request, response: Response, user: Principal = Depends(current_user),
           session: Session = Depends(get_session)):
    row = session.get(SessionRow, user.session_id)
    row.revoked = True
    session.commit()
    audit.record(session, user.username, user.role, "auth.logout", "", "success", cid(request))
    response.delete_cookie(COOKIE, path="/")
    return {"ok": True}


@router.get("/auth/me")
def me(user: Principal = Depends(current_user), session: Session = Depends(get_session)):
    return {"user": public(session.get(User, user.id)), "csrf": user.csrf}


# ---------- MFA TOTP ----------
@router.post("/auth/mfa/setup")
def mfa_setup(request: Request, user: Principal = Depends(current_user), session: Session = Depends(get_session)):
    from apps.api.app.security import require_recent_auth
    require_recent_auth(request, user, session)
    if not limiter.allow(f"mfa-setup:{user.id}", 5, 300):
        raise HTTPException(429, "Trop de tentatives MFA.")
    record = session.get(User, user.id)
    if record.totp_enabled:
        raise HTTPException(409, "MFA déjà activée.")
    secret = totp.new_secret()
    record.totp_secret_enc = encrypt(secret)
    session.commit()
    return {"secret": secret, "uri": totp.provisioning_uri(secret, record.username)}


@router.post("/auth/mfa/enable")
def mfa_enable(body: Code, request: Request, user: Principal = Depends(current_user),
               session: Session = Depends(get_session)):
    record = session.get(User, user.id)
    from apps.api.app.security import require_recent_auth
    require_recent_auth(request, user, session)
    if record.totp_enabled:
        raise HTTPException(409, "MFA déjà activée.")
    if not limiter.allow(f"mfa-enable:{user.id}", 5, 300):
        raise HTTPException(429, "Trop de tentatives MFA.")
    step = totp.match_step(decrypt(record.totp_secret_enc), body.code) if record.totp_secret_enc else None
    if step is None:
        raise HTTPException(422, "Code invalide.")
    record.totp_enabled = True
    record.totp_last_step = step
    session.execute(update(SessionRow).where(SessionRow.user_id == record.id, SessionRow.id != user.session_id).values(revoked=True))
    codes = [f"{secrets.token_hex(2).upper()}-{secrets.token_hex(2).upper()}-{secrets.token_hex(2).upper()}" for _ in range(8)]
    record.recovery_hashes = ",".join(hash_token(c) for c in codes)  # seuls les hachages sont stockés
    session.commit()
    audit.record(session, user.username, user.role, "auth.mfa_enable", "", "success", cid(request))
    return {"mfa_enabled": True, "recovery_codes": codes, "notice": "Conservez ces codes : ils ne seront plus affichés. Attendez le prochain code TOTP pour vous reconnecter."}


# ---------- administration ----------
def last_admin(session: Session, excluding: int) -> bool:
    eligible = select(User).where(User.role == "administrator", User.active.is_(True), User.id != excluding)
    if config.banking_enabled():
        eligible = eligible.where(User.is_demo.is_(False), User.totp_enabled.is_(True))
        return not any(config.professional_username(u.username) and bool(u.totp_secret_enc) for u in session.scalars(eligible))
    return session.scalar(select(func.count()).select_from(eligible.subquery())) == 0


@router.get("/admin/users")
def users(_: Principal = Depends(require("users:manage")), session: Session = Depends(get_session)):
    return [{"id": u.id, "username": u.username, "role": u.role, "active": u.active, "demo": u.is_demo,
             "mfa_enabled": u.totp_enabled, "locked": u.locked_until > utc_now(), "created_at": u.created_at}
            for u in session.scalars(select(User).order_by(User.id))]


@router.post("/admin/users", status_code=201)
def create_user(body: NewUser, request: Request, actor: Principal = Depends(sensitive("users:manage")),
                session: Session = Depends(get_session)):
    if config.banking_enabled():
        raise HTTPException(403, "Provisionnement bancaire via la CLI opérateur avec enrôlement MFA obligatoire.")
    if body.role not in ROLES:
        raise HTTPException(422, "Rôle inconnu.")
    check_password_policy(body.password)
    if session.scalar(select(User).where(User.username == body.username)):
        raise HTTPException(409, "Nom d'utilisateur déjà pris.")
    user = User(username=body.username, password_hash=hash_password(body.password), role=body.role)
    session.add(user)
    session.commit()
    audit.record(session, actor.username, actor.role, "user.create", f"user:{user.id}:{body.role}", "success", cid(request))
    return {"id": user.id, "username": user.username, "role": user.role}


@router.patch("/admin/users/{user_id}")
def patch_user(user_id: int, body: UserPatch, request: Request, actor: Principal = Depends(sensitive("users:manage")),
               session: Session = Depends(get_session)):
    user = session.get(User, user_id)
    if not user:
        raise HTTPException(404, "Utilisateur introuvable.")
    if body.role is not None and body.role not in ROLES:
        raise HTTPException(422, "Rôle inconnu.")
    if config.banking_enabled() and (user.is_demo or not config.professional_username(user.username) or
        (body.role is not None and not config.professional_role(body.role)) or
        (body.active is True and (not user.totp_enabled or not config.professional_role(body.role or user.role)))):
        raise HTTPException(403, "Compte ou rôle non autorisé dans le profil bancaire.")
    if user.is_demo and body.role is not None:
        raise HTTPException(409, "Le rôle d'un compte de démonstration ne peut pas être modifié (anti-élévation).")
    removes_admin = (body.role not in (None, "administrator") or body.active is False) and user.role == "administrator"
    if removes_admin and (user.id == actor.id or last_admin(session, user.id)):
        raise HTTPException(409, "Impossible de retirer le dernier administrateur ou votre propre accès.")
    changes = []
    if body.role is not None and body.role != user.role:
        changes.append(f"role {user.role}->{body.role}")
        user.role = body.role
        for row in session.scalars(select(SessionRow).where(SessionRow.user_id == user.id, SessionRow.revoked.is_(False))):
            row.revoked = True  # un changement de rôle révoque les sessions ouvertes sous l'ancien rôle
    if body.active is not None and body.active != user.active:
        changes.append(f"active {body.active}")
        user.active = body.active
        if not body.active:  # désactiver un compte révoque ses sessions
            for row in session.scalars(select(SessionRow).where(SessionRow.user_id == user.id, SessionRow.revoked.is_(False))):
                row.revoked = True
    session.commit()
    audit.record(session, actor.username, actor.role, "user.update", f"user:{user.id} " + ", ".join(changes), "success", cid(request))
    return {"id": user.id, "role": user.role, "active": user.active}


@router.get("/admin/sessions")
def sessions(_: Principal = Depends(require("security:read")), session: Session = Depends(get_session)):
    """Jamais le jeton ni son hachage."""
    rows = session.scalars(select(SessionRow).order_by(SessionRow.id.desc()).limit(100))
    names = {u.id: u.username for u in session.scalars(select(User))}
    now_ = utc_now()
    return [{"id": r.id, "user": names.get(r.user_id, "?"), "created_at": r.created_at, "expires_at": r.expires_at,
             "ip": r.ip, "state": "revoked" if r.revoked else ("expired" if r.expires_at < now_ else "active")} for r in rows]


@router.post("/admin/sessions/{session_id}/revoke")
def revoke(session_id: int, request: Request, actor: Principal = Depends(sensitive("sessions:revoke")),
           session: Session = Depends(get_session)):
    row = session.get(SessionRow, session_id)
    if not row:
        raise HTTPException(404, "Session introuvable.")
    row.revoked = True
    session.commit()
    audit.record(session, actor.username, actor.role, "session.revoke", f"session:{session_id}", "success", cid(request))
    return {"ok": True}


@router.get("/admin/audit")
def audit_log(limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0), actor: str | None = Query(None, max_length=60),
              action: str | None = Query(None, max_length=60), outcome: str | None = Query(None, max_length=20),
              user: Principal = Depends(require("audit:read")), session: Session = Depends(get_session)):
    query = select(AuditLog)
    if actor:
        query = query.where(AuditLog.actor == actor)
    if action:
        query = query.where(AuditLog.action.startswith(action))
    if outcome:
        query = query.where(AuditLog.outcome == outcome)
    total = session.scalar(select(func.count()).select_from(query.subquery()))
    rows = session.scalars(query.order_by(AuditLog.id.desc()).limit(limit).offset(offset))
    return {"total": total, "items": [{"id": r.id, "ts": r.ts, "actor": r.actor, "role": r.role, "action": r.action,
            "resource": r.resource, "outcome": r.outcome, "correlation_id": r.correlation_id} for r in rows]}


@router.get("/admin/audit/verify")
def audit_verify(_: Principal = Depends(require("audit:read")), session: Session = Depends(get_session)):
    return audit.verify_chain(session)


@router.get("/admin/security")
def security_overview(_: Principal = Depends(require("security:read")), session: Session = Depends(get_session)):
    """Configuration autorisée à l'affichage : aucun secret, aucun chemin, aucune clé."""
    since = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat(timespec="seconds")
    def count(action, outcome=None):
        q = select(func.count()).select_from(AuditLog).where(AuditLog.action == action, AuditLog.ts >= since)
        return session.scalar(q.where(AuditLog.outcome == outcome) if outcome else q)
    return {"environment": config.ENV, "api_version": "7.0.0", "session_minutes": config.SESSION_MINUTES, "idle_minutes": config.SESSION_IDLE_MINUTES,
            "password_hash": "argon2id",  # nosec B105 - libellé, pas un secret
             "min_password_length": 16 if config.banking_enabled() else config.MIN_PASSWORD_LENGTH,
             "mfa_required": config.banking_enabled(),
            "lockout": {"after_failures": config.LOGIN_MAX_FAILURES, "minutes": config.LOGIN_LOCK_MINUTES},
            "rate_limit_per_minute": config.RATE_LIMIT_PER_MINUTE, "demo_login_enabled": False,
            "retention_policy": "Journal d'audit conservé tant que la base existe ; aucune purge automatique (voir SECURITY.md).",
            "last_24h": {"login_success": count("auth.login", "success"), "login_failure": count("auth.login", "failure"),
                         "login_locked": count("auth.login", "locked"), "access_denied": count("access.denied")},
            "users": session.scalar(select(func.count()).select_from(User)),
            "active_sessions": session.scalar(select(func.count()).select_from(SessionRow).where(
                SessionRow.revoked.is_(False), SessionRow.expires_at > utc_now())),
            "permissions": {role: sorted(perms) for role, perms in PERMISSIONS.items()}}
