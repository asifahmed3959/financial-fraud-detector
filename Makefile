.PHONY: up down topics producer triage logs

up:
	docker compose up -d
	@echo "⏳ Waiting for Kafka..."
	@sleep 10
	@bash scripts/create_topics.sh
	@echo "\n✅ ATLAS stack is up"
	@echo "  Kafka UI  → http://localhost:8080"
	@echo "  Kibana    → http://localhost:5601"
	@echo "  Postgres  → localhost:5432"

down:
	docker compose down -v

topics:
	bash scripts/create_topics.sh

producer:
	cd scripts && python produce_transactions.py

triage:
	cd services/triage && uvicorn app.main:app --port 8001 --reload

logs:
	docker compose logs -f kafka postgres redis

investigation:
	cd services/investigation && uvicorn app.main:app --port 8002 --reload

dashboard-api:
	cd services/dashboard_api && uvicorn app.main:app --port 8005 --reload
