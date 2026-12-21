"""Tests du pipeline, des métriques et du modèle sauvegardé."""
import numpy as np
import pandas as pd
import pytest

from ml import config
from ml.evaluation import metrics as M
from ml.inference.predictor import FraudPredictor
from ml.preprocessing import data as D


def toy(n=100):
    df = pd.DataFrame(np.random.default_rng(0).normal(size=(n, 28)), columns=config.FEATURES[:-1])
    df["Amount"], df["Time"], df["Class"] = 10.0, np.arange(n)[::-1], [1, 0] * (n // 2)
    return df


def test_clean_removes_duplicates_and_sorts():
    df = toy()
    cleaned = D.clean(pd.concat([df, df.iloc[:5]]))
    assert len(cleaned) == len(df)
    assert cleaned["Time"].is_monotonic_increasing


def test_split_is_chronological_and_complete():
    train, valid, test = D.chronological_split(D.clean(toy()))
    assert (len(train), len(valid), len(test)) == (60, 20, 20)
    assert train.Time.max() < valid.Time.min() <= valid.Time.max() < test.Time.min()


@pytest.mark.parametrize("column,value", [("Amount", -1.0), ("V1", np.nan), ("Class", 2)])
def test_validation_rejects_bad_data(column, value):
    df = toy()
    df.loc[0, column] = value
    with pytest.raises(ValueError):
        D.validate(df)


def test_target_and_time_are_not_features():
    assert "Class" not in config.FEATURES and "Time" not in config.FEATURES
    assert len(config.FEATURES) == 29


def test_confusion_matrix_and_metrics():
    m = M.threshold_metrics([1, 1, 0, 0], [0.9, 0.2, 0.8, 0.1], 0.5)
    assert (m["tp"], m["fn"], m["fp"], m["tn"]) == (1, 1, 1, 1)
    assert m["precision"] == m["recall"] == 0.5


def test_probabilities_are_valid_and_equal_to_tree_average(service):
    x = service.demo.iloc[:50]
    scores = service.predictor.scores(x)
    assert ((scores >= 0) & (scores <= 1)).all()
    values = x[config.FEATURES].to_numpy(dtype=np.float32)
    manual = np.mean([t.predict_proba(values)[:, 1] for t in service.predictor.model.estimators_], axis=0)
    np.testing.assert_allclose(scores, manual, atol=1e-9)


def test_reloaded_model_gives_same_scores(service):
    reloaded = FraudPredictor()
    np.testing.assert_array_equal(reloaded.scores(service.demo), service.demo_scores)


def test_shap_contributions_add_up_to_score(service):
    result = service.explainer.local(service.features_of("TX-00001"))
    total = result["base_value"] + result["others"] + sum(c["contribution"] for c in result["contributions"])
    assert total == pytest.approx(result["score"], abs=1e-6)


def test_report_matches_saved_model(service):
    """Les métriques affichées doivent venir du modèle livré."""
    saved = pd.read_csv(config.DATA_DIR / "validation_scores.csv")
    expected = service.report["models"]["Random Forest"]["validation"]
    actual = M.threshold_metrics(saved.y, saved.score, service.predictor.threshold)
    assert (actual["tp"], actual["fp"], actual["fn"]) == (expected["tp"], expected["fp"], expected["fn"])


# --- Audit 2.0 -------------------------------------------------------------
def test_pr_staircase_area_equals_average_precision(service):
    y, s = service.validation.y, service.validation.score
    points = M.curves(y, s)["pr"]
    area = sum((b["x"] - a["x"]) * b["y"] for a, b in zip(points, points[1:]))
    assert area == pytest.approx(M.ranking_metrics(y, s)["average_precision"], abs=1e-9)


def test_roc_trapezoid_area_equals_roc_auc(service):
    y, s = service.validation.y, service.validation.score
    points = M.curves(y, s)["roc"]
    area = sum((b["x"] - a["x"]) * (a["y"] + b["y"]) / 2 for a, b in zip(points, points[1:]))
    assert area == pytest.approx(M.ranking_metrics(y, s)["roc_auc"], abs=1e-9)


def test_stored_curves_match_stored_metrics(service):
    for model in service.report["models"].values():
        pr = model["curves"]["pr"]
        area = sum((b["x"] - a["x"]) * b["y"] for a, b in zip(pr, pr[1:]))
        assert area == pytest.approx(model["test"]["average_precision"], abs=1e-9)


def test_model_report_and_demo_are_consistent(service):
    """La démo contient toutes les fraudes et fausses alertes du test."""
    report = service.report["models"]["Random Forest"]["test"]
    found = M.confusion(service.demo.Class, service.demo_scores, service.predictor.threshold)
    assert (found["tp"], found["fp"], found["fn"]) == (report["tp"], report["fp"], report["fn"])
    assert service.predictor.threshold == service.report["official_threshold"]
    assert service.predictor.features == config.FEATURES
    assert len(service.predictor.model.estimators_) == service.report["best_params"]["n_estimators"]


def test_paired_bootstrap_of_a_model_with_itself_is_zero():
    y, s = [0, 1] * 50, np.linspace(0, 1, 100)
    assert M.paired_bootstrap_ap_difference(y, s, s, n=50) == {"difference": 0.0, "low": 0.0, "high": 0.0}
