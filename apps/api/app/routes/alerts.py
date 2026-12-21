"""Routes : espace d'investigation. Workflow : new -> assigned -> under_review -> escalated -> resolved.

Les décisions restent humaines : le modèle crée le score, jamais la décision.
"""
import csv
import io

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from apps.api.app import audit, config, repositories
from apps.api.app.database import Alert, User, get_session
from apps.api.app.dependencies import features_or_404, get_service
from apps.api.app.permissions import can
from apps.api.app.schemas import AlertOpen, AlertUpdate, NoteInput
from apps.api.app.security import Principal, require

router = APIRouter(prefix="/alerts", tags=["alertes"])

# transitions permises : statut courant -> statuts atteignables
TRANSITIONS = {
    "new": {"assigned", "under_review"},
    "assigned": {"under_review", "escalated", "new"},
    "under_review": {"escalated", "resolved", "assigned"},
    "escalated": {"under_review", "resolved"},
    "resolved": {"under_review"},  # réouverture
}
ASSIGNABLE = ("fraud_analyst", "senior_analyst", "risk_manager")


def serialize(alert: Alert) -> dict:
    return {
        "id": alert.id, "transaction_id": alert.transaction_id, "amount": alert.amount,
        "score": alert.score, "risk_level": alert.risk_level, "status": alert.status,
        "assignee": alert.assignee, "resolution": alert.resolution, "reason": alert.reason,
        "created_at": alert.created_at,
        "events": [{"kind": e.kind, "text": e.text, "actor": e.actor, "created_at": e.created_at} for e in alert.events],
    }


def find(alert_id: int, session: Session) -> Alert:
    alert = session.get(Alert, alert_id)
    if not alert:
        raise HTTPException(404, "Alerte introuvable.")
    return alert


def cid(request: Request) -> str:
    return getattr(request.state, "correlation_id", "")


def deny(session: Session, user: Principal, request: Request, alert_id: int, why: str):
    audit.record(session, user.username, user.role, "alert.denied", f"alert:{alert_id} {why}", "denied", cid(request))
    raise HTTPException(403, "Action non autorisée sur ce dossier.")


def safe_cell(value) -> str:
    """Empêche l'injection de formules quand le CSV est ouvert dans un tableur."""
    text = str(value)
    return "'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


@router.get("")
def index(status: str | None = None, user: Principal = Depends(require("alerts:read")),
          session: Session = Depends(get_session)):
    if status and status not in TRANSITIONS:
        raise HTTPException(422, "Statut inconnu.")
    return [serialize(a) for a in repositories.list_alerts(session, status)]


@router.post("")
def open_case(body: AlertOpen, request: Request, user: Principal = Depends(require("alerts:create")),
              session: Session = Depends(get_session), service=Depends(get_service)):
    """Ouvre un dossier pour une transaction. Le score vient toujours du modèle."""
    features_or_404(service, body.transaction_id)
    tx = service.summary(service.index[body.transaction_id])
    alert = repositories.create_alert(session, tx, source="analyst", actor=user.username)
    audit.record(session, user.username, user.role, "alert.create", f"alert:{alert.id}", "success", cid(request))
    return serialize(alert)


@router.get("/assignees")
def assignees(user: Principal = Depends(require("alerts:read")), session: Session = Depends(get_session)):
    """Noms des comptes auxquels un dossier peut être attribué (aucune autre information sur les comptes)."""
    return [u.username for u in session.scalars(select(User).where(User.active.is_(True), User.role.in_(ASSIGNABLE)).order_by(User.username))]


@router.get("/export.csv")
def export(request: Request, user: Principal = Depends(require("alerts:export")), session: Session = Depends(get_session)):
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["id", "transaction", "montant", "score", "niveau", "statut", "resolution", "analyste", "creee_le"])
    for a in repositories.list_alerts(session):
        writer.writerow([safe_cell(v) for v in (a.id, a.transaction_id, a.amount, round(a.score, 4),
                                                a.risk_level, a.status, a.resolution, a.assignee, a.created_at)])
    audit.record(session, user.username, user.role, "alert.export", "alerts.csv", "success", cid(request))
    return Response(buffer.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=alertes.csv"})


@router.patch("/{alert_id}")
def update(alert_id: int, body: AlertUpdate, request: Request, user: Principal = Depends(require("alerts:read")),
           session: Session = Depends(get_session)):
    any_access, own_access = can(user.role, "alerts:work_any"), can(user.role, "alerts:work_own")
    if not (any_access or own_access):  # aucune permission de traitement : refus avant toute recherche (pas de fuite d'existence)
        deny(session, user, request, alert_id, "no work permission")
    alert = find(alert_id, session)
    owns = alert.assignee == user.username
    claiming = body.assignee == user.username and alert.status == "new" and not alert.assignee and own_access
    if not (any_access or (own_access and owns) or claiming):
        deny(session, user, request, alert_id, "not owner")
    if body.assignee not in (None, "", alert.assignee):
        if body.assignee != user.username and not can(user.role, "alerts:assign"):
            deny(session, user, request, alert_id, "assign others")
        target = session.scalar(select(User).where(User.username == body.assignee, User.active.is_(True)))
        if not target or target.role not in ASSIGNABLE:
            raise HTTPException(422, "Assignation impossible : utilisateur actif de rôle analyste requis.")
    if body.status and body.status != alert.status:
        if body.status not in TRANSITIONS[alert.status]:
            raise HTTPException(409, f"Transition interdite : {alert.status} -> {body.status}.")
        if body.status == "resolved" and not (body.resolution and body.reason):
            raise HTTPException(422, "Une clôture exige une classification (fraude confirmée ou faux positif) et un motif.")
        if alert.status == "escalated" and not any_access:
            deny(session, user, request, alert_id, "escalated needs senior")
        if alert.status == "resolved" and not any_access:
            deny(session, user, request, alert_id, "reopen needs senior")
        if body.status in ("under_review", "assigned") and not (alert.assignee or body.assignee):
            raise HTTPException(422, "Assignez d'abord le dossier.")
    if body.resolution and body.status != "resolved":
        raise HTTPException(422, "La classification n'est acceptée qu'à la clôture.")
    next_status = body.status
    if next_status is None and body.assignee and alert.status == "new":
        next_status = "assigned"
    repositories.apply_update(session, alert, user.username, next_status, body.assignee, body.resolution, body.reason)
    audit.record(session, user.username, user.role, "alert.update",
                 f"alert:{alert_id} status={alert.status}", "success", cid(request))
    return serialize(alert)


@router.post("/{alert_id}/notes")
def note(alert_id: int, body: NoteInput, request: Request, user: Principal = Depends(require("alerts:read")),
         session: Session = Depends(get_session)):
    alert = find(alert_id, session)
    if not (can(user.role, "alerts:work_any") or (can(user.role, "alerts:work_own") and alert.assignee == user.username)):
        deny(session, user, request, alert_id, "note not owner")
    repositories.add_note(session, alert, body.text, user.username)
    audit.record(session, user.username, user.role, "alert.note", f"alert:{alert_id}", "success", cid(request))
    return serialize(alert)


@router.delete("", status_code=204)
def reset(request: Request, user: Principal = Depends(require("demo:reset")), session: Session = Depends(get_session)):
    """Réinitialise les données de démonstration. Refusé en production."""
    if not config.demo_enabled():
        raise HTTPException(403, "Réinitialisation réservée au profil de démonstration.")
    repositories.clear_alerts(session)
    audit.record(session, user.username, user.role, "alert.reset", "all", "success", cid(request))
