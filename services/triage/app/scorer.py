"""
Rule-based scorer for Week 1.
Week 5: swap score_transaction() with XGBoost model call.
"""
from datetime import datetime

def score_transaction(tx: dict) -> dict:
    score = 0.0
    flags = []

    # Rule 1: High amount
    amt = float(tx.get("amount", 0))
    if amt > 10000:
        score += 0.5; flags.append("high_amount_critical")
    elif amt > 3000:
        score += 0.3; flags.append("high_amount")

    # Rule 2: High-risk country
    HIGH_RISK = {"NG", "KP", "IR", "RU", "VE", "SY"}
    if tx.get("country") in HIGH_RISK:
        score += 0.4; flags.append("high_risk_country")

    # Rule 3: Foreign transaction (non-CA/US)
    if tx.get("country") not in {"CA", "US", "GB", "AU"}:
        score += 0.15; flags.append("foreign_country")

    # Rule 4: Odd hour (midnight–5am UTC)
    try:
        hour = datetime.fromisoformat(tx["timestamp"]).hour
        if 0 <= hour < 5:
            score += 0.1; flags.append("odd_hour")
    except Exception:
        pass

    score = min(score, 1.0)

    if score >= 0.6:
        level = "critical"
    elif score >= 0.35:
        level = "high"
    elif score >= 0.15:
        level = "medium"
    else:
        level = "low"

    return {
        "risk_score": round(score, 4),
        "risk_level": level,
        "anomaly_flags": flags,
        "requires_investigation": score >= 0.35,
        "model_version": "rules-v1",
    }
