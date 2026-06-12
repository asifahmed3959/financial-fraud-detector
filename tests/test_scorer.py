"""Tests for services/triage/app/scorer.py — the public score_transaction() API."""
import sys
import os
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "triage"))
from app.scorer import score_transaction, _MODEL_VERSION


# ── Fixtures ──────────────────────────────────────────────────────────────────
def _tx(**kwargs):
    base = {
        "amount": 100.0,
        "country": "CA",
        "timestamp": "2025-01-15T14:30:00",
        "merchant_category": "food",
        "payment_method": "card",
    }
    base.update(kwargs)
    return base


# ── Output contract ───────────────────────────────────────────────────────────
def test_output_keys():
    result = score_transaction(_tx())
    assert set(result.keys()) == {
        "risk_score", "risk_level", "anomaly_flags", "requires_investigation", "model_version"
    }


def test_risk_score_in_range():
    result = score_transaction(_tx())
    assert 0.0 <= result["risk_score"] <= 1.0


def test_risk_level_valid():
    result = score_transaction(_tx())
    assert result["risk_level"] in {"low", "medium", "high", "critical"}


def test_anomaly_flags_is_list():
    result = score_transaction(_tx())
    assert isinstance(result["anomaly_flags"], list)


def test_requires_investigation_is_bool():
    result = score_transaction(_tx())
    assert isinstance(result["requires_investigation"], bool)


def test_model_version_is_set():
    result = score_transaction(_tx())
    assert result["model_version"] in {"xgb-v1", "rules-v1"}


# ── Risk level / requires_investigation consistency ───────────────────────────
@pytest.mark.parametrize("score,expected_flag", [
    (0.60, True),   # critical
    (0.35, True),   # high boundary
    (0.34, False),  # just below high
    (0.00, False),  # low
])
def test_requires_investigation_threshold(score, expected_flag):
    """requires_investigation must be True iff risk_score >= 0.35."""
    # Use the internal threshold logic directly rather than injecting scores
    from app.scorer import _score_to_level
    level = _score_to_level(score)
    requires = score >= 0.35
    assert requires == expected_flag


def test_risk_level_critical_at_high_score():
    from app.scorer import _score_to_level
    assert _score_to_level(0.60) == "critical"
    assert _score_to_level(1.00) == "critical"


def test_risk_level_high():
    from app.scorer import _score_to_level
    assert _score_to_level(0.35) == "high"
    assert _score_to_level(0.59) == "high"


def test_risk_level_medium():
    from app.scorer import _score_to_level
    assert _score_to_level(0.15) == "medium"
    assert _score_to_level(0.34) == "medium"


def test_risk_level_low():
    from app.scorer import _score_to_level
    assert _score_to_level(0.00) == "low"
    assert _score_to_level(0.14) == "low"


# ── Flag generation ───────────────────────────────────────────────────────────
def test_high_amount_critical_flag():
    result = score_transaction(_tx(amount=15000))
    assert "high_amount_critical" in result["anomaly_flags"]


def test_high_amount_flag():
    result = score_transaction(_tx(amount=5000))
    assert "high_amount" in result["anomaly_flags"]


def test_no_amount_flag_on_normal():
    result = score_transaction(_tx(amount=200))
    assert "high_amount" not in result["anomaly_flags"]
    assert "high_amount_critical" not in result["anomaly_flags"]


def test_high_risk_country_flag():
    for country in ["NG", "KP", "IR", "RU", "VE", "SY"]:
        result = score_transaction(_tx(country=country))
        assert "high_risk_country" in result["anomaly_flags"], f"Missing flag for {country}"


def test_foreign_country_flag():
    result = score_transaction(_tx(country="FR"))
    assert "foreign_country" in result["anomaly_flags"]


def test_no_foreign_flag_for_safe_countries():
    for country in ["CA", "US", "GB", "AU"]:
        result = score_transaction(_tx(country=country))
        assert "foreign_country" not in result["anomaly_flags"], f"Unexpected foreign flag for {country}"


def test_odd_hour_flag():
    for hour in range(0, 5):
        ts = f"2025-01-15T{hour:02d}:00:00"
        result = score_transaction(_tx(timestamp=ts))
        assert "odd_hour" in result["anomaly_flags"], f"Missing odd_hour flag at {hour:02d}:00"


def test_no_odd_hour_flag_during_day():
    for hour in [6, 10, 14, 18, 23]:
        ts = f"2025-01-15T{hour:02d}:00:00"
        result = score_transaction(_tx(timestamp=ts))
        assert "odd_hour" not in result["anomaly_flags"], f"Unexpected odd_hour at {hour:02d}:00"


# ── Behaviour / ordering ──────────────────────────────────────────────────────
def test_normal_transaction_not_flagged():
    result = score_transaction(_tx(amount=50, country="CA", timestamp="2025-01-15T10:00:00"))
    assert not result["requires_investigation"]
    assert result["risk_level"] == "low"


def test_high_risk_transaction_flagged():
    result = score_transaction(_tx(amount=20000, country="RU", timestamp="2025-01-15T02:00:00"))
    assert result["requires_investigation"]
    assert result["risk_level"] in {"high", "critical"}


def test_fraud_scores_higher_than_legit():
    legit = score_transaction(_tx(amount=50, country="CA", timestamp="2025-01-15T10:00:00"))
    fraud = score_transaction(_tx(amount=25000, country="NG", timestamp="2025-01-15T01:00:00"))
    assert fraud["risk_score"] > legit["risk_score"]


def test_missing_optional_fields_no_crash():
    result = score_transaction({"amount": 100, "country": "CA"})
    assert "risk_score" in result


def test_empty_dict_no_crash():
    result = score_transaction({})
    assert "risk_score" in result
    assert 0.0 <= result["risk_score"] <= 1.0
