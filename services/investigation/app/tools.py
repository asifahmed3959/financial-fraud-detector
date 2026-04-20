import os, json, logging
from datetime import datetime, timedelta
from langchain_core.tools import tool
import psycopg2, psycopg2.extras, redis

POSTGRES_URL = os.getenv("POSTGRES_URL", "postgresql://atlas:atlas_secret@localhost:5432/atlas")
REDIS_URL    = os.getenv("REDIS_URL", "redis://localhost:6379")

def get_pg():
    return psycopg2.connect(POSTGRES_URL, cursor_factory=psycopg2.extras.RealDictCursor)

def get_redis():
    return redis.from_url(REDIS_URL, decode_responses=True)

GEO_RISK = {
    "HIGH": {"NG","KP","IR","RU","VE","SY","MM","LY","SD","YE"},
    "MEDIUM": {"CN","PK","EG","MX","UA","BY","ZW","ET"},
    "LOW": {"CA","US","GB","AU","DE","FR","NL","JP","SG","NZ"},
}

@tool
def get_user_transaction_history(user_id: str, days: int = 30) -> str:
    """Get a user's recent transaction history from the database.
    Returns transaction count, total spend, average amount, and recent transactions."""
    try:
        since = datetime.utcnow() - timedelta(days=days)
        with get_pg() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT
                        COUNT(*) as total_count,
                        COALESCE(SUM(amount),0) as total_amount,
                        COALESCE(AVG(amount),0) as avg_amount,
                        COALESCE(MAX(amount),0) as max_amount,
                        array_agg(country ORDER BY created_at DESC) FILTER (WHERE country IS NOT NULL) as countries
                    FROM transactions
                    WHERE user_id=%s AND created_at >= %s
                """, (user_id, since))
                row = cur.fetchone()
                cur.execute("""
                    SELECT external_id, amount, currency, merchant_name, country, created_at
                    FROM transactions
                    WHERE user_id=%s
                    ORDER BY created_at DESC LIMIT 5
                """, (user_id,))
                recent = cur.fetchall()
        return json.dumps({
            "user_id": user_id,
            "period_days": days,
            "total_transactions": int(row["total_count"]),
            "total_spend": float(row["total_amount"]),
            "avg_amount": round(float(row["avg_amount"]), 2),
            "max_amount": float(row["max_amount"]),
            "countries_used": list(dict.fromkeys(row["countries"] or [])),
            "recent_transactions": [dict(r) for r in recent],
        }, default=str)
    except Exception as e:
        return json.dumps({"error": str(e), "user_id": user_id, "note": "No history found — possibly new user"})

@tool
def check_transaction_velocity(user_id: str, window_minutes: int = 60) -> str:
    """Check how many transactions this user has made in the last N minutes using Redis.
    High velocity (many transactions in short time) is a strong fraud signal."""
    try:
        r = get_redis()
        key = f"velocity:{user_id}"
        now = datetime.utcnow().timestamp()
        window_start = now - (window_minutes * 60)
        r.zremrangebyscore(key, "-inf", window_start)
        count = r.zcard(key)
        r.zadd(key, {str(now): now})
        r.expire(key, window_minutes * 60 * 2)
        risk = "HIGH" if count >= 5 else "MEDIUM" if count >= 3 else "LOW"
        return json.dumps({
            "user_id": user_id,
            "window_minutes": window_minutes,
            "transaction_count": count,
            "velocity_risk": risk,
            "interpretation": f"User made {count} transactions in the last {window_minutes} minutes",
        })
    except Exception as e:
        return json.dumps({"error": str(e), "user_id": user_id})

@tool
def get_geo_risk_assessment(country_code: str) -> str:
    """Assess the fraud/AML risk level of a country code.
    Returns risk level and context about why the country is flagged."""
    country_code = country_code.upper().strip()
    if country_code in GEO_RISK["HIGH"]:
        level, reason = "HIGH", "Country is on high-risk / sanctions watchlist"
    elif country_code in GEO_RISK["MEDIUM"]:
        level, reason = "MEDIUM", "Country has elevated fraud or AML risk"
    elif country_code in GEO_RISK["LOW"]:
        level, reason = "LOW", "Country is in low-risk trusted region"
    else:
        level, reason = "UNKNOWN", "Country not in risk database — treat with caution"
    return json.dumps({
        "country_code": country_code,
        "risk_level": level,
        "reason": reason,
        "recommendation": "Flag for review" if level in ("HIGH","UNKNOWN") else "Normal processing",
    })

@tool
def get_user_account_info(user_id: str) -> str:
    """Get user account metadata: KYC status, account age, risk tier, and prior flags.
    Critical for understanding if this is a trusted customer or a new/risky account."""
    try:
        with get_pg() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM users WHERE id=%s", (user_id,))
                user = cur.fetchone()
                cur.execute("""
                    SELECT COUNT(*) as flagged_count
                    FROM investigations i
                    JOIN transactions t ON t.id = i.transaction_id
                    WHERE t.user_id=%s AND i.risk_level IN ('high','critical')
                """, (user_id,))
                flags = cur.fetchone()
        if not user:
            return json.dumps({
                "user_id": user_id,
                "found": False,
                "note": "User not in database — possibly new or external user. Treat with elevated caution.",
            })
        return json.dumps({
            "user_id": user_id,
            "found": True,
            "kyc_status": user["kyc_status"],
            "account_age_days": user["account_age_days"],
            "risk_tier": user["risk_tier"],
            "total_transactions": user["total_transactions"],
            "total_previously_flagged": int(flags["flagged_count"]) if flags else 0,
        }, default=str)
    except Exception as e:
        return json.dumps({"error": str(e), "user_id": user_id, "found": False})

TOOLS = [
    get_user_transaction_history,
    check_transaction_velocity,
    get_geo_risk_assessment,
    get_user_account_info,
]
