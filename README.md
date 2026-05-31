# Balun

**Carrier allocation optimization platform — full-stack SaaS**

Balun is a web application for optimizing logistics carrier allocation. It minimizes total shipping costs for high-volume shippers while respecting configurable business constraints.

---

## Features

- **Multi-tenant SaaS architecture** — Each organization manages its own carrier constraints and optimization runs
- **REST API** — FastAPI backend with JWT authentication and PostgreSQL persistence
- **Constraint management** — Define volume minimums/maximums, batch eligibility rules, and custom penalties
- **Async optimization worker** — Celery + Redis for long-running optimization tasks
- **React + Vite frontend** — Dashboard for viewing results and managing constraints in real-time

---

## Build Status

| Phase | What | Status |
|-------|------|--------|
| Backend scaffold | FastAPI, auth, constraint CRUD, Celery integration | ✓ complete |
| Frontend scaffold | React, Vite, Tailwind, login & dashboard | ✓ complete |
| API integration | Full end-to-end run lifecycle working | ✓ complete |
| Database | SQLAlchemy ORM, async migrations, multi-tenant support | ✓ complete |

**Current state (2026-05-29):** Full application architecture is complete and tested. The optimization engine (formerly in `src/balun/engine/`) has been removed for this public repository. Frontend and API are fully functional; optimization features are stubbed out.

---

## Project Structure

```
balun/
├── src/balun/
│   ├── api/                      # FastAPI app + routers
│   │   ├── main.py               # App initialization, CORS, middleware
│   │   ├── deps.py               # JWT auth dependency
│   │   └── routers/
│   │       ├── auth.py           # Login, register, current user
│   │       ├── data.py           # Upload reference data (Bucket-1)
│   │       ├── constraints.py    # CRUD volume, batch, hub-penalty, forecast-split
│   │       └── runs.py           # Create/list/get optimization runs
│   │
│   ├── db/
│   │   ├── models.py             # SQLAlchemy ORM (Tenant, User, Run, Constraints)
│   │   └── session.py            # Async session factory
│   │
│   ├── workers/
│   │   ├── celery_app.py         # Celery instance config
│   │   └── tasks.py              # Optimization run orchestration (stub)
│   │
│   ├── engine/                   # [REMOVED] Optimization engine
│   │   └── (formerly held: optimizer, models, data prep, seeding, mutation)
│   │
│   └── cli.py                    # Command-line interface (stub)
│
├── alembic/                      # Database migrations
├── tests/                        # Test suite
├── scripts/
│   └── seed.py                   # Create pilot tenant and constraints
│
├── docker/
│   ├── Dockerfile.api
│   └── Dockerfile.worker
│
├── frontend/                     # React + Vite
│   ├── src/
│   │   ├── api/client.js         # Axios with Bearer token
│   │   ├── contexts/             # Auth state
│   │   ├── pages/                # Login, Dashboard, Constraints, RunList, RunDetail
│   │   └── components/           # Layout, PrivateRoute, StatusBadge
│   └── vite.config.js            # Dev proxy to /api
│
├── docker-compose.yml
├── pyproject.toml
├── .env.example                  # Configuration template
└── README.md
```

---

## Local Development Setup

### Prerequisites
- Python 3.11+
- Node.js 20+
- Docker Desktop (PostgreSQL + Redis)

### One-time setup

**1. Create `.env`**
```bash
cp .env.example .env
```

**2. Install Python dependencies**
```bash
# Windows: may need full path like C:\Users\...\Python313\python.exe
python -m pip install -e ".[dev]"
```

**3. Start infrastructure**
```bash
docker compose up postgres redis
```

**4. Run database migrations**
```bash
python -m alembic upgrade head
```

**5. Seed pilot data**
```bash
python scripts/seed.py
```

### Every session — 4 terminals

**Terminal 1 — Database & cache**
```bash
docker compose up postgres redis
```

