#!/bin/bash
KAFKA="localhost:9092"
TOPICS=("raw-transactions" "triage-results" "investigations" "evidence" "decisions" "reports" "alerts" "audit-log")

for topic in "${TOPICS[@]}"; do
  docker exec atlas-kafka-1 kafka-topics --create \
    --bootstrap-server $KAFKA \
    --topic $topic \
    --partitions 3 \
    --replication-factor 1 \
    --if-not-exists
  echo "✓ $topic"
done
