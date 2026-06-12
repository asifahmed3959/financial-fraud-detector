"""
Shared feature extraction — used by train.py and scorer.py.
Call extract(tx: dict) -> np.ndarray to get a (1, N_FEATURES) array.
"""
import math
from datetime import datetime
import numpy as np

HIGH_RISK_COUNTRIES = {"NG", "KP", "IR", "RU", "VE", "SY"}
SAFE_COUNTRIES = {"CA", "US", "GB", "AU"}

MERCHANT_CATEGORIES = ["e-commerce", "food", "electronics", "fuel", "retail", "other"]
PAYMENT_METHODS = ["card", "wire", "crypto", "ach", "other"]

FEATURE_NAMES = [
    "log_amount",
    "is_high_risk_country",
    "is_foreign",
    "hour",
    "is_odd_hour",
    "merchant_category_code",
    "payment_method_code",
]


def _cat_code(value: str, vocab: list) -> int:
    try:
        return vocab.index(str(value).lower())
    except ValueError:
        return len(vocab) - 1  # "other" bucket


def extract(tx: dict) -> np.ndarray:
    amount = float(tx.get("amount", 0))
    country = tx.get("country", "CA")

    try:
        hour = datetime.fromisoformat(str(tx["timestamp"])).hour
    except Exception:
        hour = 12  # daytime default

    features = [
        math.log1p(amount),
        1 if country in HIGH_RISK_COUNTRIES else 0,
        1 if country not in SAFE_COUNTRIES else 0,
        hour,
        1 if 0 <= hour < 5 else 0,
        _cat_code(tx.get("merchant_category", "other"), MERCHANT_CATEGORIES),
        _cat_code(tx.get("payment_method", "card"), PAYMENT_METHODS),
    ]
    return np.array(features, dtype=np.float32).reshape(1, -1)