**Terminal 2 — API**
```bash
uvicorn balun.api.main:app --reload --port 8000
```
Interactive docs: `http://localhost:8000/docs`

**Terminal 3 — Celery worker**
```bash
# Windows: may need -P solo flag
celery -A balun.workers.celery_app:celery worker --loglevel=info -P solo
```

**Terminal 4 — Frontend**
```bash
cd frontend
npm install   # first time only
npm run dev
```
App: `http://localhost:5173` — sign in with `admin@example.com` / `changeme123`

---

## API Overview

Full documentation at `http://localhost:8000/docs`

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/auth/login` | Get JWT token |
| GET | `/auth/me` | Current user info |
| POST | `/data/bucket1/{table}` | Upload reference data (CSV/XLSX) |
| GET | `/constraints/volume` | List carrier volume constraints |
| POST | `/constraints/volume` | Create/update constraint |
| DELETE | `/constraints/volume/{carrier}` | Delete constraint |
| POST | `/runs` | Launch optimization run (async) |
| GET | `/runs` | List runs for tenant |
| GET | `/runs/{id}` | Run status & basic info |
| GET | `/runs/{id}/result` | Full result (cost breakdown, carrier report) |
| GET | `/runs/{id}/lot-assignments/download` | Download full CSV |
| GET | `/health` | Health check |

---

## Data Model

### Tenants & Users
- Multi-tenant architecture — each organization is a `Tenant`
- Users belong to a tenant with role-based access (`admin`, `analyst`)

### Reference Data (Bucket-1)
Upload once per quarter:
- `carrier_rate` — shipping rates by carrier, zone, weight, order type
- `carrier_zip_zone` — zone mapping for carrier-zip pairs
- `carrier_hubs` — hub definitions per carrier
- `products_weights` — (optional) product ID → weight mapping
- `historical_avg_weight` — (optional) warehouse/order-type → avg weight

### Run Inputs (Bucket-2)
Per optimization run:
- `demand` or `forecast` — packages by warehouse, zip, order type, batch
- Format is auto-converted from alternative/custom formats if needed

### Constraints (Bucket-3)
Edited in-app, stored in database:

| Table | Columns | Type |
|-------|---------|------|
| `carrier_volume_constraints` | carrier, volume_min, volume_max | Hard — enforced by optimizer |
| `carrier_batch_constraints` | warehouse, carrier, order_type, max_batch_allowed | Filter — applied at data prep |
| `hub_penalty_config` | warehouse, max_free_hubs, penalty_per_extra | Soft — penalty in objective |
| `forecast_split_config` | type split %, batch split %, warehouse mapping | Conversion config |

---

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `DATABASE_URL` | PostgreSQL async connection | `postgresql+asyncpg://balun:changeme@localhost:5432/balun` |
| `REDIS_URL` | Redis connection | `redis://localhost:6379/0` |
| `JWT_SECRET` | Long random string for token signing | `change-this-to-a-long-random-string` |
| `JWT_ALGORITHM` | Token algorithm | `HS256` |
| `JWT_EXPIRY_HOURS` | Token lifetime | `24` |
| `ENGINE_*` | Optimizer parameters (internal) | — |

---

## Technical Stack

- **Backend:** FastAPI, SQLAlchemy (async ORM), PostgreSQL
- **Task Queue:** Celery + Redis
- **Frontend:** React, Vite, Tailwind CSS, Recharts, React Query
- **Database:** PostgreSQL with Alembic migrations
- **Containerization:** Docker & docker-compose

---

## Notes

- The optimization engine (`src/balun/engine/`) has been removed from this repository to focus on the full-stack application structure
- The application demonstrates multi-tenant architecture, async task handling, and a modern React + FastAPI stack
- All API and database integrations are fully functional; constraint management, data upload, and run orchestration are complete
- The application is suitable as a portfolio project showcasing backend API design, frontend state management, and full-stack integration
