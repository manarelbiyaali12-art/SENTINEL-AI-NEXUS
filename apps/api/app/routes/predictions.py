"""Routes : prédiction, import CSV, explications et arbres."""
import csv
import io

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile
from pydantic import ValidationError

from apps.api.app.config import MAX_CSV_BYTES, MAX_CSV_ROWS
from apps.api.app.dependencies import features_or_404, get_service
from apps.api.app.schemas import TransactionInput
from apps.api.app.security import require

router = APIRouter(tags=["prédiction"])


@router.post("/predict", dependencies=[Depends(require("predict"))])
def predict(tx: TransactionInput, service=Depends(get_service)):
    return service.predictor.predict_one(tx.model_dump())


def parse_csv(content: bytes, features: list[str]) -> list[dict]:
    """Lit le CSV et applique à chaque ligne le MÊME schéma que /predict.

    Mêmes bornes, mêmes refus (montant négatif, NaN, infini, texte, colonne inconnue).
    """
    try:
        rows = list(csv.reader(io.StringIO(content.decode("utf-8-sig"))))
    except (UnicodeDecodeError, csv.Error):
        raise HTTPException(422, "CSV illisible (encodage UTF-8 attendu).") from None
    rows = [r for r in rows if r]  # lignes vides ignorées
    if not rows:
        raise HTTPException(422, "Fichier vide.")
    header = [name.strip() for name in rows[0]]
    if len(header) != len(set(header)) or set(header) != set(features):
        raise HTTPException(422, "Colonnes attendues : exactement V1 à V28 et Amount.")
    if not 1 <= len(rows) - 1 <= MAX_CSV_ROWS:
        raise HTTPException(422, f"Le fichier doit contenir de 1 à {MAX_CSV_ROWS} lignes.")
    valid = []
    for line, values in enumerate(rows[1:], start=2):
        if len(values) != len(header):
            raise HTTPException(422, f"Ligne {line} : {len(values)} valeurs pour {len(header)} colonnes.")
        try:
            valid.append(TransactionInput.model_validate(dict(zip(header, values))).model_dump())
        except ValidationError as error:
            first = error.errors()[0]
            raise HTTPException(422, f"Ligne {line}, colonne {first['loc'][0]} : valeur invalide.") from None
    return valid


@router.post("/predict/batch", dependencies=[Depends(require("predict"))])
async def predict_batch(file: UploadFile, service=Depends(get_service)):
    content = await file.read(MAX_CSV_BYTES + 1)
    if len(content) > MAX_CSV_BYTES:
        raise HTTPException(413, "Fichier trop volumineux (2 Mo maximum).")
    rows = parse_csv(content, service.predictor.features)
    scores = service.predictor.scores(service.predictor.frame(rows))
    return {"count": len(rows),
            "alerts": int((scores >= service.predictor.threshold).sum()),
            "scores": [round(float(s), 4) for s in scores]}


@router.post("/explain", dependencies=[Depends(require("predict"))])
def explain(tx: TransactionInput, service=Depends(get_service)):
    return service.explainer.local(tx.model_dump())


@router.get("/explain/summary", dependencies=[Depends(require("data:read"))])
def explain_summary(service=Depends(get_service)):
    return service.shap_summary


@router.get("/explain/transaction/{tx_id}", dependencies=[Depends(require("data:read"))])
def explain_transaction(tx_id: str, service=Depends(get_service)):
    """Explain an existing historical transaction without granting arbitrary prediction access."""
    return service.explainer.local(features_or_404(service, tx_id))


@router.get("/forest/{tree_index}", dependencies=[Depends(require("data:read"))])
def tree(tree_index: int, tx_id: str, depth: int = Query(3, ge=1, le=5), service=Depends(get_service)):
    if not 0 <= tree_index < len(service.predictor.model.estimators_):
        raise HTTPException(404, "Arbre inexistant.")
    return {**service.explainer.tree(tree_index, features_or_404(service, tx_id), depth), "transaction_id": tx_id}


@router.get("/votes/{tx_id}", dependencies=[Depends(require("data:read"))])
def votes(tx_id: str, service=Depends(get_service)):
    return {**service.explainer.votes(features_or_404(service, tx_id)), "transaction_id": tx_id,
            "threshold": service.predictor.threshold}


@router.post("/votes", dependencies=[Depends(require("predict"))])
def votes_of_values(tx: TransactionInput, service=Depends(get_service)):
    """Vote de chaque arbre pour des valeurs saisies (utilisé par le Studio)."""
    return service.explainer.votes(tx.model_dump())

