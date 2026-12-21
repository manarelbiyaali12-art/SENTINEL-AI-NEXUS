"""Read-only historical replay and isolated what-if scoring."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from apps.api.app.security import require
from ml.behavior.service import get_behavior

router = APIRouter(prefix='/behavior', tags=['comportement'])


class Scenario(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False, strict=True)
    amount: float | None = Field(default=None, gt=0, le=1_000_000_000)


def index(event_id):
    if not 1 <= event_id <= len(get_behavior().rows):
        raise HTTPException(404, 'Opération introuvable.')
    return event_id-1


@router.get('/overview', dependencies=[Depends(require('model:read'))])
def overview():
    return get_behavior().report


@router.get('/events', dependencies=[Depends(require('data:read'))])
def events(mode: Literal['all','alerts','missed','false']='alerts',
           offset: int=Query(0,ge=0,le=100000), size: int=Query(12,ge=1,le=100),
           profile: int|None=Query(None,ge=1,le=100000)):
    return get_behavior().page(mode,offset,size,profile)


@router.get('/events/{event_id}', dependencies=[Depends(require('data:read'))])
def detail(event_id: int):
    return get_behavior().detail(index(event_id))


@router.post('/events/{event_id}/score', dependencies=[Depends(require('predict'))])
def score(event_id: int, body: Scenario):
    return get_behavior().simulate(index(event_id),body.amount)
