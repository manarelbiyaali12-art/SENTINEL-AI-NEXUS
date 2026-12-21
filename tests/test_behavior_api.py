"""Behavioral replay, isolation, permissions and scoring parity."""
from math import exp
import pytest
from fastapi.testclient import TestClient
from apps.api.app.main import app
from ml.behavior.service import get_behavior, psi

BASE='/api/v1/behavior'


def test_profile_and_summary(as_role):
    client=as_role('fraud_analyst')
    result=client.get(BASE+'/overview').json()
    assert [result[k] for k in ['n','tp','fp','fn','profiles']]==[14350,48,4,2,1377]
    assert sum(day['n'] for day in result['daily'])==14350
    assert abs(psi([10,20],[10,20]))<1e-9
    assert result['drift']['count_300'] > .25
    for mode,count in [('alerts',52),('missed',2),('false',4),('all',14350)]:
        page=client.get(BASE+'/events',params={'mode':mode}).json()
        assert page['total']==count
        event=page['rows'][0]
        detail=client.get(BASE+'/events/'+str(event['id'])).json()
        assert all(r['at']<detail['at'] and r['profile']==detail['profile'] for r in detail['previous'])
        assert all(r['profile']==detail['profile'] for r in client.get(
            BASE+'/events',params={'profile':detail['profile'],'mode':'all'}).json()['rows'])


def test_no_anonymous_access(lifespan_app):
    client=TestClient(app)
    for path in ('/overview','/events','/events/1'):
        assert client.get(BASE+path).status_code==401
    assert client.get('/behavior/index.html',follow_redirects=False).status_code==303


def test_authorization_and_csrf(as_role):
    url=BASE+'/events/93/score'
    assert as_role('viewer').post(url,json={}).status_code==403
    client=as_role('fraud_analyst')
    assert client.post(url,json={},headers={'X-CSRF-Token':'invalid'}).status_code==403


@pytest.mark.parametrize('value',[-1,0,1e15,'100',True])
def test_invalid_scenario(value,as_role):
    assert as_role('fraud_analyst').post(BASE+'/events/1/score',json={'amount':value}).status_code==422


def test_input_boundaries(as_role):
    c=as_role('fraud_analyst')
    assert c.get(BASE+'/events/0').status_code==404
    assert c.get(BASE+'/events/14351').status_code==404
    assert c.get(BASE+'/events?size=101').status_code==422
    assert c.get(BASE+'/events?mode=invalid').status_code==422
    assert c.post(BASE+'/events/1/score',json={'truth':True}).status_code==422


def test_score_and_history_immutable(as_role):
    c=as_role('fraud_analyst')
    url=BASE+'/events/93'
    original=c.get(url).json()
    actual=c.post(url+'/score', json={}).json()
    assert actual['score']==pytest.approx(original['score'])
    assert 1/(1+exp(-actual['logit']))==pytest.approx(actual['score'])
    modified=c.post(url+'/score',json={'amount':1000}).json()
    assert modified['score']!=actual['score']
    assert c.get(url).json()==original
    assert not {'truth','profile','time'} & set(get_behavior().model.feature_names_)


def test_both_models_are_ready(lifespan_app):
    ready=TestClient(app).get('/api/v1/ready')
    assert ready.status_code==200
    assert ready.json()['behavioral_ready'] is True
    assert ready.json()['model_version']=='rf-1.0.0'
