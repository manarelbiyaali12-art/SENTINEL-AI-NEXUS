"""Routes : transactions de démonstration, scénarios et flux temps réel (SSE)."""
import asyncio
import json

from fastapi import APIRouter, Depends, Query, Request, HTTPException
from fastapi.responses import StreamingResponse

from apps.api.app import repositories
from apps.api.app.database import SessionLocal
from apps.api.app.dependencies import features_or_404, get_service
from apps.api.app.security import require, current_user
from apps.api.app.permissions import can

router = APIRouter(tags=["transactions"])


@router.get("/transactions", dependencies=[Depends(require("data:read"))])
def transactions(service=Depends(get_service)):
    return service.transactions()


@router.get("/transactions/{tx_id}", dependencies=[Depends(require("data:read"))])
def transaction(tx_id: str, service=Depends(get_service)):
    features = features_or_404(service, tx_id)
    return {**service.summary(service.index[tx_id]), "features": features}


@router.get("/scenarios", dependencies=[Depends(require("data:read"))])
def scenarios(service=Depends(get_service)):
    return service.scenarios()


@router.get("/stream", dependencies=[Depends(require("data:read"))])
async def stream(request: Request, start: int = Query(0, ge=0), speed: int = Query(1, ge=1, le=10),
                 limit: int | None = Query(None, ge=1), service=Depends(get_service)):
    """Server-Sent Events : le serveur pousse une transaction analysée à la fois.

    Pause = le navigateur ferme la connexion ; reprise = il la rouvre avec `start`.
    """
    end = len(service.demo) if limit is None else min(len(service.demo), start + limit)

    async def events():
        for i in range(start, end):
            if await request.is_disconnected():
                return
            # Revalidate the session throughout the stream; a revoked session must not keep receiving data.
            with SessionLocal() as session:
                try:
                    actor = current_user(request, session)
                except HTTPException:
                    return
                if not can(actor.role, "data:read"):
                    return
                tx = service.score_live(i)
                # Read-only roles may replay data but cannot create alerts.
                if tx["is_fraud"] and (can(actor.role, "alerts:create") or can(actor.role, "alerts:generate")):
                    tx["alert_id"] = repositories.create_alert(session, tx).id
            yield f"data: {json.dumps(tx)}\n\n"
            await asyncio.sleep(1.0 / speed)
        yield "event: end\ndata: {}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache"})
