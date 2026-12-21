"""Le service est créé une seule fois, puis réutilisé par toutes les routes."""
from functools import lru_cache

from fastapi import HTTPException

from apps.api.app.services import SentinelService


@lru_cache
def get_service() -> SentinelService:
    return SentinelService()


def features_or_404(service: SentinelService, tx_id: str) -> dict:
    try:
        return service.features_of(tx_id)
    except KeyError:
        raise HTTPException(404, f"Transaction inconnue : {tx_id}") from None
