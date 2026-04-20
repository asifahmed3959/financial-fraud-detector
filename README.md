# ATLAS — AI-Powered Financial Transaction Monitoring System

A real-time financial compliance platform that ingests transactions via Kafka, scores them for risk, and uses an AI agent (Claude) to investigate suspicious activity.

## Architecture

```
Transaction Producer
        │
        ▼
    Kafka Topic (transactions.raw)
        │
        ▼
  Triage Service          ← Rule-based risk scorer
  (port 8001)             ← Flags high-risk transactions
        │
        ▼ (if risk ≥ 0.35)
    Kafka Topic (transactions.flagged)
        │
        ▼
Investigation Service     ← LangGraph agent powered by Claude
(port 8002)               ← Decisions: CLEAR / MONITOR / FREEZE / ESCALATE
        │
        ▼
  Dashboard API           ← REST API for review UI
  (port 8005)
```

## Services

| Service | Port | Description |
|---|---|---|
| `triage` | 8001 | Consumes raw transactions, scores risk, forwards flagged ones |
| `investigation` | 8002 | AI agent investigates flagged transactions using Claude |
| `dashboard_api` | 8005 | API for viewing investigation results |
| Kafka UI | 8080 | Inspect Kafka topics |
| Kibana | 5601 | Elasticsearch dashboards |
| Postgres | 5432 | Persistent storage with pgvector |

## Risk Scoring (Triage)

The rule-based scorer flags transactions based on:
- Amount > $3,000 / $10,000
- High-risk countries (NG, KP, IR, RU, VE, SY)
- Foreign countries outside CA/US/GB/AU
- Odd hours (midnight–5am UTC)

Transactions with score ≥ 0.35 are forwarded for AI investigation.

## AI Investigation Agent

Built with LangGraph + Claude. For each flagged transaction the agent:
1. Fetches user account info and transaction history
2. Checks transaction velocity
3. Assesses geographic risk
4. Synthesizes evidence into one of four decisions: `CLEAR`, `MONITOR`, `FREEZE`, `ESCALATE`

## Stack

- **Kafka** — event streaming (Confluent)
- **PostgreSQL + pgvector** — storage and vector search
- **Redis** — caching
- **Elasticsearch + Kibana** — observability
- **FastAPI** — service framework
- **LangGraph + LangChain** — AI agent orchestration
- **Claude (claude-opus-4-5)** — LLM for investigation

## Quickstart

```bash
# Start all infrastructure
make up

# Run services (separate terminals)
make triage
make investigation
make dashboard-api

# Produce test transactions
make producer
```

## Project Structure

```
services/
  triage/         # Risk scoring service
  investigation/  # AI investigation agent
  dashboard_api/  # Results API
shared/
  models/         # Shared Pydantic models
  kafka/          # Kafka helpers
infra/
  postgres/       # DB init SQL
scripts/
  create_topics.sh
  produce_transactions.py
```
