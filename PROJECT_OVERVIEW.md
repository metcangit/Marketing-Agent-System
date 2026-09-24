# Marketing Agent System — Project Overview

## What this is

An internal tool for running an agency's marketing operations for its clients' websites. For each client website you can: connect it (WordPress), run automated audits (technical SEO, Google indexing, brand/competitor, AI-visibility, Instagram), generate and publish blog posts, and run social agents (Twitter/X, Reddit, Instagram DMs, WhatsApp support). Anything an agent produces that's client-facing (a blog post, a reply) goes through an **approval queue** before it goes live — see `approvals/` and `models/approval_queue.py`.

## Tech stack

| Layer | Stack |
|---|---|
| Backend | Python, FastAPI, SQLAlchemy 2.x, Alembic migrations, Postgres |
| Frontend | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS, Prisma 6 |
| AI | OpenAI (`gpt-5.5` for text, `gpt-image-1` for images) via `integrations/llm_client.py` |
| Scraping/automation | httpx, BeautifulSoup, Playwright (chromium) |
| Integrations | WordPress (custom connector plugin), WhatsApp Business, Instagram, Reddit, X/Twitter, Google Custom Search, PageSpeed Insights, shipment tracking |
| Infra (local) | Docker Compose → single Postgres container |

Two apps, one shared Postgres database:

```
Marketing Agent System/
├── marketing-agent-backend/    FastAPI service — runs the AI "agents" (audits, blog, social)
├── marketing-agent-dashboard/  Next.js app — UI, and the only thing clients/users touch
└── docker-compose.yml          Local Postgres (port 55441 → 5432)
```

**How the two talk:** the dashboard's Next.js server components read most data **directly from Postgres via Prisma** (fast, no round trip). Any *action* (start an audit, publish a blog, etc.) goes through a small proxy route in `app/api/**/route.ts`, which forwards the request to the FastAPI backend at `BACKEND_API_URL` (defaults to `http://127.0.0.1:8000`). The backend does the work and writes results back to the same Postgres DB, which the dashboard then reads on next render/poll.

```
Browser → Next.js page (Prisma read) ──────────────┐
                                                     ▼
Browser → /app/api/.../route.ts → FastAPI backend → Postgres
```

---

## marketing-agent-backend (FastAPI)