# Independent, request-scoped evaluation. No uploaded model is ever loaded.
from threading import BoundedSemaphore
from fastapi import Request
from apps.api.app.database import get_session
from apps.api.app import audit

_csv_slots = BoundedSemaphore(2)


def _csv_input(raw, features):
    import math
    try:
        reader = csv.reader(io.StringIO(raw.decode("utf-8-sig")), strict=True)
        header = [x.strip() for x in next(reader)]
        names = set(header)
        if (len(names) != len(header) or not set(features) <= names or
                names - set(features) - {"Class", "Time"}):
            raise HTTPException(422, "Colonnes requises : V1 à V28 et Amount. Class et Time sont facultatives.")
        rows = []
        for index, values in enumerate(reader, 2):
            if not values:
                continue
            if len(rows) >= MAX_CSV_ROWS or len(values) != len(header):
                raise HTTPException(422, f"Ligne {index} invalide ou limite de {MAX_CSV_ROWS} lignes dépassée.")
            row = dict(zip(header, values))
            if "Class" in names and row["Class"] not in ("0", "1"):
                raise HTTPException(422, f"Ligne {index} : Class doit valoir 0 ou 1.")
            try:
                time = float(row.get("Time", index))
                if not math.isfinite(time):
                    raise ValueError()
                vector = TransactionInput.model_validate({k: row[k] for k in features}).model_dump()
            except ValueError:
                raise HTTPException(422, f"Ligne {index} : vérifiez les valeurs numériques.") from None
            rows.append((time, index, vector, int(row["Class"]) if "Class" in names else None))
    except (UnicodeError, csv.Error, StopIteration):
        raise HTTPException(422, "CSV UTF-8 avec séparateur virgule attendu.") from None
    if not rows:
        raise HTTPException(422, "Le fichier ne contient aucune transaction.")
    return rows, "Class" in names, "Time" in names


@router.post("/predict/file")
def analyze_file(file: UploadFile, request: Request, train: bool = False,
                 user=Depends(require("predict")), service=Depends(get_service),
                 session=Depends(get_session)):
    if not _csv_slots.acquire(blocking=False):
        raise HTTPException(429, "Deux analyses en cours. Réessayez dans un instant.")
    try:
        raw = file.file.read(MAX_CSV_BYTES + 1)
        if len(raw) > MAX_CSV_BYTES:
            raise HTTPException(413, "Fichier limité à 2 Mo.")
        predictor = service.predictor
        rows, labelled, timed = _csv_input(raw, predictor.features)
        total = len(rows)
        known = sum(r[3] for r in rows) if labelled else None
        cut = 0
        if train:
            from sklearn.ensemble import RandomForestClassifier
            if not labelled or total < 50:
                raise HTTPException(422, "Entraînement : au moins 50 lignes avec Class sont nécessaires.")
            rows.sort(key=lambda r: r[0])
            cut = total * 4 // 5
            while cut and rows[cut-1][0] == rows[cut][0]:
                cut -= 1
            labels = [r[3] for r in rows[:cut]]
            if min(labels.count(0), labels.count(1)) < 2:
                raise HTTPException(422, "Il faut au moins deux exemples de chaque classe dans la partie entraînement.")
            seen = {tuple(r[2].values()) for r in rows[:cut]}
            if any(tuple(r[2].values()) in seen for r in rows[cut:]):
                raise HTTPException(422, "Doublons entre entraînement et test. Dédupliquez les transactions.")
            model = RandomForestClassifier(n_estimators=60, max_depth=12, n_jobs=1,
                                           class_weight="balanced", random_state=42)
            model.fit(predictor.frame([r[2] for r in rows[:cut]]), labels)
            scores = model.predict_proba(predictor.frame([r[2] for r in rows[cut:]]))[:, 1]
            threshold = 0.5
        else:
            scores = predictor.scores(predictor.frame([r[2] for r in rows]))
            threshold = float(predictor.threshold)
        flags = [{"line":r[1],"score":float(s),"flag":bool(s>=threshold),"label":r[3]}
                 for r,s in zip(rows[cut:],scores)]
        audit.record(session,user.username,user.role,"model.sandbox" if train else "model.file",
                     f"{total} rows","success",getattr(request.state,"correlation_id",""))
        return dict(total=total, known=known, training=cut, timed=timed, threshold=threshold, results=flags)
    finally:
        _csv_slots.release()
