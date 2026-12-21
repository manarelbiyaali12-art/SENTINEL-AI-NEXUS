"""Mots de passe, sessions, limites de débit et dépendances d'autorisation."""
import base64
import hashlib
import hmac
import secrets
import os
import tempfile
import threading
import time
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from cryptography.fernet import Fernet
from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from apps.api.app import audit
from apps.api.app import config
from apps.api.app.config import MIN_PASSWORD_LENGTH, PRODUCTION, SECRET_KEY
from apps.api.app.database import SessionRow, User, get_session
from apps.api.app.permissions import can
from ml import config as ml_config

COOKIE = "sentinel_session"
_hasher = PasswordHasher()  # Argon2id par défaut (argon2-cffi)
_DUMMY = _hasher.hash("dummy-password-for-timing")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(stored: str | None, password: str) -> bool:
    """Compare toujours un hachage (même si le compte n'existe pas) pour ne pas révéler les comptes par le temps de réponse."""
    try:
        return _hasher.verify(stored or _DUMMY, password) and stored is not None
    except VerifyMismatchError:
        return False
    except Exception:  # hachage invalide
        return False


def check_password_policy(password: str) -> None:
    minimum = 16 if config.banking_enabled() else MIN_PASSWORD_LENGTH
    if config.banking_enabled() and (len(password) > 200 or password.casefold() == config.DEMO_PASSWORD.casefold()):
        raise HTTPException(422, "Mot de passe interdit.")
    if len(password) < minimum or password.lower() == password or not any(c.isdigit() for c in password):
        raise HTTPException(422, f"Mot de passe : {minimum} caractères minimum, avec majuscule et chiffre.")


# ---------- chiffrement des secrets TOTP ----------
_key_lock = threading.Lock()


def local_secret(path):
    """Atomic publication: never expose a partially written key to another worker."""
    with _key_lock:
        if not path.exists():
            fd, tmp = tempfile.mkstemp(prefix=".secret_key.", dir=path.parent)
            try:
                with os.fdopen(fd, "w", encoding="ascii") as f:
                    f.write(secrets.token_urlsafe(48))
                    f.flush()
                    os.fsync(f.fileno())
                try:
                    if os.name == "nt":
                        # Windows rename refuses to overwrite an existing key.
                        os.rename(tmp, path)
                        tmp = None
                    else:
                        os.link(tmp, path)
                except FileExistsError:
                    pass
            finally:
                if tmp is not None:
                    os.unlink(tmp)
        if path.is_symlink() or not path.is_file():
            raise RuntimeError("Invalid local secret file.")
        if os.name != "nt":
            path.chmod(0o600)
        key = path.read_text(encoding="ascii").strip()
        if len(key) < 32:
            raise RuntimeError("Invalid local secret; restore the correct key, do not silently regenerate.")
        return key


def _fernet() -> Fernet:
    key = SECRET_KEY
    if not key:
        if PRODUCTION:
            raise RuntimeError("SENTINEL_SECRET_KEY est obligatoire en production.")
        key = local_secret(ml_config.ROOT / (".bank_secret_key" if config.banking_enabled() else ".secret_key"))
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(key.encode()).digest()))


def encrypt(text: str) -> str:
    return _fernet().encrypt(text.encode()).decode()


def decrypt(token: str) -> str:
    return _fernet().decrypt(token.encode()).decode()


# ---------- limiteur de débit (mémoire du processus : suffisant pour un seul worker, voir SECURITY.md) ----------
class RateLimiter:
    """Bounded single-process limiter. Multi-worker needs a shared external limiter."""
    def __init__(self, max_keys=10000):
        self.hits: dict[str, deque] = {}
        self.windows: dict[str, float] = {}
        self.max_keys = max_keys
        self.lock = threading.Lock()
        self.next_sweep = 0.0

    def allow(self, key: str, limit: int, window: float) -> bool:
        now_ = time.monotonic()
        with self.lock:
            if now_ >= self.next_sweep:
                for k in list(self.hits):
                    if not self.hits[k] or now_ - self.hits[k][-1] >= self.windows[k]:
                        del self.hits[k]
                        del self.windows[k]
                self.next_sweep = now_ + 30
            if key not in self.hits:
                if len(self.hits) >= self.max_keys:
                    return False
                self.hits[key] = deque()
                self.windows[key] = window
            bucket = self.hits[key]
            self.windows[key] = max(self.windows[key], window)
            while bucket and now_ - bucket[0] >= window:
                bucket.popleft()
            if len(bucket) >= limit:
                return False
            bucket.append(now_)
            return True

    def reset(self):
        with self.lock:
            self.hits.clear()
            self.windows.clear()
            self.next_sweep = 0.0


