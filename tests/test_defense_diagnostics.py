from fastapi.testclient import TestClient
from apps.api.app.main import app
from ml.evaluation.diagnostics import diagnostics,wilson

def test_diagnostics_validation(as_role,service):
    assert TestClient(app).get('/api/v1/operations/diagnostics').status_code==401
    r=as_role('viewer').get('/api/v1/operations/diagnostics');assert r.status_code==200,r.text
    d=r.json();assert d['rows']==len(service.validation);assert d['frauds']==int(service.validation.y.sum());assert d['official']['tp']==43
    assert d['official']['fp']==5 and d['official']['fn']==14
    assert abs(d['ranking']['average_precision']-service.report['models']['Random Forest']['validation']['average_precision'])<1e-9
    assert all(a['alerts']>=b['alerts'] for a,b in zip(d['sweep'],d['sweep'][1:]))
    assert sum(g['rows'] for g in d['amount_groups'])==d['rows']
    assert service.predictor.threshold==.35

def test_diagnostic_small_fixture():
    d=diagnostics([0,0,1,1],[.1,.8,.4,.9],[0,10,100,500],.5)
    assert d['official']['tp']==1 and d['official']['fp']==1
    assert d['official']['fn']==1 and d['official']['tn']==1
    assert wilson(0,0) is None and wilson(1,2)[0]<.5<wilson(1,2)[1]
    assert d['sweep'][0]['alerts']==4 and d['sweep'][-1]['alerts']==0
