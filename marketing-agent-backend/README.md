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
