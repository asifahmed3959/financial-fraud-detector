import logging
from fastapi import FastAPI
from contextlib import asynccontextmanager
from threading import Thread
from app.consumer import start_consumer

logging.basicConfig(level=logging.INFO, format="%(asctime)s [INVESTIGATION] %(message)s")

@asynccontextmanager
async def lifespan(app: FastAPI):
    t = Thread(target=start_consumer, daemon=True)
    t.start()
    yield

app = FastAPI(title="ATLAS Investigation Agent", lifespan=lifespan)

@app.get("/health")
def health():
    return {"status": "ok", "service": "investigation"}
