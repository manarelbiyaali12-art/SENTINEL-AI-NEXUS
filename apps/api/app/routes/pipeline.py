"""Trace of real inference steps; no simulated approval or automatic case creation."""
from time import perf_counter
from fastapi import APIRouter, Depends, Request, HTTPException
from apps.api.app import config, audit
from apps.api.app.database import get_session
from apps.api.app.dependencies import get_service
from apps.api.app.schemas import TransactionInput
from apps.api.app.security import require, Principal
from sqlalchemy.orm import Session

router=APIRouter(tags=['intelligence'])

@router.get('/profile')
def profile():
    return {'demo_enabled':False,'passwordless_demo_enabled':False,'environment':config.ENV,'mfa_required':config.banking_enabled(),'source':'historical replay / submitted feature vectors'}

@router.post('/intelligence/trace')
def trace(tx: TransactionInput, request: Request, user: Principal=Depends(require('predict')), session: Session=Depends(get_session), service=Depends(get_service)):
    stages=[]
    def run(name,fn):
        start=perf_counter(); result=fn(); stages.append({'name':name,'duration_ms':round((perf_counter()-start)*1000,4),'state':'completed'}); return result
    values=run('input',tx.model_dump)
    frame=run('preprocessing',lambda:service.predictor.frame([values]))
    votes=run('forest',lambda:service.explainer.votes(values))
    score=run('scoring',lambda:float(service.predictor.scores(frame)[0]))
    explanation=run('shap',lambda:service.explainer.local(values))
    if abs(score-votes['mean'])>1e-6 or abs(score-explanation['score'])>1e-6:
        raise HTTPException(503,'Incohérence de calcul du modèle.')
    decision=run('decision',lambda: {'alert_recommended':score>=service.predictor.threshold,'risk_level':service.predictor.risk_level(score)})
    run('audit',lambda:audit.record(session,user.username,user.role,'intelligence.trace','single inference','success',getattr(request.state,'correlation_id','')))
    return {'stages':stages,'validation':'Pydantic schema accepted (duration not instrumented)','features':values,'preprocessed':{k:float(frame.iloc[0][k]) for k in frame.columns},'votes':votes['trees'],'score':score,'threshold':service.predictor.threshold,'model_version':service.predictor.version,'explanation':explanation,'decision':decision,'human_review':'pending; no case opened automatically','source':'submitted feature vector','correlation_id':getattr(request.state,'correlation_id','')}
