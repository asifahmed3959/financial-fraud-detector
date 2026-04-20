import json, time, random, uuid
from datetime import datetime
from kafka import KafkaProducer

producer = KafkaProducer(
    bootstrap_servers=["localhost:9092"],
    value_serializer=lambda v: json.dumps(v, default=str).encode(),
    key_serializer=lambda k: k.encode()
)

MERCHANTS = [
    ("amz_001", "Amazon", "e-commerce"),
    ("sb_002",  "Starbucks", "food"),
    ("ap_003",  "Apple Store", "electronics"),
    ("sh_004",  "Shell Gas", "fuel"),
    ("wl_005",  "Walmart", "retail"),
]

CITIES = ["Vancouver", "Toronto", "Montreal", "Calgary", "Ottawa"]
USERS  = [f"user_{i:04d}" for i in range(1, 200)]

def make_normal():
    m = random.choice(MERCHANTS)
    return {
        "external_id":       str(uuid.uuid4()),
        "user_id":           random.choice(USERS),
        "amount":            round(random.uniform(5, 300), 2),
        "currency":          "CAD",
        "merchant_id":       m[0],
        "merchant_name":     m[1],
        "merchant_category": m[2],
        "country":           "CA",
        "city":              random.choice(CITIES),
        "ip_address":        f"192.168.{random.randint(1,254)}.{random.randint(1,254)}",
        "device_id":         f"dev_{random.randint(1000,9999)}",
        "payment_method":    "card",
        "timestamp":         datetime.utcnow().isoformat(),
    }

def make_anomaly():
    tx = make_normal()
    anomaly_type = random.choice(["high_amount", "foreign_country", "velocity", "odd_hour"])
    if anomaly_type == "high_amount":
        tx["amount"] = round(random.uniform(5000, 50000), 2)
    elif anomaly_type == "foreign_country":
        tx["country"] = random.choice(["NG", "RU", "KP", "IR"])
        tx["city"] = "Unknown"
    elif anomaly_type == "velocity":
        # same user, fire 5 in quick succession later
        tx["_anomaly_hint"] = "velocity"
    elif anomaly_type == "odd_hour":
        tx["amount"] = round(random.uniform(1000, 8000), 2)
        tx["_anomaly_hint"] = "odd_hour"
    return tx

print("🚀 ATLAS Transaction Producer running — Ctrl+C to stop\n")

count = 0
while True:
    is_anomaly = random.random() < 0.08   # 8% anomaly rate
    tx = make_anomaly() if is_anomaly else make_normal()
    producer.send("raw-transactions", key=tx["user_id"], value=tx)
    count += 1
    tag = "⚠️  ANOMALY" if is_anomaly else "✓ normal "
    print(f"[{count:>5}] {tag} | {tx['user_id']} | ${tx['amount']:>10.2f} | {tx.get('merchant_name','?'):15} | {tx['country']}")
    time.sleep(random.uniform(0.1, 0.5))