limiter = RateLimiter()


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


# ---------- sessions ----------
def _iso(minutes: float = 0) -> str:
    return (datetime.now(timezone.utc) + timedelta(minutes=minutes)).isoformat(timespec="seconds")


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def session_minutes(demo: bool) -> int:
    return config.DEMO_SESSION_MINUTES if demo else config.SESSION_MINUTES


def create_session(session: Session, user: User, ip: str, demo: bool = False, old_token: str | None = None, mfa_verified: bool = False) -> tuple[str, str]:
    """Nouveau jeton à chaque ouverture (anti-fixation) ; l'éventuelle session présentée par le navigateur est révoquée."""
    if old_token:
        old = session.scalar(select(SessionRow).where(SessionRow.token_hash == hash_token(old_token)))
        if old:
            old.revoked = True
    token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(24)
    session.add(SessionRow(token_hash=hash_token(token), csrf=csrf, user_id=user.id, expires_at=_iso(session_minutes(demo)),
                           ip=ip, last_seen=_iso(), is_demo=demo, mfa_verified=mfa_verified, reauth_at=_iso() if not demo else ""))
    session.commit()
    return token, csrf


@dataclass
class Principal:
    id: int
    username: str
    role: str
    csrf: str
    session_id: int


def current_user(request: Request, session: Session = Depends(get_session)) -> Principal:
    token = request.cookies.get(COOKIE)
    row = session.scalar(select(SessionRow).where(SessionRow.token_hash == hash_token(token))) if token else None
    now_ = _iso()
    if not row or row.revoked or row.expires_at < now_:
        raise HTTPException(401, "Session absente ou expirée.")
    if row.last_seen and row.last_seen < _iso(-config.SESSION_IDLE_MINUTES):  # inactivité
        row.revoked = True
        session.commit()
        raise HTTPException(401, "Session expirée par inactivité.")
    user = session.get(User, row.user_id)
    if not user or not user.active:
        raise HTTPException(401, "Compte désactivé.")
    if row.is_demo or (not config.demo_enabled() and user.is_demo):  # refuse les anciennes sessions sans mot de passe et les comptes démo hors local
        row.revoked = True
        session.commit()
        raise HTTPException(401, "Session de démonstration non autorisée dans ce profil.")
    if config.banking_enabled() and (not row.mfa_verified or not user.totp_enabled or not config.professional_username(user.username) or not config.professional_role(user.role)):
        row.revoked = True
        session.commit()
        raise HTTPException(401, "Authentification bancaire obligatoire.")
    if row.last_seen < _iso(-1):
        row.last_seen = now_
        session.commit()
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        sent = request.headers.get("x-csrf-token", "")
        if not hmac.compare_digest(sent, row.csrf):
            raise HTTPException(403, "Jeton CSRF invalide.")
    principal = Principal(user.id, user.username, user.role, row.csrf, row.id)
    request.state.principal = principal
    return principal


def require(permission: str):
    """Dépendance FastAPI : refuse (403) et journalise toute action non autorisée."""
    def check(request: Request, user: Principal = Depends(current_user), session: Session = Depends(get_session)):
        if not can(user.role, permission):
            audit.record(session, user.username, user.role, "access.denied", f"{request.method} {request.url.path}",
                         "denied", getattr(request.state, "correlation_id", ""))
            raise HTTPException(403, "Action non autorisée pour votre rôle.")
        return user
    return check


def require_recent_auth(request: Request, user: Principal = Depends(current_user), session: Session = Depends(get_session)):
    """Opérations sensibles : exige une confirmation du mot de passe datant de moins de REAUTH_MINUTES (POST /auth/reauth)."""
    row = session.get(SessionRow, user.session_id)
    if not row.reauth_at or row.reauth_at < _iso(-config.REAUTH_MINUTES):
        audit.record(session, user.username, user.role, "access.reauth_required", f"{request.method} {request.url.path}",
                     "denied", getattr(request.state, "correlation_id", ""))
        raise HTTPException(403, "Confirmez votre mot de passe pour cette opération (réauthentification requise).")
    return user


def sensitive(permission: str):
    """Permission + réauthentification récente."""
    def check(request: Request, user: Principal = Depends(require(permission)), session: Session = Depends(get_session)):
        require_recent_auth(request, user, session)
        return user
    return check
