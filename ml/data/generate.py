"""
Generates a synthetic labelled dataset for XGBoost training.
Output: ml/data/transactions.csv

Run: python -m ml.data.generate   (from atlas/ root)
"""
import random
import math
import uuid
from datetime import datetime, timedelta

import pandas as pd
import numpy as np

from ml.features import (
    HIGH_RISK_COUNTRIES,
    SAFE_COUNTRIES,
    MERCHANT_CATEGORIES,
    PAYMENT_METHODS,
    FEATURE_NAMES,
    extract,
)

random.seed(42)
np.random.seed(42)

N_SAMPLES = 15_000
FRAUD_RATE = 0.15

SAFE_COUNTRIES_LIST = list(SAFE_COUNTRIES)
HIGH_RISK_LIST = list(HIGH_RISK_COUNTRIES)
OTHER_COUNTRIES = ["FR", "DE", "JP", "BR", "MX", "IN", "CN", "ZA", "AU", "GB"]

USERS = [f"user_{i:04d}" for i in range(1, 500)]


def _random_timestamp(hour_range=None):
    base = datetime(2025, 1, 1)
    offset = timedelta(
        days=random.randint(0, 364),
        hours=random.randint(*hour_range) if hour_range else random.randint(0, 23),
        minutes=random.randint(0, 59),
    )
    return (base + offset).isoformat()


def _make_legit():
    m_cat = random.choice(MERCHANT_CATEGORIES[:-1])  # skip "other"
    return {
        "external_id": str(uuid.uuid4()),
        "user_id": random.choice(USERS),
        "amount": round(random.uniform(5, 2500), 2),
        "currency": "CAD",
        "merchant_category": m_cat,
        "country": random.choice(SAFE_COUNTRIES_LIST),
        "payment_method": random.choice(["card", "ach"]),
        "timestamp": _random_timestamp(hour_range=(6, 22)),
        "label": 0,
    }


def _make_fraud():
    pattern = random.choices(
        ["high_amount", "high_risk_country", "odd_hour_large", "foreign_combo", "multi"],
        weights=[25, 25, 20, 15, 15],
    )[0]

    tx = _make_legit()
    tx["label"] = 1

    if pattern == "high_amount":
        tx["amount"] = round(random.uniform(4000, 60000), 2)

    elif pattern == "high_risk_country":
        tx["country"] = random.choice(HIGH_RISK_LIST)
        tx["amount"] = round(random.uniform(500, 20000), 2)

    elif pattern == "odd_hour_large":
        tx["timestamp"] = _random_timestamp(hour_range=(0, 4))
        tx["amount"] = round(random.uniform(1500, 15000), 2)

    elif pattern == "foreign_combo":
        tx["country"] = random.choice(OTHER_COUNTRIES)
        tx["amount"] = round(random.uniform(1000, 8000), 2)

    elif pattern == "multi":
        tx["country"] = random.choice(HIGH_RISK_LIST)
        tx["amount"] = round(random.uniform(8000, 50000), 2)
        tx["timestamp"] = _random_timestamp(hour_range=(0, 4))
        tx["payment_method"] = random.choice(["wire", "crypto"])

    return tx


def generate_dataset() -> pd.DataFrame:
    n_fraud = int(N_SAMPLES * FRAUD_RATE)
    n_legit = N_SAMPLES - n_fraud

    rows = [_make_legit() for _ in range(n_legit)] + [_make_fraud() for _ in range(n_fraud)]
    random.shuffle(rows)

    records = []
    for tx in rows:
        feats = extract(tx).flatten()
        rec = dict(zip(FEATURE_NAMES, feats))
        rec["label"] = tx["label"]
        records.append(rec)

    return pd.DataFrame(records)


if __name__ == "__main__":
    import os
    out = os.path.join(os.path.dirname(__file__), "transactions.csv")
    df = generate_dataset()
    df.to_csv(out, index=False)
    fraud_pct = df["label"].mean() * 100
    print(f"Saved {len(df):,} rows → {out}")
    print(f"Fraud rate: {fraud_pct:.1f}%  |  Features: {FEATURE_NAMES}")
