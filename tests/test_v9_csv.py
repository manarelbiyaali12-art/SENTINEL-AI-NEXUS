from pathlib import Path
import pytest

DATA=Path(__file__).resolve().parents[1]/"examples"

def analyze(as_role, role="fraud_analyst", train=False, content=None):
    if content is None:
        content=(DATA/"REJEU_HISTORIQUE_ETIQUETE.csv").read_bytes()
    return as_role(role).post("/api/v1/predict/file",params={"train":train},files={"file":("batch.csv",content,"text/csv")})

@pytest.mark.parametrize("role",["viewer","administrator","auditor"])
def test_v9_predict_access(as_role,role):
    assert analyze(as_role,role,content=b"Amount").status_code==403

def test_v9_csv(as_role):
    result=analyze(as_role).json()
    assert (result["total"],result["known"],result["training"])==(1583,74,0)
    assert sum(r["flag"] for r in result["results"])==65
    assert sum(r["flag"] and r["label"]==1 for r in result["results"])==56

def test_v9_holdout(as_role,service):
    threshold=service.predictor.threshold
    result=analyze(as_role,train=True).json()
    assert result["training"]==1266 and len(result["results"])==317
    assert service.predictor.threshold==threshold
    assert result["threshold"]==0.5

def test_v9_unlabelled(as_role):
    data=(DATA/"REJEU_100_TRANSACTIONS.csv").read_bytes()
    assert analyze(as_role,content=data).json()["known"] is None
    assert analyze(as_role,content=data,train=True).status_code==422
    assert analyze(as_role,content=b"Amount,Class").status_code==422
