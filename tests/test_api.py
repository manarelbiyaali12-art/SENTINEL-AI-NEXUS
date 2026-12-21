"""Tests des routes, des entrées invalides, du flux et de l'investigation."""
import json

import pytest


def features(client, tx="TX-00001"):
    return client.get(f"/api/v1/transactions/{tx}").json()["features"]


def stream(client, **params):
    text = client.get("/api/v1/stream", params=params).text
    return [json.loads(b.removeprefix("data: ")) for b in text.split("\n\n") if b.startswith("data: ")]


def test_health_and_metrics(client):
    assert client.get("/api/v1/health").json()["status"] == "ok"
    assert "Random Forest" in client.get("/api/v1/metrics").json()["models"]


def test_predict_is_consistent_with_dataset_listing(client):
    listed = client.get("/api/v1/transactions").json()[0]
    predicted = client.post("/api/v1/predict", json=features(client)).json()
    assert predicted["score"] == listed["score"]
    assert predicted["is_fraud"] == (predicted["score"] >= predicted["threshold"])


def test_invalid_inputs_are_rejected(client):
    good = features(client)
    for bad in [{}, {**good, "Amount": -5}, {**good, "V1": "abc"}, {**good, "Class": 1}]:
        assert client.post("/api/v1/predict", json=bad).status_code == 422
    assert client.get("/api/v1/transactions/TX-99999").status_code == 404
    assert client.get("/api/v1/forest/9999", params={"tx_id": "TX-00001"}).status_code == 404
    assert client.get("/api/v1/threshold", params={"value": 2}).status_code == 422


def test_csv_batch(client):
    row = features(client)
    csv = ",".join(row) + "\n" + ",".join(str(v) for v in row.values()) + "\n"
    assert client.post("/api/v1/predict/batch", files={"file": ("a.csv", csv)}).json()["count"] == 1
    assert client.post("/api/v1/predict/batch", files={"file": ("a.csv", "x,y\n1,2\n")}).status_code == 422
    assert client.post("/api/v1/predict/batch", files={"file": ("a.csv", "x" * 2_000_001)}).status_code == 413


def test_tree_path_and_votes(client):
    tree = client.get("/api/v1/forest/0", params={"tx_id": "TX-00001"}).json()
    node = tree["root"]
    while node["children"]:
        went_left = node["value"] <= node["threshold"]
        assert node["children"][0 if went_left else 1]["on_path"]
        node = node["children"][0 if went_left else 1]
    assert node["leaf"] and node["fraud_ratio"] == tree["tree_score"]
    votes = client.get("/api/v1/votes/TX-00001").json()
    assert abs(votes["mean"] - client.post("/api/v1/predict", json=features(client)).json()["score"]) < 1e-9


def test_threshold_cost_formula(client):
    data = client.get("/api/v1/threshold", params={"value": 0.5, "cost_fp": 7, "cost_fn": 90}).json()
    c = data["current"]
    assert c["cost"] == c["fp"] * 7 + c["fn"] * 90
    assert data["recommended"]["cost"] == min(m["cost"] for m in data["curve"])


def test_stream_resumes_and_creates_unique_alerts(client):
    client.delete("/api/v1/alerts")
    everything = stream(client, speed=10, limit=40)
    assert [t["index"] for t in everything] == list(range(40))
    resumed = stream(client, speed=10, start=38, limit=2)
    assert [t["id"] for t in resumed] == [t["id"] for t in everything[38:]]
    flagged = {t["id"] for t in everything if t["is_fraud"]}
    assert {a["transaction_id"] for a in client.get("/api/v1/alerts").json()} == flagged


