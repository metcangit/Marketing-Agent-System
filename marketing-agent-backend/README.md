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

The super-admin dashboard controls each tenant's agent assignments. Agents can
be assigned, removed, activated, or deactivated independently. FastAPI enforces
these assignments and records action usage in the public control plane for
30-day and lifetime reporting.

Super administrators can also create subscription plans with a price, currency,
duration, and included agents. Assigning or changing a tenant plan synchronizes
its agent access. Each assignment stores an immutable snapshot in the tenant's
subscription history, and plan expiry is enforced by the API.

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

## Password reset email

Set these values in `marketing-agent-backend/.env` to enable the **Forgot
password** link on the dashboard login page:

```dotenv
DASHBOARD_URL=http://localhost:3000
SMTP_HOST=smtp.example.com
SMTP_PORT=587
SMTP_USERNAME=your-smtp-user
SMTP_PASSWORD=your-smtp-password
SMTP_FROM_EMAIL=no-reply@example.com
SMTP_SSL=false
SMTP_STARTTLS=true
```

Use `SMTP_SSL=true` and `SMTP_STARTTLS=false` when the provider requires
implicit TLS, commonly on port 465 or a provider-specific port. Use the
defaults above for STARTTLS, commonly on port 587.

Reset links expire after 30 minutes, can be used once, and revoke all existing
sessions when the password changes. Existing deployments using `SMTP_USER`,
`SMTP_PASS`, and `EMAIL_FROM` are also supported.
