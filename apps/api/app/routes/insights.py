"""Routes de lecture : synthèse exécutive, observatoire MLOps, données, études scientifiques, laboratoire neuronal.

Chaque réponse porte un champ `source` : historical (jeu étiqueté), simulation (rejeu), live (mesure du système en cours).
Les fichiers lus sont ceux produits par l'entraînement et par ml/experiments/extra_studies.py : rien n'est écrit à la main.
"""
import json
import time
from collections import Counter

import numpy as np
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from apps.api.app.database import Alert, get_session
from apps.api.app.dependencies import get_service
from apps.api.app.security import require
from ml import config

router = APIRouter(tags=["analyses"])


def artifact(name: str) -> dict:
    path = config.REPORTS / name
    if not path.exists():
        raise HTTPException(503, f"Artefact {name} absent : lancez python -m ml.experiments.extra_studies.")
    return json.loads(path.read_text(encoding="utf-8"))


@router.get("/executive", dependencies=[Depends(require("data:read"))])
def executive(session: Session = Depends(get_session), service=Depends(get_service)):
    txs = service.transactions()
    scores = np.array([t["score"] for t in txs])
    alerts = list(session.scalars(select(Alert)))
    report = service.report
    rf = report["models"]["Random Forest"]
    thr = service.predictor.threshold
    flagged = [t for t in txs if t["is_fraud"]]
    return {
        "simulation": {"source": "simulation", "note": "Rejeu d'un échantillon du jeu de test, pas un flux bancaire réel.",
                       "transactions": len(txs), "amount_total": round(float(sum(t["amount"] for t in txs)), 2),
                       "flagged": len(flagged), "alert_rate": round(len(flagged) / len(txs), 4),
                       "labelled_frauds": sum(t["label"] for t in txs), "frauds_caught": sum(t["label"] for t in flagged),
                       "score_histogram": np.histogram(scores, bins=10, range=(0, 1))[0].tolist()},
        "workload": {"source": "live", "cases": len(alerts), "by_status": dict(Counter(a.status for a in alerts)),
                     "by_analyst": dict(Counter(a.assignee or "—" for a in alerts)),
                     "unassigned_open": sum(1 for a in alerts if not a.assignee and a.status != "resolved")},
        "model": {"source": "live", "version": service.predictor.version, "trees": len(service.predictor.model.estimators_), "threshold": thr,
                  "status": "ready"},
        "last_evaluation": {"source": "historical", "generated_at": report["generated_at"], "split": "test",
                            "average_precision": rf["test"]["average_precision"], "precision": rf["test"]["precision"],
                            "recall": rf["test"]["recall"], "tp": rf["test"]["tp"], "fp": rf["test"]["fp"], "fn": rf["test"]["fn"]},
    }


@router.get("/monitoring", dependencies=[Depends(require("monitoring:read"))])
def monitoring(service=Depends(get_service)):
    """Artefact historique + mesure de latence faite à l'instant (live)."""
    data = artifact("monitoring.json")
    frame = service.predictor.frame([service.features_of("TX-00001")] * 1)
    times = []
    for _ in range(30):
        start = time.perf_counter()
        service.predictor.scores(frame)
        times.append((time.perf_counter() - start) * 1000)
    data["live"] = {"source": "live", "inference_ms_median": round(float(np.median(times)), 2), "inference_ms_p95": round(float(np.percentile(times, 95)), 2),
                    "samples": len(times), "note": "Une transaction à la fois, mesuré sur la machine qui héberge l'API."}
    return data


@router.get("/data/profile", dependencies=[Depends(require("data:read"))])
def data_profile():
    return artifact("data_profile.json")


@router.get("/science", dependencies=[Depends(require("model:read"))])
def science():
    return artifact("science_extra.json")


@router.get("/neural", dependencies=[Depends(require("model:read"))])
def neural():
    return artifact("neural_lab.json")
