import json, os, logging
from fastapi import FastAPI
from contextlib import asynccontextmanager
from threading import Thread
from .consumer import start_consumer

logging.basicConfig(level=logging.INFO, format="%(asctime)s [TRIAGE] %(message)s")

@asynccontextmanager
async def lifespan(app: FastAPI):
    t = Thread(target=start_consumer, daemon=True)
    t.start()
    logging.info("Kafka consumer started")
    yield

app = FastAPI(title="ATLAS Triage Service", lifespan=lifespan)

@app.get("/health")
def health():
    return {"status": "ok", "service": "triage"}
