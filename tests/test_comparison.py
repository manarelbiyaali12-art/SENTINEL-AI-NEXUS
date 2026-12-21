import json
from fastapi.testclient import TestClient
from apps.api.app.main import app
from ml.config import ROOT
from ml.training.compare import measure


def test_scores_equal_to_threshold_are_alerts():
    import numpy as np
    result = measure([1, 0, 1, 0], np.array([.35, .36, .20, .1]), .35)
    assert [result[k] for k in ("tp", "fp", "fn", "tn")] == [1, 1, 1, 1]


def test_report_matches_served_data(as_role):
    report = json.loads((ROOT/"reports/comparison/comparison.json").read_text(encoding="utf8"))
    client = as_role("fraud_analyst")
    assert client.get("/operations/comparison.json").json() == report
    models = report["results"]
    assert report["selected"] == max(models, key=lambda m: models[m]["validation"]["ap"])
    assert len(models) == 4
    for entry in models.values():
        test = entry["test"]
        assert sum(test[k] for k in ("tp", "fp", "fn", "tn")) == report["rows"][-1]
        assert test["tp"] + test["fn"] == 74


def test_comparison_requires_session(lifespan_app):
    for file in ("comparison.json", "comparison.html"):
        result = TestClient(app).get("/operations/"+file, follow_redirects=False)
        assert result.status_code == 303
