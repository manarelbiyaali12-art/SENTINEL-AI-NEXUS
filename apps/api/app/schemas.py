"""Schémas Pydantic : toute entrée est validée avant d'atteindre le modèle."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, create_model

from ml import config


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


# Les champs sont générés à partir de la liste des variables du modèle,
# l'API ne peut donc pas diverger de l'entraînement.
_fields = {name: (float, Field(ge=-500, le=500)) for name in config.FEATURES if name != "Amount"}
_fields["Amount"] = (float, Field(ge=0, le=1_000_000))
TransactionInput = create_model("TransactionInput", __base__=_Strict, **_fields)

Status = Literal["new", "assigned", "under_review", "escalated", "resolved"]
Resolution = Literal["confirmed_fraud", "false_positive"]


class AlertOpen(_Strict):
    transaction_id: str = Field(pattern=r"^TX-\d{5}$")


class AlertUpdate(_Strict):
    status: Status | None = None
    assignee: str | None = Field(default=None, max_length=60)
    resolution: Resolution | None = None
    reason: str | None = Field(default=None, min_length=3, max_length=500)


class NoteInput(_Strict):
    text: str = Field(min_length=1, max_length=1000)
