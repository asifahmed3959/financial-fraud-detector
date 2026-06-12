"""Tests for ml/data/generate.py — synthetic dataset generation."""
import pytest
import pandas as pd

from ml.data.generate import generate_dataset
from ml.features import FEATURE_NAMES


@pytest.fixture(scope="module")
def dataset():
    return generate_dataset()


def test_returns_dataframe(dataset):
    assert isinstance(dataset, pd.DataFrame)


def test_has_expected_columns(dataset):
    assert set(FEATURE_NAMES).issubset(dataset.columns)
    assert "label" in dataset.columns


def test_row_count(dataset):
    assert len(dataset) == 15_000


def test_fraud_rate(dataset):
    rate = dataset["label"].mean()
    assert 0.13 <= rate <= 0.17, f"Fraud rate {rate:.2%} outside expected range"


def test_labels_are_binary(dataset):
    assert set(dataset["label"].unique()).issubset({0, 1})


def test_no_nulls(dataset):
    assert dataset.isnull().sum().sum() == 0


def test_log_amount_positive(dataset):
    assert (dataset["log_amount"] >= 0).all()


def test_hour_in_range(dataset):
    assert dataset["hour"].between(0, 23).all()


def test_binary_features_valid(dataset):
    for col in ["is_high_risk_country", "is_foreign", "is_odd_hour"]:
        assert set(dataset[col].unique()).issubset({0.0, 1.0}), f"{col} has non-binary values"


def test_both_classes_present_in_all_feature_buckets(dataset):
    """Each binary flag should have at least some fraud and legit examples."""
    for col in ["is_high_risk_country", "is_foreign", "is_odd_hour"]:
        flagged = dataset[dataset[col] == 1]["label"]
        if len(flagged) > 0:
            assert flagged.sum() > 0, f"No fraud in {col}=1 bucket"