def test_investigation_workflow(client, service):
    client.delete("/api/v1/alerts")
    first_fraud = int((service.demo_scores >= service.predictor.threshold).argmax())
    stream(client, speed=10, start=first_fraud, limit=1)
    alert = client.get("/api/v1/alerts").json()[0]
    url = f"/api/v1/alerts/{alert['id']}"
    assert alert["status"] == "new"
    assert client.patch(url, json={"status": "escalated"}).status_code == 409          # transition interdite
    assert client.patch(url, json={"status": "hacked"}).status_code == 422
    assert client.patch(url, json={"assignee": "=cmd"}).status_code == 422             # utilisateur inexistant
    assert client.patch(url, json={"assignee": "analyst.demo"}).json()["assignee"] == "analyst.demo"
    assert client.patch(url, json={"status": "under_review"}).json()["status"] == "under_review"
    assert client.patch(url, json={"status": "escalated", "reason": "Montant atypique"}).json()["status"] == "escalated"
    assert client.patch(url, json={"status": "resolved"}).status_code == 422           # classification et motif obligatoires
    done = client.patch(url, json={"status": "resolved", "resolution": "confirmed_fraud", "reason": "Confirmé"}).json()
    assert done["resolution"] == "confirmed_fraud" and done["score"] == alert["score"]
    noted = client.post(f"{url}/notes", json={"text": "Vérifié"}).json()
    assert noted["events"][-1]["text"] == "Vérifié" and noted["events"][-1]["actor"] == "manager.demo"
    assert "confirmed_fraud" in client.get("/api/v1/alerts/export.csv").text
    assert client.delete("/api/v1/alerts").status_code == 204


def test_csv_cells_cannot_start_a_formula():
    from apps.api.app.routes.alerts import safe_cell
    assert [safe_cell(v) for v in ("=1+1", "+1", "-1", "@x", "ok")] == ["'=1+1", "'+1", "'-1", "'@x", "ok"]


def test_replay_data_is_ordered(client):
    times = [t["time"] for t in client.get("/api/v1/transactions").json()]
    assert times == sorted(times)


def test_web_route_cannot_escape_dist(client):
    assert "root:" not in client.get("/..%2F..%2F..%2F..%2Fetc%2Fpasswd").text


# --- Audit 2.0 -------------------------------------------------------------
@pytest.mark.parametrize("value", ["NaN", "Infinity", "-Infinity"])
def test_non_finite_json_is_rejected_not_crashing(client, value):
    body = json.dumps({**features(client), "V1": 0}).replace('"V1": 0', f'"V1": {value}')
    response = client.post("/api/v1/predict", content=body, headers={"content-type": "application/json"})
    assert response.status_code == 422 and "V1" in response.json()["detail"]


@pytest.mark.parametrize("column,value", [("Amount", "-5"), ("V1", "9999"), ("V1", "nan"), ("V1", "inf"), ("V1", ""), ("V1", "abc")])
def test_csv_applies_same_rules_as_single_prediction(client, column, value):
    row = {**{k: str(v) for k, v in features(client).items()}, column: value}
    text = ",".join(row) + "\n" + ",".join(row.values()) + "\n"
    response = client.post("/api/v1/predict/batch", files={"file": ("a.csv", text)})
    assert response.status_code == 422 and column in response.json()["detail"]


def test_csv_rejects_unknown_duplicate_or_misaligned_columns(client):
    row = features(client)
    head, values = ",".join(row), ",".join(str(v) for v in row.values())
    for text in [f"{head},Class\n{values},1\n", f"{head},V1\n{values},1\n", f"{head}\n{values},99\n", f"{head}\n", ""]:
        assert client.post("/api/v1/predict/batch", files={"file": ("a.csv", text)}).status_code == 422


def test_tree_exposes_distinct_and_weighted_counts(client):
    root = client.get("/api/v1/forest/0", params={"tx_id": "TX-00001"}).json()["root"]
    assert root["samples"] < root["weighted_samples"]


def test_votes_for_typed_values_and_manual_case(client):
    client.delete("/api/v1/alerts")
    votes = client.post("/api/v1/votes", json=features(client)).json()
    assert len(votes["trees"]) == 150
    case = client.post("/api/v1/alerts", json={"transaction_id": "TX-00001"}).json()
    assert case["score"] == pytest.approx(votes["mean"]) and "analyste" in case["events"][0]["text"]
    assert client.post("/api/v1/alerts", json={"transaction_id": "TX-00001"}).json()["id"] == case["id"]
    assert client.post("/api/v1/alerts", json={"transaction_id": "TX-99999"}).status_code == 404
    client.delete("/api/v1/alerts")
