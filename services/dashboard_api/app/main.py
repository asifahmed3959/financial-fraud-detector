import json, logging, os, time
from pathlib import Path
from collections import deque
from threading import Thread
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from kafka import KafkaConsumer
from kafka.errors import NoBrokersAvailable

logging.basicConfig(level=logging.INFO, format="%(asctime)s [DASHBOARD] %(message)s")

KAFKA    = os.getenv("KAFKA_BOOTSTRAP", "localhost:9092")
HTML_PATH = Path(__file__).parent / "dashboard.html"

store = {
    "transactions": deque(maxlen=200),
    "decisions":    deque(maxlen=200),
    "metrics": {
        "total": 0, "flagged": 0,
        "escalate": 0, "freeze": 0,
        "monitor": 0, "clear": 0,
    }
}

def consume_topic(topic, target):
    while True:
        try:
            consumer = KafkaConsumer(
                topic,
                bootstrap_servers=[KAFKA],
                group_id=f"dashboard-{topic}-v2",
                value_deserializer=lambda m: json.loads(m.decode()),
                auto_offset_reset="latest",
                enable_auto_commit=True,
            )
            logging.info(f"✅ Subscribed to {topic}")
            for msg in consumer:
                item = msg.value
                store[target].appendleft(item)
                if target == "transactions":
                    store["metrics"]["total"] += 1
                    if item.get("triage", {}).get("requires_investigation"):
                        store["metrics"]["flagged"] += 1
                if target == "decisions":
                    d = item.get("decision", "").lower()
                    if d in store["metrics"]:
                        store["metrics"][d] += 1
        except NoBrokersAvailable:
            logging.warning(f"Kafka not ready for {topic}, retrying...")
            time.sleep(3)
        except Exception as e:
            logging.error(f"Consumer error on {topic}: {e}")
            time.sleep(3)

app = FastAPI(title="ATLAS Dashboard API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

@app.on_event("startup")
def startup():
    Thread(target=consume_topic, args=("raw-transactions", "transactions"), daemon=True).start()
    Thread(target=consume_topic, args=("decisions", "decisions"), daemon=True).start()

@app.get("/api/transactions")
def get_transactions():
    return list(store["transactions"])[:50]

@app.get("/api/decisions")
def get_decisions():
    return list(store["decisions"])[:50]

@app.get("/api/metrics")
def get_metrics():
    return store["metrics"]

@app.get("/", response_class=HTMLResponse)
def dashboard():
    return HTML_PATH.read_text()
