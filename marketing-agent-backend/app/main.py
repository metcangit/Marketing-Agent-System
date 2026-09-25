from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.integrations.media_store import image_dir
from app.routers import (
    admin,
    audits,
    auth,
    blog_drafts,
    dashboard,
    google_audits,
    health,
    instagram_audits,
    integrations,
    internal,
    reddit_posts,
    shipments,
    twitter_posts,
    websites,
)
from app.middleware import tenant_auth_middleware
from app.webhooks import instagram, whatsapp

app = FastAPI(title="Marketing Agent Backend")
app.middleware("http")(tenant_auth_middleware)

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(dashboard.router)
app.include_router(internal.router)
app.include_router(websites.router)
app.include_router(websites.api_router)
app.include_router(audits.router)
app.include_router(blog_drafts.router)
app.include_router(reddit_posts.router)
app.include_router(google_audits.router)
app.include_router(instagram_audits.router)
app.include_router(integrations.router)
app.include_router(twitter_posts.router)
app.include_router(shipments.router)
app.include_router(whatsapp.router)
app.include_router(instagram.router)

_image_dir = image_dir()
_image_dir.mkdir(parents=True, exist_ok=True)
app.mount("/generated-images", StaticFiles(directory=_image_dir), name="generated-images")
