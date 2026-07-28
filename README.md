# Cross-Border Payment Path and Reconciliation Intelligence Platform

Full-stack platform that tracks international payments across banks, compliance, FX and intermediaries — then attributes **delays** and **value leakage** with separate technical and business investigation reports.

> Positioned as an internal journey + attribution intelligence layer (ISO 20022-inspired events), not a replacement for SWIFT payment-investigation services.

## Stack

- **Backend:** Python, FastAPI, SQLAlchemy, JWT/RBAC, Celery
- **Frontend:** React, TypeScript, Vite, Recharts (+ no-build UI served by FastAPI)
- **Data / messaging:** PostgreSQL, Redis, Apache Kafka
- **Ops:** Docker Compose, Pytest, Locust

## Quick start (SQLite — no Docker required)

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

- **UI:** http://localhost:8000/
- **API docs:** http://localhost:8000/docs

### React UI (Node)

```bash
export PATH="$HOME/.local/node/bin:$PATH"
cd frontend
npm install
npm run dev
```

### Demo users

| Email | Password | Role |
|-------|----------|------|
| ops@pay.local | ops123 | operations |
| eng@pay.local | eng123 | engineering |
| compliance@pay.local | comp123 | compliance |
| admin@pay.local | admin123 | admin |
| viewer@pay.local | viewer123 | viewer |

Seeded demo: `XP-100000-DEMO` — $100,000 payment with sending fee, intermediary fee, FX difference, and a 19h compliance delay (classic leakage scenario).

## Core capabilities

1. Payment journey map across validation → sending bank → compliance → FX → intermediary → beneficiary → reconciliation  
2. ISO 20022-inspired event publishing (Kafka when enabled; in-memory fallback locally)  
3. **Value Leakage & Delay Attribution Engine** — fees, FX shortfall, delay location/duration  
4. Technical + business dual reports  
5. Investigation case queue with priority  
6. JWT + role-based access (ops sees business view; engineering sees technical detail)

## Docker

```bash
docker compose up --build
```

## Tests

```bash
cd backend && source .venv/bin/activate && pytest -q
```
