"""
XGBoost scorer (Week 5). Falls back to rule-based if model file is absent.
"""
import math
import os
import logging
from datetime import datetime

import numpy as np

# ── Model path ────────────────────────────────────────────────────────────────
_HERE = os.path.dirname(__file__)               # services/triage/app/
_MODEL_PATH = os.path.normpath(
    os.path.join(_HERE, "..", "..", "..", "ml", "models", "xgb_triage_v1.json")
)

# ── Feature constants (mirror ml/features.py) ─────────────────────────────────
_HIGH_RISK = {"NG", "KP", "IR", "RU", "VE", "SY"}
_SAFE = {"CA", "US", "GB", "AU"}
_MERCHANT_CATEGORIES = ["e-commerce", "food", "electronics", "fuel", "retail", "other"]
_PAYMENT_METHODS = ["card", "wire", "crypto", "ach", "other"]


def _cat_code(value: str, vocab: list) -> int:
    try:
        return vocab.index(str(value).lower())
    except ValueError:
        return len(vocab) - 1


def _extract(tx: dict) -> np.ndarray:
    amount = float(tx.get("amount", 0))
    country = tx.get("country", "CA")
    try:
        hour = datetime.fromisoformat(str(tx["timestamp"])).hour
    except Exception:
        hour = 12
    return np.array([
        math.log1p(amount),
        1 if country in _HIGH_RISK else 0,
        1 if country not in _SAFE else 0,
        hour,
        1 if 0 <= hour < 5 else 0,
        _cat_code(tx.get("merchant_category", "other"), _MERCHANT_CATEGORIES),
        _cat_code(tx.get("payment_method", "card"), _PAYMENT_METHODS),
    ], dtype=np.float32).reshape(1, -1)


# ── Load model once at import time ────────────────────────────────────────────
_model = None
_MODEL_VERSION = "rules-v1"

try:
    import xgboost as xgb
    if os.path.exists(_MODEL_PATH):
        _model = xgb.XGBClassifier()
        _model.load_model(_MODEL_PATH)
        _MODEL_VERSION = "xgb-v1"
        logging.info(f"XGBoost model loaded from {_MODEL_PATH}")
    else:
        logging.warning(f"Model not found at {_MODEL_PATH}, using rule-based scorer")
except ImportError:
    logging.warning("xgboost not installed, using rule-based scorer")


# ── Helpers ───────────────────────────────────────────────────────────────────
def _build_flags(tx: dict) -> list[str]:
    flags = []
    amt = float(tx.get("amount", 0))
    country = tx.get("country", "CA")

    if amt > 10000:
        flags.append("high_amount_critical")
    elif amt > 3000:
        flags.append("high_amount")

    if country in _HIGH_RISK:
        flags.append("high_risk_country")
    elif country not in _SAFE:
        flags.append("foreign_country")

    try:
        hour = datetime.fromisoformat(str(tx["timestamp"])).hour
        if 0 <= hour < 5:
            flags.append("odd_hour")
    except Exception:
        pass

    return flags


def _score_to_level(score: float) -> str:
    if score >= 0.6:
        return "critical"
    elif score >= 0.35:
        return "high"
    elif score >= 0.15:
        return "medium"
    return "low"


# ── Public API ────────────────────────────────────────────────────────────────
def score_transaction(tx: dict) -> dict:
    if _model is not None:
        feats = _extract(tx)
        score = float(_model.predict_proba(feats)[0, 1])
    else:
        score = _rule_score(tx)

    score = round(min(score, 1.0), 4)
    level = _score_to_level(score)

    return {
        "risk_score": score,
        "risk_level": level,
        "anomaly_flags": _build_flags(tx),
        "requires_investigation": score >= 0.35,
        "model_version": _MODEL_VERSION,
    }


def _rule_score(tx: dict) -> float:
    score = 0.0
    amt = float(tx.get("amount", 0))
    if amt > 10000:
        score += 0.5
    elif amt > 3000:
        score += 0.3

    if tx.get("country") in _HIGH_RISK:
        score += 0.4
    elif tx.get("country") not in _SAFE:
        score += 0.15

    try:
        hour = datetime.fromisoformat(str(tx["timestamp"])).hour
        if 0 <= hour < 5:
            score += 0.1
    except Exception:
        pass

    return min(score, 1.0)
