"""Read-only operational observations; evaluation does not train or promote models."""
import csv, io, time, hashlib, json
from functools import lru_cache
from typing import Literal
from ml import config as ml_config
from ml.inference.predictor import FraudPredictor
from collections import Counter
import numpy as np
from fastapi import APIRouter, Depends, HTTPException, UploadFile, Request
from sqlalchemy.orm import Session
from apps.api.app import audit, config
from apps.api.app.database import get_session
from apps.api.app.dependencies import get_service
from apps.api.app.security import require, Principal
from apps.api.app.routes.predictions import parse_csv
from ml.evaluation import metrics as M

router = APIRouter(tags=['operations'])

def evaluate(y, scores, threshold):
    y, scores = np.asarray(y), np.asarray(scores)
    both = len(np.unique(y)) == 2
    return {'rows':len(y), 'frauds':int(y.sum()), 'prevalence':float(y.mean()),
            'metrics': {**M.threshold_metrics(y,scores,threshold),
                        **(M.ranking_metrics(y,scores) if both else {'average_precision':None,'roc_auc':None,'brier':float(np.mean((y-scores)**2))})},
            'calibration':M.calibration_bins(y,scores), 'score_histogram':np.histogram(scores,bins=10,range=(0,1))[0].tolist()}

@router.get('/operations/model', dependencies=[Depends(require('model:read'))])
def model_health(service=Depends(get_service)):
    p=service.predictor
    start=time.perf_counter(); scores=p.scores(service.demo); elapsed=(time.perf_counter()-start)*1000
    return {'version':p.version,'sha256':p.sha256,'trees':len(p.model.estimators_), 'threshold':p.threshold,
            'source':'historical replay, enriched in fraud; not independent evaluation',
            'replay':evaluate(service.demo.Class.to_numpy(),scores,p.threshold),
            'batch_inference_ms':elapsed,'historical':service.report['models']['Random Forest'],
            'neural_artifacts':'historical results only; saved MLP/AE weights not supplied',
            'candidate_promoted':False}

@router.post('/operations/evaluate')
async def evaluate_csv(file: UploadFile, request: Request, user: Principal=Depends(require('predict')), session: Session=Depends(get_session), service=Depends(get_service)):
    content=await file.read(config.MAX_CSV_BYTES+1)
    if len(content)>config.MAX_CSV_BYTES: raise HTTPException(413,'CSV trop volumineux.')
    try:
        rows=[r for r in csv.reader(io.StringIO(content.decode('utf-8-sig')),strict=True) if r]
    except (UnicodeError,csv.Error): raise HTTPException(422,'CSV invalide.') from None
    features=service.predictor.features
    if not rows or len(rows[0])!=len(features)+1 or set(rows[0])!=set(features+['Class']):
        raise HTTPException(422,'Colonnes exactes : V1 à V28, Amount, Class.')
    if not 1<=len(rows)-1<=config.MAX_CSV_ROWS: raise HTTPException(422,'Nombre de lignes invalide.')
    idx=rows[0].index('Class'); labels=[]; stream=io.StringIO(); w=csv.writer(stream)
    w.writerow([v for i,v in enumerate(rows[0]) if i!=idx])
    for n,row in enumerate(rows[1:],2):
        if len(row)!=len(rows[0]) or row[idx] not in ('0','1'): raise HTTPException(422,f'Ligne {n} : classe 0 ou 1 attendue.')
        labels.append(int(row[idx]));w.writerow([v for i,v in enumerate(row) if i!=idx])
    data=parse_csv(stream.getvalue().encode(),features)
    scores=service.predictor.scores(service.predictor.frame(data))
    result=evaluate(labels,scores,service.predictor.threshold)
    audit.record(session,user.username,user.role,'model.evaluate',f'{len(data)} rows','success',getattr(request.state,'correlation_id',''))
    return {**result,'dataset_sha256':hashlib.sha256(content).hexdigest(),'source':'user-uploaded labelled data; independence not verified','model_version':service.predictor.version,'threshold':service.predictor.threshold}

