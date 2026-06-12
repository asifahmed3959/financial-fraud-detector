"""Tests for the trained XGBoost model artifact."""
import os
import json
import pytest
import numpy as np
import xgboost as xgb

from ml.features import FEATURE_NAMES, extract

MODEL_PATH = os.path.normpath(
    os.path.join(os.path.dirname(__file__), "..", "ml", "models", "xgb_triage_v1.json")
)
META_PATH = MODEL_PATH.replace(".json", "_meta.json")


@pytest.fixture(scope="module")
def model():
    assert os.path.exists(MODEL_PATH), f"Model not found at {MODEL_PATH} — run: python -m ml.train"
    m = xgb.XGBClassifier()
    m.load_model(MODEL_PATH)
    return m


@pytest.fixture(scope="module")
def meta():
    with open(META_PATH) as f:
        return json.load(f)


def test_model_file_exists():
    assert os.path.exists(MODEL_PATH)


def test_meta_file_exists():
    assert os.path.exists(META_PATH)


def test_meta_roc_auc_acceptable(meta):
    assert meta["roc_auc"] >= 0.95, f"ROC-AUC {meta['roc_auc']} below threshold"


def test_meta_cv_roc_auc_acceptable(meta):
    assert meta["cv_roc_auc_mean"] >= 0.95, f"CV ROC-AUC {meta['cv_roc_auc_mean']} below threshold"


def test_meta_feature_names_match(meta):
    assert meta["features"] == FEATURE_NAMES


def test_model_predicts_shape(model):
    tx = {"amount": 100, "country": "CA", "timestamp": "2025-01-01T10:00:00",
          "merchant_category": "food", "payment_method": "card"}
    feats = extract(tx)
    prob = model.predict_proba(feats)
    assert prob.shape == (1, 2)


def test_model_output_is_probability(model):
    tx = {"amount": 100, "country": "CA", "timestamp": "2025-01-01T10:00:00",
          "merchant_category": "food", "payment_method": "card"}
    feats = extract(tx)
    prob = model.predict_proba(feats)
    assert 0.0 <= prob[0, 1] <= 1.0
    assert abs(prob[0, 0] + prob[0, 1] - 1.0) < 1e-5


def _score(model, tx):
    return float(model.predict_proba(extract(tx))[0, 1])


LEGIT_CASES = [
    {"amount": 25,   "country": "CA", "timestamp": "2025-01-01T12:00:00", "merchant_category": "food",        "payment_method": "card"},
    {"amount": 80,   "country": "US", "timestamp": "2025-01-01T09:00:00", "merchant_category": "retail",      "payment_method": "card"},
    {"amount": 150,  "country": "GB", "timestamp": "2025-01-01T15:00:00", "merchant_category": "e-commerce",  "payment_method": "ach"},
    {"amount": 500,  "country": "AU", "timestamp": "2025-01-01T11:00:00", "merchant_category": "electronics", "payment_method": "card"},
]

FRAUD_CASES = [
    {"amount": 18000, "country": "CA", "timestamp": "2025-01-01T10:00:00", "merchant_category": "other",       "payment_method": "wire"},
    {"amount": 500,   "country": "NG", "timestamp": "2025-01-01T11:00:00", "merchant_category": "other",       "payment_method": "card"},
    {"amount": 5000,  "country": "RU", "timestamp": "2025-01-01T02:00:00", "merchant_category": "other",       "payment_method": "crypto"},
    {"amount": 30000, "country": "KP", "timestamp": "2025-01-01T01:00:00", "merchant_category": "electronics", "payment_method": "wire"},
]


@pytest.mark.parametrize("tx", LEGIT_CASES)
def test_legit_score_is_low(model, tx):
    score = _score(model, tx)
    assert score < 0.35, f"Legit tx scored {score:.4f} — expected < 0.35"


@pytest.mark.parametrize("tx", FRAUD_CASES)
def test_fraud_score_is_high(model, tx):
    score = _score(model, tx)
    assert score >= 0.35, f"Fraud tx scored {score:.4f} — expected >= 0.35"


def test_fraud_scores_higher_than_legit_on_average(model):
    legit_scores = [_score(model, tx) for tx in LEGIT_CASES]
    fraud_scores = [_score(model, tx) for tx in FRAUD_CASES]
    assert sum(fraud_scores) / len(fraud_scores) > sum(legit_scores) / len(legit_scores)
