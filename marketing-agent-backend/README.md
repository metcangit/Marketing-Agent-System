# marketing-agent-backend

FastAPI backend for the marketing agent system.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
cp .env.example .env  # edit DATABASE_URL if needed
```

## Database migrations

From the repository root, start PostgreSQL and apply every migration with:

```bash
make migrate
```

On a fresh database, this creates all application tables and Alembic's
`alembic_version` tracking table. It is safe to run again; only pending
migrations are applied.

The same command upgrades every existing SaaS tenant schema. Creating a user
from the admin dashboard creates a new isolated schema and applies the full
migration chain before the account becomes available.

Create the first administrator once:

```bash
make create-admin EMAIL=admin@example.com NAME="Admin User"
```

You can also run Alembic directly from this directory:

```bash
docker compose up -d postgres  # from the repo root
alembic upgrade head        # apply migrations
alembic revision --autogenerate -m "message"   # generate a new migration after model changes
```

## Run

```bash
uvicorn app.main:app --reload --port 8001
```

`GET /health` returns `{"status": "ok"}`.