```
app/
├── main.py            App entrypoint — registers every router below
├── config.py           Env/settings (API keys, DB url, etc.)
├── db.py               SQLAlchemy session/engine setup
├── security.py         Secret encryption/decryption (e.g. WP access tokens)
│
├── routers/            HTTP endpoints (FastAPI route handlers) — thin, no business logic
│   ├── websites.py         CRUD for client websites + connection status
│   ├── audits.py            Core SEO/site "audit_agent" endpoints
│   ├── google_audits.py     Google indexing audit + Brand/Competitor audit endpoints
│   ├── instagram_audits.py  Instagram audit endpoints
│   ├── blog_drafts.py       Blog generation/publish endpoints
│   ├── reddit_posts.py      Reddit agent endpoints
│   ├── twitter_posts.py     Twitter/X agent endpoints
│   ├── shipments.py         Shipment tracking lookups (support tooling)
│   ├── internal.py          Internal/cron-triggered endpoints
│   └── health.py            Health check
│
├── agents/              The actual "AI agent" logic — one class per capability
│   ├── base.py                    BaseAgent — shared run() contract
│   ├── audit_agent.py             Site SEO/technical audit
│   ├── google_indexing_agent.py   robots.txt / sitemap / per-page title,meta,canonical,noindex
│   ├── brand_competitor_agent.py  Brand vs competitor keyword/positioning analysis
│   ├── instagram_audit_agent.py   Instagram profile/content audit
│   ├── blog_writer_agent.py       Generates blog drafts
│   ├── post_creator_agent.py      Generates social posts
│   ├── post_reply_agent.py        Drafts replies to comments/mentions
│   ├── social_analysis_agent.py   Social account analysis
│   ├── twitter_agent.py / twitter_runner.py / twitter_mention_analyzer.py  X/Twitter agent + its runner + mention analysis
│   └── inbox_agent.py             Handles inbound messages (WhatsApp/IG DMs etc.)
│
├── orchestrator/        Glue between routers and agents — decides *when/how* agents run
│   ├── dispatcher.py               Generic "run this agent" dispatch
│   ├── registry.py                 Agent name → agent class registry
│   ├── audit_runner.py             Runs audit_agent, writes AuditRun rows
│   ├── google_audit_runner.py      Runs google_indexing_agent, writes GoogleAudit rows
│   └── brand_competitor_runner.py  Runs brand_competitor_agent (writes to the SAME GoogleAudit table — see note below)
│
├── models/               SQLAlchemy ORM models (= Postgres tables)
│   ├── website.py, client.py           Websites + the clients they belong to
│   ├── audit_run.py, google_audit.py   Audit results (google_audit.py backs BOTH Google-indexing and Brand/Competitor audits)
│   ├── blog_draft.py                   Generated blog posts
│   ├── instagram_audit.py              Instagram audit results
│   ├── twitter_activity.py, twitter_post.py, reddit_post.py  Social post/activity history
│   ├── approval_queue.py               Human-in-the-loop approval items
│   ├── audit_log.py                    System-wide activity/audit trail
│   ├── conversation.py                 Inbox/DM conversation state
│   └── support_config.py               Support/shipment-tool config
│
├── integrations/         Outbound clients to third-party services
│   ├── wp_connector.py             Talks to the WordPress connector plugin on the client's site
│   ├── llm_client.py               LLM API wrapper (used by the *_agent.py files)
│   ├── image_service.py, media_store.py  Generated-image creation + storage
│   ├── instagram_client.py, twitter_client.py, reddit_client.py, whatsapp_client.py  Platform API clients
│   └── shipment_tracking_client.py, sample_shipments.py  Support/shipment lookups
│
├── webhooks/             Inbound webhook receivers (platform → us)
│   ├── instagram.py, whatsapp.py   Handle inbound events/messages
│   └── signature.py                Verifies webhook signatures
│
├── alembic/               DB migrations (source of truth for schema changes)
├── scripts/                One-off/maintenance scripts
├── storage/ , data/         Local file storage (e.g. generated images)
└── tests/                   Backend tests
```

**Pattern to remember:** `router` (HTTP layer) → `orchestrator/*_runner.py` (kicks off + persists) → `agents/*_agent.py` (does the actual work, usually via `integrations/`) → `models/*.py` (DB row updated). If you're debugging "why does X show wrong data", the runner + agent pair for that feature is almost always where to look.

⚠️ **Known quirk:** `google_audits.py`/`google_audit.py` table is shared by two different agents (`google_indexing_agent` and `brand_competitor_agent`) that write *different shapes* into the same `pages_json`/`indexing_json` columns. They're distinguished only by `indexing_json.kind == "brand_competitor_analysis"`. Any page reading that table must filter by `kind`, as `brand-audit/page.tsx` does (see below) — `google-audit/page.tsx` was recently fixed to do the same.

---

## marketing-agent-dashboard (Next.js, App Router)

```
app/
├── api/                     Thin proxy routes → FastAPI backend (see diagram above)
│   ├── websites/, audits/, google-audits/, instagram-audits/
│   ├── blog-drafts/, brand-competitor-audits/, audit-runs/
│   ├── generated-images/, approvals/
│   └── each mirrors a backend router 1:1
│
├── websites/
│   ├── page.tsx             Website list
│   ├── new/NewWebsiteForm.tsx   "Add website" flow
│   └── [id]/                 Everything for one website, one folder per feature tab:
│       ├── page.tsx                 Website detail shell
│       ├── overview/                Overview tab (sidebar's default landing page)
│       ├── audits/                  Core SEO audit results
│       ├── google-audit/            Google indexing audit UI (GoogleAuditWorkspace.tsx)
│       ├── brand-audit/             Brand vs Competitor audit UI (BrandAuditWorkspace.tsx)
│       ├── instagram-audit/         Instagram audit UI
│       ├── ai-audit/                AI-specific audit UI
│       ├── blog/                    Blog draft generation/review UI
│       ├── twitter/                 X/Twitter agent UI
│       ├── reddit/                  Reddit agent UI
│       ├── VerifyConnectionForm.tsx WordPress connector verification
│       └── DeleteWebsiteButton.tsx
│
├── approvals/                Human approval queue UI
└── audit-log/                 System activity log UI

components/
├── Sidebar.tsx / SidebarNav.tsx   Left nav (per-website workflow links + Approvals/Audit Log)
├── AgentIntroCard.tsx             Shared "what this agent checks" card used across audit tabs
├── AuditProgressAnimation.tsx     Pending/running/failed state animation
└── ThemeToggle.tsx                 Light/dark toggle

lib/
├── prisma.ts          Prisma client singleton (direct DB reads in server components)
└── backendProxy.ts    Shared helpers for the app/api/* proxy routes

prisma/schema.prisma    Prisma schema — mirrors the backend's SQLAlchemy models 1:1 (same DB, two ORMs)
```

