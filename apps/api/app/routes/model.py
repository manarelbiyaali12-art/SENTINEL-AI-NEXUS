"""Routes : santé, informations du modèle, métriques, seuil et coût."""
from fastapi import APIRouter, Depends, Query

from apps.api.app.dependencies import get_service
from apps.api.app.security import require

router = APIRouter(tags=["modèle"])


@router.get("/health")
def health():
    """Liveness : public, sans information sensible."""
    return {"status": "ok"}


@router.get("/ready")
def ready(service=Depends(get_service)):
    """Readiness : le modèle est chargé et vérifié. Public, version et seuil seulement."""
    from sqlalchemy import text
    from sqlalchemy.exc import SQLAlchemyError
    from apps.api.app.database import engine
    from fastapi import HTTPException
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError:
        raise HTTPException(503, "Service temporairement indisponible") from None
    from ml.behavior.service import get_behavior
    behavioral = get_behavior()
    return {"status": "ready", "behavioral_ready": bool(behavioral.rows), "model_version": service.predictor.version,
            "n_trees": len(service.predictor.model.estimators_), "threshold": service.predictor.threshold}


@router.get("/metrics", dependencies=[Depends(require("model:read"))])
def metrics(service=Depends(get_service)):
    """Rapport produit par l'entraînement (aucune valeur écrite à la main)."""
    return service.report


@router.get("/threshold", dependencies=[Depends(require("model:read"))])
def threshold(value: float = Query(0.5, ge=0, le=1), cost_fp: float = Query(5, ge=0, le=100_000),
              cost_fn: float = Query(120, ge=0, le=1_000_000), service=Depends(get_service)):
    return service.threshold_analysis(value, cost_fp, cost_fn)
