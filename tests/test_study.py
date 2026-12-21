import json
from pathlib import Path
import numpy as np
import pytest
from fastapi.testclient import TestClient
from apps.api.app.main import app
from ml.training.study import choose_threshold
from ml.config import ROOT


def test_ties_and_unreachable_precision():
    assert choose_threshold([0,1],[.9,.9]) is None
    assert choose_threshold([0,1,1],[.2,.4,.6]) == .4


def test_report_and_selection():
    root=ROOT/'reports/study'
    report=json.loads((root/'study.json').read_text())
    locked=json.loads((root/'selection.json').read_text())
    assert report['selected']==locked['selected']
    ref=report['models']['Forêt active']['test']
    for name,m in report['models'].items():
        assert 'test' not in locked['models'][name]
        assert m['threshold']==locked['models'][name]['threshold']
        assert m['test']['tp']==ref['tp']+m['recovered']-m['lost']
        assert sum(m['test'][k] for k in ('tp','fp','tn','fn'))==report['rows'][-1]


def test_audit_data(as_role):
    c=as_role('fraud_analyst')
    payload=c.get('/operations/study.json').json()
    audit=payload['audit']
    assert len(audit['cases'])==18
    for row in audit['cases']:
        assert audit['base']+sum(row['contributions'].values())==pytest.approx(row['score'],abs=1e-6)
    curve=np.array(payload['curve'])
    assert curve[350].tolist()==[56,9]
    assert np.all(np.diff(curve,axis=0)<=0)
    assert curve[0].sum()==audit['n']


def test_access_control(lifespan_app):
    for filename in ['study.json','study.html']:
        assert TestClient(app).get('/operations/'+filename,follow_redirects=False).status_code==303