@router.get('/operations/diagnostics', dependencies=[Depends(require('model:read'))])
def validation_diagnostics(service=Depends(get_service)):
    from ml.evaluation.diagnostics import diagnostics
    data=service.validation
    return diagnostics(data.y,data.score,data.amount,service.predictor.threshold)

from fastapi import Query

@router.get('/operations/business-policy', dependencies=[Depends(require('model:read'))])
def explore_policy(review_cost: float = Query(5, ge=0, le=100000),
                   missed_penalty: float = Query(100, ge=0, le=1000000),
                   loss_fraction: float = Query(1, ge=0, le=1),
                   capacity: int = Query(200, ge=0, le=1000000), service=Depends(get_service)):
    from ml.evaluation.business import business_policy
    v = service.validation
    return business_policy(v.y, v.score, v.amount, service.predictor.threshold,
                           review_cost, missed_penalty, loss_fraction, capacity)

@lru_cache(maxsize=2)
def experimental_candidate(name):
    # Only a prepackaged, integrity-checked local artifact is loaded; no upload or promotion.
    from sklearn.exceptions import InconsistentVersionWarning
    try:
        predictor = FraudPredictor(ml_config.MODEL_PATH.parent / 'candidates' / f'{name}_forest.joblib')
    except (RuntimeError, InconsistentVersionWarning, OSError) as exc:
        raise HTTPException(503, 'Candidat incompatible ou indisponible dans cet environnement.') from exc
    meta = json.loads((ml_config.REPORTS / f'retraining_{name}' / 'candidate_report.json').read_text(encoding='utf-8'))
    if predictor.sha256 != meta['model_sha256']:
        raise HTTPException(503, 'Empreinte du candidat incompatible avec son rapport.')
    return predictor

@router.get('/operations/retraining', dependencies=[Depends(require('model:read'))])
def retraining_report(candidate: Literal['strict','retrospective']='strict'):
    path=ml_config.REPORTS / f'retraining_{candidate}.json'
    if not path.exists(): raise HTTPException(503,'Rapport de réentraînement indisponible.')
    report = json.loads(path.read_text(encoding='utf-8'))
    # Older retrospective report predates the explicit flag; preserve original file.
    report.setdefault('strict_feature_dedup', False)
    return report

@router.get('/operations/retraining/compare', dependencies=[Depends(require('predict'))])
def compare_candidate(tx_id: str, candidate: Literal['strict','retrospective']='strict', service=Depends(get_service)):
    try: values=service.features_of(tx_id)
    except KeyError: raise HTTPException(404,'Transaction inconnue.') from None
    c=experimental_candidate(candidate); a=service.predictor
    return {'scope':'Comparaison expérimentale sur transaction historique ; aucune décision ni promotion.',
            'transaction_id':tx_id,'candidate_name':candidate,'active':a.predict_one(values),'candidate':c.predict_one(values)}

@router.get('/operations/neural-live', dependencies=[Depends(require('data:read'))])
def neural_live(tx_id: str, kind: Literal['mlp','ae']='mlp', service=Depends(get_service)):
    """Experimental inference on a known transaction; no alert writes."""
    from ml.inference.neural_runtime import load, forward
    try:
        values=service.features_of(tx_id)
    except KeyError:
        raise HTTPException(404,'Transaction inconnue.') from None
    try:
        bundle=load()
        if bundle is None:
            return {'available':False,'reason':'Entraînement neuronal requis (09_ENTRAINER_NEURONES.bat).'}
        result=forward(bundle,kind,values)
    except (RuntimeError,ValueError,OSError,KeyError):
        raise HTTPException(503,'Artefact neuronal incompatible ou indisponible.') from None
    return {'available':True,'transaction_id':tx_id,**result,
            'test_ap':bundle['models'][kind]['test_ap'],'test_rows':bundle['splits'][2]['rows']}
