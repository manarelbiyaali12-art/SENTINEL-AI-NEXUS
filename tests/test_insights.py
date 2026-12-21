"""Routes d'analyse : les chiffres doivent venir des artefacts et correspondre à metrics.json."""
import json

import pytest

from ml import config

V1 = "/api/v1"


def test_executive_numbers_match_the_evaluation_report(as_role):
    data = as_role("viewer").get(f"{V1}/executive").json()
    ref = json.loads((config.REPORTS / "metrics.json").read_text(encoding="utf-8"))["models"]["Random Forest"]["test"]
    assert data["last_evaluation"]["average_precision"] == ref["average_precision"]
    assert (data["last_evaluation"]["tp"], data["last_evaluation"]["fp"], data["last_evaluation"]["fn"]) == (ref["tp"], ref["fp"], ref["fn"])
    assert data["simulation"]["source"] == "simulation" and data["workload"]["source"] == "live"
    assert data["simulation"]["frauds_caught"] <= data["simulation"]["labelled_frauds"]


def test_monitoring_is_restricted_and_measures_latency(as_role):
    assert as_role("viewer").get(f"{V1}/monitoring").status_code == 403
    d = as_role("auditor").get(f"{V1}/monitoring").json()
    assert d["live"]["inference_ms_median"] > 0 and len(d["model_sha256"]) == 64
    assert {f["level"] for f in d["features"]} <= {"stable", "moderate", "drift"}


def test_model_hash_reported_is_the_verified_one(as_role, service):
    d = as_role("auditor").get(f"{V1}/monitoring").json()
    assert d["model_sha256"] == service.predictor.sha256


def test_data_profile_is_consistent_with_the_baseline(as_role):
    d = as_role("viewer").get(f"{V1}/data/profile").json()
    assert d["classes"]["fraud"] == 473 and d["classes"]["legit"] + d["classes"]["fraud"] == 283726
    assert sum(s["rows"] for s in d["splits"]) == 283726 and [s["frauds"] for s in d["splits"]] == [342, 57, 74]
    assert sum(d["amount"]["legit"]) == d["classes"]["legit"]


def test_science_and_neural_artifacts_are_complete(as_role):
    s = as_role("viewer").get(f"{V1}/science").json()
    assert len(s["learning_curve"]) == 5 and len(s["stability"]["runs"]) == 5
    n = as_role("viewer").get(f"{V1}/neural").json()
    assert n["rows"][0]["tp"] == 56 and n["rows"][0]["fp"] == 9 and n["rows"][0]["fn"] == 18   # Random Forest officiel inchangé
    assert all(r["ap_test"] <= 1 for r in n["rows"])


@pytest.mark.parametrize("path", ["/executive", "/monitoring", "/data/profile", "/science", "/neural"])
def test_insights_need_authentication(lifespan_app, path):
    from fastapi.testclient import TestClient
    from apps.api.app.main import app
    assert TestClient(app).get(V1 + path).status_code == 401
