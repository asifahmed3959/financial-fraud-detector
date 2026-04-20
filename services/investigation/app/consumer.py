import json, logging, os, time
from kafka import KafkaConsumer, KafkaProducer
from kafka.errors import NoBrokersAvailable
from app.agent import investigate

KAFKA = os.getenv("KAFKA_BOOTSTRAP", "localhost:9092")

def make_kafka(retries=10, delay=3):
    for i in range(retries):
        try:
            consumer = KafkaConsumer(
                "investigations",
                bootstrap_servers=[KAFKA],
                group_id="investigation-group",
                value_deserializer=lambda m: json.loads(m.decode()),
                auto_offset_reset="earliest",
                enable_auto_commit=True,
            )
            producer = KafkaProducer(
                bootstrap_servers=[KAFKA],
                value_serializer=lambda v: json.dumps(v, default=str).encode(),
                key_serializer=lambda k: k.encode() if k else b"",
            )
            return consumer, producer
        except NoBrokersAvailable:
            logging.warning(f"Kafka not ready, retry {i+1}/{retries}...")
            time.sleep(delay)
    raise RuntimeError("Cannot connect to Kafka")

def start_consumer():
    consumer, producer = make_kafka()
    logging.info("✅ Investigation Agent listening on investigations topic...")

    for msg in consumer:
        payload = msg.value
        tx      = {k: v for k, v in payload.items() if k != "triage"}
        triage  = payload.get("triage", {})

        logging.info(f"🔍 Investigating: {tx.get('external_id')} | ${tx.get('amount')} | {triage.get('risk_level','?').upper()}")

        try:
            result = investigate(tx, triage)
            producer.send("decisions", key=tx.get("user_id","unknown"), value=result)

            decision = result["decision"]
            emoji = {"ESCALATE":"🚨","FREEZE":"🧊","MONITOR":"👁️ ","CLEAR":"✅"}.get(decision,"❓")
            logging.info(f"{emoji} {decision} | {tx.get('external_id')} | {str(result.get('reasoning',''))[:120]}...")

        except Exception as e:
            logging.error(f"Investigation failed for {tx.get('external_id')}: {e}")
