"""Point d'entrée : uvicorn apps.api.app.main:app"""
import logging
import json
import os
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse

from apps.api.app.config import ENV, API_PREFIX, CORS_ORIGINS, PRODUCTION, WEB_DIST
from apps.api.app.database import init_db, SessionLocal
from apps.api.app.security import current_user
from apps.api.app.dependencies import get_service
from apps.api.app.middleware import guard
from apps.api.app.routes import alerts, auth, insights, model, predictions, transactions, pipeline, operations, behavior
from apps.api.app.seed import seed

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    from apps.api.app import config
    if config.PRODUCTION and (len(config.SECRET_KEY) < 32 or config.SECRET_KEY.startswith("REPLACE_")):
        raise RuntimeError("Production: SENTINEL_SECRET_KEY (32 caractères minimum) obligatoire.")
    if config.PRODUCTION and not config.DATABASE_URL.startswith("postgresql"):
        raise RuntimeError("Production: PostgreSQL obligatoire pour ce profil.")
    if config.ENV not in {"test", "workstation", "banking", "production"}:
        raise RuntimeError("Unknown environment profile.")
    init_db()
    seed()
    behavior.get_behavior()
    get_service()  # charge le modèle (après vérification d'intégrité) au démarrage
    logging.info("Random Forest et CatBoost chargés")
    yield


app = FastAPI(title="SENTINEL AI API", version="9.0.0", lifespan=lifespan,
              docs_url=None if PRODUCTION or ENV == "banking" else "/docs", redoc_url=None, openapi_url=None if PRODUCTION or ENV == "banking" else "/openapi.json")
app.middleware("http")(guard)
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_credentials=True,
                   allow_methods=["GET", "POST", "PATCH", "DELETE"], allow_headers=["Content-Type", "X-CSRF-Token", "X-Request-ID"])


@app.exception_handler(RequestValidationError)
async def invalid_request(_request: Request, error: RequestValidationError):
    """On ne renvoie pas la valeur reçue : NaN n'est pas du JSON et provoquait une erreur 500."""
    fields = sorted({str(e["loc"][-1]) for e in error.errors()})
    return JSONResponse(status_code=422, content={"detail": f"Entrée invalide : {', '.join(fields[:8])}"})


@app.exception_handler(Exception)
async def unexpected(request: Request, error: Exception):
    """Aucun détail interne dans la réponse ; l'identifiant de corrélation permet de retrouver l'erreur dans les logs."""
    cid = getattr(request.state, "correlation_id", "")
    logging.exception("Erreur non prévue [%s]", cid)
    return JSONResponse(status_code=500, content={"detail": "Erreur interne.", "correlation_id": cid})


for module in (model, auth, predictions, transactions, alerts, insights, pipeline, operations, behavior):
    app.include_router(module.router, prefix=API_PREFIX)





@app.get("/{path:path}", include_in_schema=False)
def web(path: str, request: Request):
    """Sert l'interface compilée : une seule commande suffit pour la démo."""
    if (PRODUCTION or ENV == "banking") and path in {"docs", "redoc", "openapi.json", "docs/oauth2-redirect"}:
        raise HTTPException(404, "Introuvable")
    if path.startswith("account-recovery"):
        from apps.api.app import config
        if config.banking_enabled():
            raise HTTPException(404, "Introuvable")
    if path.split("/")[0] in {"api", "media", "university", "academy", "demo", "exam", "exams", "learning", "nexus-learning.js", "nexus-learning.css"} or not WEB_DIST.exists():
        raise HTTPException(404, "Introuvable")
    target = (WEB_DIST / path).resolve()
    public = {"login", "favicon.svg", "og.png", "professional.css", "professional.js", "account-recovery/index.html", "account-recovery/recovery.css", "account-recovery/recovery.js"}
    if path not in public and not (path.startswith("assets/") and target.is_file() and target.is_relative_to((WEB_DIST / "assets").resolve())):
        with SessionLocal() as session:
            try:
                current_user(request, session)
            except HTTPException as exc:
                if exc.status_code == 401:
                    return RedirectResponse("/login", status_code=303, headers={"Cache-Control": "no-store"})
                raise

    if path.split("/")[0] == "cinema":
        raise HTTPException(404, "Introuvable")
    if path and target.is_file() and target.is_relative_to(WEB_DIST.resolve()):
        return FileResponse(target, headers={"Cache-Control": "no-store"} if not path.startswith("assets/") else None)
    return FileResponse(WEB_DIST / "index.html", headers={"Cache-Control": "no-store"})
