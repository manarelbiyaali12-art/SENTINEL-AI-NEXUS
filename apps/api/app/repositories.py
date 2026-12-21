"""Accès à la base de données (aucune logique métier ailleurs que nécessaire)."""
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from apps.api.app.database import Alert, AlertEvent


def create_alert(session: Session, tx: dict, source: str = "model", actor: str = "system") -> Alert:
    """Crée l'alerte une seule fois par transaction."""
    alert = session.scalar(select(Alert).where(Alert.transaction_id == tx["id"]))
    if alert:
        return alert
    alert = Alert(transaction_id=tx["id"], amount=tx["amount"], score=tx["score"],
                  risk_level=tx["risk_level"])
    origin = "Alerte créée par le modèle" if source == "model" else "Dossier ouvert par l'analyste"
    alert.events.append(AlertEvent(kind="created", text=f"{origin} (score {tx['score']:.3f})", actor=actor))
    session.add(alert)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        existing = session.scalar(select(Alert).where(Alert.transaction_id == tx["id"]))
        if existing is None:
            raise
        return existing
    return alert


def list_alerts(session: Session, status: str | None = None) -> list[Alert]:
    query = select(Alert).order_by(Alert.score.desc(), Alert.id.desc())
    if status:
        query = query.where(Alert.status == status)
    return list(session.scalars(query))


def event(alert: Alert, kind: str, text: str, actor: str) -> None:
    alert.events.append(AlertEvent(kind=kind, text=text, actor=actor))


def apply_update(session: Session, alert: Alert, actor: str, status: str | None, assignee: str | None,
                 resolution: str | None, reason: str | None) -> Alert:
    """Applique des changements déjà autorisés et validés par la route."""
    if assignee is not None and assignee != alert.assignee:
        event(alert, "assignee", f"Assignée à : {assignee or 'personne'}", actor)
        alert.assignee = assignee
    if status and status != alert.status:
        event(alert, "status", f"Statut : {alert.status} -> {status}" + (f" ({resolution}) {reason}" if status == "resolved" else (f" : {reason}" if reason else "")), actor)
        alert.status = status
        if status == "resolved":
            alert.resolution, alert.reason = resolution or "", reason or ""
        else:
            alert.resolution = ""
    session.commit()
    return alert


def add_note(session: Session, alert: Alert, text: str, actor: str) -> Alert:
    event(alert, "note", text, actor)
    session.commit()
    return alert


def clear_alerts(session: Session) -> None:
    for alert in session.scalars(select(Alert)):
        session.delete(alert)
    session.commit()
