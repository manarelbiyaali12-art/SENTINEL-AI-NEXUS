"""Identifiant de corrélation, en-têtes de sécurité, limite de débit global."""
import logging
import uuid

from fastapi import Request
from fastapi.responses import JSONResponse

from apps.api.app.config import API_PREFIX, HEAVY_LIMIT_PER_MINUTE, MAX_BODY_BYTES, PRODUCTION, RATE_LIMIT_PER_MINUTE
from apps.api.app.security import client_ip, limiter

log = logging.getLogger("sentinel")
CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
       "font-src 'self' data:; connect-src 'self'; worker-src 'self' blob:; frame-ancestors 'none'; "
       "base-uri 'self'; form-action 'self'; object-src 'none'")
HEAVY = (f"{API_PREFIX}/behavior/", f"{API_PREFIX}/predict", f"{API_PREFIX}/explain", f"{API_PREFIX}/votes", f"{API_PREFIX}/intelligence/trace", f"{API_PREFIX}/operations/evaluate")


async def guard(request: Request, call_next):
    cid = request.headers.get("x-request-id", "")
    cid = cid if 8 <= len(cid) <= 64 and cid.replace("-", "").isalnum() else uuid.uuid4().hex
    request.state.correlation_id = cid
    ip, path = client_ip(request), request.url.path
    declared = request.headers.get("content-length", "0")
    if len(declared) > 12 or not declared.isascii() or not declared.isdigit():
        response = JSONResponse({"detail": "En-tête Content-Length invalide."}, status_code=400)
    elif int(declared) > MAX_BODY_BYTES:
        response = JSONResponse({"detail": "Requête trop volumineuse."}, status_code=413)
    elif request.method in ("POST", "PUT", "PATCH") and path.startswith("/api") and request.headers.get("transfer-encoding"):
        response = JSONResponse({"detail": "Transfert fragmenté non accepté."}, status_code=411)
    elif path.startswith("/api") and not limiter.allow(f"ip:{ip}", RATE_LIMIT_PER_MINUTE, 60):
        response = JSONResponse({"detail": "Trop de requêtes. Réessayez dans une minute."}, status_code=429)
    elif path.startswith(HEAVY) and (request.method == "POST" or path.startswith(f"{API_PREFIX}/explain/transaction/")) and not limiter.allow(f"heavy:{ip}", HEAVY_LIMIT_PER_MINUTE, 60):
        response = JSONResponse({"detail": "Trop d'analyses. Réessayez dans une minute."}, status_code=429)
    else:
        response = await call_next(request)
    response.headers["X-Request-ID"] = cid
    response.headers["Content-Security-Policy"] = CSP
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if path.startswith("/api"):
        response.headers["Cache-Control"] = "no-store"
    if PRODUCTION:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response
