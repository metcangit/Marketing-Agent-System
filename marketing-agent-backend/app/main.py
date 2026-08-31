from fastapi import FastAPI

from app.routers import health, internal, websites
from app.webhooks import instagram, whatsapp

app = FastAPI(title="Marketing Agent Backend")

app.include_router(health.router)
app.include_router(internal.router)
app.include_router(websites.router)
app.include_router(whatsapp.router)
app.include_router(instagram.router)