**Pattern to remember:** each `[id]/<feature>/` folder = `page.tsx` (server component, reads via Prisma) + `<Feature>Workspace.tsx` (client component: renders results, polls `/api/...` for in-progress runs, has the "Start" button). To find where a given tab's data comes from, start at its `page.tsx`.

---

## Data model (shared Postgres tables)

Backend (`models/*.py`, SQLAlchemy) and dashboard (`prisma/schema.prisma`) each have their own ORM pointed at the **same** tables — if you add/change a column, update both, plus an Alembic migration.

| Table | Purpose |
|---|---|
| `clients` | Agency's clients |
| `websites` | One row per client website — CMS type, WP credentials, connection status |
| `audit_runs` | Core technical SEO audit results (`audit_agent.py`) |
| `google_audits` | **Shared** by two agents: Google indexing audits and Brand/Competitor audits (distinguish via `indexing_json.kind`) |
| `instagram_audits` | Instagram profile/content audit results |
| `blog_drafts` | Generated blog posts (draft → approved/rejected → published) |
| `reddit_posts`, `twitter_posts`, `twitter_activities` | Social post history / activity logs |
| `approval_queue` | Human-in-the-loop review queue for agent output |
| `audit_log` | System-wide activity trail (shown in the dashboard's Audit Log tab) |
| `conversations`, `support_config` | Inbox/DM state and support-tool config (WhatsApp/shipment lookups) |

## Running it locally

```bash
# 1. Postgres (from repo root)
docker compose up -d postgres          # exposes Postgres on localhost:55441

# 2. Backend
cd marketing-agent-backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
cp .env.example .env                   # fill in FERNET_KEY, OPENAI_API_KEY at minimum
alembic upgrade head
uvicorn app.main:app --reload --port 8001

# 3. Dashboard (separate terminal, from repo root)
cd marketing-agent-dashboard
cp .env.example .env                   # DATABASE_URL + BACKEND_API_URL=http://127.0.0.1:8001
npx prisma generate
npm install
npm run dev                            # http://localhost:3000
```

Required env vars: backend `FERNET_KEY` (encrypts WP/site credentials) and `OPENAI_API_KEY` (powers every text/image-generating agent) are the only non-optional ones — everything else (WhatsApp, Instagram, Reddit, X, Google Search/PageSpeed, shipment tracking) degrades gracefully or is skipped if unset.

---

## Quick "where do I fix X" cheatsheet

| Symptom | Look in |
|---|---|
| Wrong/missing data on a dashboard tab | `app/websites/[id]/<tab>/page.tsx` (query) or `<Tab>Workspace.tsx` (render) |
| An audit produces wrong results | `marketing-agent-backend/app/agents/<x>_agent.py` |
| An audit never starts / stuck pending | `orchestrator/<x>_runner.py` and the matching `routers/<x>.py` |
| New field needed on a model | `models/<x>.py` (backend) **and** `prisma/schema.prisma` (dashboard) — both must match, plus an Alembic migration |
| Dashboard button doesn't do anything | `app/api/<feature>/route.ts` → confirm it hits the right backend route in `routers/` |
| WordPress site connection issues | `integrations/wp_connector.py` |
| Social platform posting/reading issues | `integrations/<platform>_client.py` + `agents/<platform>_agent.py` |
