"""Tests for ml/features.py — feature extraction."""
import math
import numpy as np
import pytest

from ml.features import extract, FEATURE_NAMES, HIGH_RISK_COUNTRIES, SAFE_COUNTRIES


BASE_TX = {
    "amount": 100.0,
    "country": "CA",
    "timestamp": "2025-01-15T14:30:00",
    "merchant_category": "food",
    "payment_method": "card",
}


def test_returns_correct_shape():
    feats = extract(BASE_TX)
    assert feats.shape == (1, len(FEATURE_NAMES))


def test_returns_float32():
    feats = extract(BASE_TX)
    assert feats.dtype == np.float32


def test_log_amount():
    feats = extract(BASE_TX)
    assert feats[0, 0] == pytest.approx(math.log1p(100.0), rel=1e-5)


def test_zero_amount():
    tx = {**BASE_TX, "amount": 0}
    feats = extract(tx)
    assert feats[0, 0] == pytest.approx(0.0)


def test_is_high_risk_country_true():
    for country in HIGH_RISK_COUNTRIES:
        feats = extract({**BASE_TX, "country": country})
        assert feats[0, 1] == 1.0, f"Expected high-risk flag for {country}"


def test_is_high_risk_country_false():
    feats = extract({**BASE_TX, "country": "CA"})
    assert feats[0, 1] == 0.0


def test_is_foreign_true():
    feats = extract({**BASE_TX, "country": "FR"})
    assert feats[0, 2] == 1.0


def test_is_foreign_false():
    for country in SAFE_COUNTRIES:
        feats = extract({**BASE_TX, "country": country})
        assert feats[0, 2] == 0.0, f"Expected not-foreign for {country}"


def test_hour_extracted_correctly():
    feats = extract({**BASE_TX, "timestamp": "2025-01-15T03:00:00"})
    assert feats[0, 3] == 3.0


def test_is_odd_hour_true():
    for hour in [0, 1, 2, 3, 4]:
        ts = f"2025-01-15T{hour:02d}:00:00"
        feats = extract({**BASE_TX, "timestamp": ts})
        assert feats[0, 4] == 1.0, f"Expected odd_hour flag at hour {hour}"


def test_is_odd_hour_false():
    for hour in [5, 6, 12, 22, 23]:
        ts = f"2025-01-15T{hour:02d}:00:00"
        feats = extract({**BASE_TX, "timestamp": ts})
        assert feats[0, 4] == 0.0, f"Expected no odd_hour flag at hour {hour}"


def test_bad_timestamp_uses_default():
    feats = extract({**BASE_TX, "timestamp": "not-a-date"})
    assert feats[0, 3] == 12.0  # daytime default


def test_missing_timestamp_uses_default():
    tx = {k: v for k, v in BASE_TX.items() if k != "timestamp"}
    feats = extract(tx)
    assert feats[0, 3] == 12.0


def test_unknown_merchant_category_falls_back_to_other():
    feats_known = extract({**BASE_TX, "merchant_category": "food"})
    feats_unknown = extract({**BASE_TX, "merchant_category": "space_lasers"})
    assert feats_known[0, 5] != feats_unknown[0, 5]


def test_unknown_payment_method_falls_back_to_other():
    feats_known = extract({**BASE_TX, "payment_method": "card"})
    feats_unknown = extract({**BASE_TX, "payment_method": "barter"})
    assert feats_known[0, 6] != feats_unknown[0, 6]


def test_feature_names_count_matches_output():
    feats = extract(BASE_TX)
    assert feats.shape[1] == len(FEATURE_NAMES)
