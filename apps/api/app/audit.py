"""Journal d'audit chaîné : modifier ou supprimer une ligne casse la chaîne de hachage (et SQLite refuse déjà l'opération)."""
import hashlib
import threading

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from apps.api.app.database import AuditLog, now

_lock = threading.Lock()


def _digest(prev: str, row: dict) -> str:
    payload = "|".join([prev, row["ts"], row["actor"], row["role"], row["action"], row["resource"],
                        row["outcome"], row["correlation_id"]])
    return hashlib.sha256(payload.encode()).hexdigest()


def record(session: Session, actor: str, role: str, action: str, resource: str = "", outcome: str = "success",
           correlation_id: str = "") -> None:
    """Ne jamais passer de secret en argument : `resource` est un identifiant (alerte, utilisateur), pas un contenu."""
    with _lock:
        # Serialize chain appends across PostgreSQL workers. Transaction-scoped lock.
        if session.get_bind().dialect.name == "postgresql":
            session.execute(text("SELECT pg_advisory_xact_lock(731001)"))
        last = session.scalar(select(AuditLog).order_by(AuditLog.id.desc()).limit(1))
        prev = last.hash if last else "0" * 64
        row = {"ts": now(), "actor": actor, "role": role, "action": action, "resource": resource[:120],
               "outcome": outcome, "correlation_id": correlation_id}
        session.add(AuditLog(**row, prev_hash=prev, hash=_digest(prev, row)))
        session.commit()


def verify_chain(session: Session) -> dict:
    prev, count = "0" * 64, 0
    for entry in session.scalars(select(AuditLog).order_by(AuditLog.id)):
        row = {k: getattr(entry, k) for k in ("ts", "actor", "role", "action", "resource", "outcome", "correlation_id")}
        if entry.prev_hash != prev or entry.hash != _digest(prev, row):
            return {"valid": False, "checked": count, "broken_at": entry.id}
        prev, count = entry.hash, count + 1
    return {"valid": True, "checked": count, "broken_at": None}
