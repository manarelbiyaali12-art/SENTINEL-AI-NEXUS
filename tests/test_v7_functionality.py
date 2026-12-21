"""Run against original Windows dependency lock: pytest tests/test_v7_functionality.py -q."""
from fastapi.testclient import TestClient
from apps.api.app.main import app

V1="/api/v1"

def test_historical_explanation_without_arbitrary_prediction(as_role,service):
    admin=as_role("administrator")
    tx=service.scenarios()[0]["id"]
    assert admin.get(V1+"/explain/transaction/"+tx).status_code==200
    assert admin.get(V1+"/explain/transaction/UNKNOWN").status_code==404
    detail=admin.get(V1+"/transactions/"+tx).json()
    assert admin.post(V1+"/predict",json=detail["features"]).status_code==403
    assert TestClient(app).get(V1+"/explain/transaction/"+tx).status_code==401

def test_admin_automatic_alerts_and_read_only_roles(as_role,service):
    admin=as_role("administrator")
    viewer=as_role("viewer")
    first=int((service.demo_scores>=service.predictor.threshold).argmax())
    tx=service.summary(first)["id"]
    # Reset in isolated test DB (never a real user database).
    assert admin.delete(V1+"/alerts").status_code in (200,204)
    opts={"start":first,"limit":1,"speed":10}
    assert viewer.get(V1+"/stream",params=opts).status_code==200
    assert not viewer.get(V1+"/alerts").json()
    assert admin.get(V1+"/stream",params=opts).status_code==200
    assert admin.get(V1+"/stream",params=opts).status_code==200
    matches=[a for a in admin.get(V1+"/alerts").json() if a["transaction_id"]==tx]
    assert len(matches)==1
    assert admin.patch(V1+"/alerts/"+str(matches[0]["id"]),json={"status":"under_review"}).status_code==403
