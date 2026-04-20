import json, logging, os
from kafka import KafkaConsumer, KafkaProducer
from .scorer import score_transaction

KAFKA = os.getenv("KAFKA_BOOTSTRAP", "localhost:9092")

consumer = KafkaConsumer(
    "raw-transactions",
    bootstrap_servers=[KAFKA],
    group_id="triage-group",
    value_deserializer=lambda m: json.loads(m.decode()),
    auto_offset_reset="earliest",
    enable_auto_commit=True,
)

producer = KafkaProducer(
    bootstrap_servers=[KAFKA],
    value_serializer=lambda v: json.dumps(v, default=str).encode(),
    key_serializer=lambda k: k.encode() if k else b"",
)

def start_consumer():
    logging.info("Listening on raw-transactions...")
    for msg in consumer:
        tx = msg.value
        try:
            result = score_transaction(tx)
            topic = "investigations" if result["requires_investigation"] else "audit-log"
            producer.send(topic, key=tx["user_id"], value={**tx, "triage": result})
            level = result["risk_level"].upper()
            flags = ", ".join(result["anomaly_flags"]) or "none"
            logging.info(f"{level} | {tx['external_id']} | score={result['risk_score']:.3f} | flags=[{flags}]")
        except Exception as e:
            logging.error(f"Error processing {tx.get('external_id')}: {e}")
