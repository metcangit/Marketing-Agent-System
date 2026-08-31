import json

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.orchestrator.dispatcher import dispatch
from app.webhooks.signature import verify_meta_signature

router = APIRouter(prefix="/webhooks/whatsapp", tags=["webhooks"])


@router.get("")
def verify_webhook(
    hub_mode: str = Query(alias="hub.mode"),
    hub_verify_token: str = Query(alias="hub.verify_token"),
    hub_challenge: str = Query(alias="hub.challenge"),
) -> PlainTextResponse:
    if hub_mode == "subscribe" and hub_verify_token == settings.whatsapp_verify_token:
        return PlainTextResponse(hub_challenge)
    raise HTTPException(status_code=403, detail="Verification failed")


@router.post("")
async def receive_webhook(request: Request, db: Session = Depends(get_db)) -> dict:
    if not settings.whatsapp_app_secret:
        raise HTTPException(status_code=500, detail="WhatsApp webhook is not configured")

    body = await request.body()
    signature = request.headers.get("x-hub-signature-256")
    if not verify_meta_signature(body, signature, settings.whatsapp_app_secret):
        raise HTTPException(status_code=403, detail="Invalid signature")

    data = json.loads(body)

    for entry in data.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            for message in value.get("messages", []):
                payload = {
                    "source": "whatsapp",
                    "contact_id": message.get("from"),
                    "text": message.get("text", {}).get("body"),
                    "message_type": message.get("type"),
                }
                await dispatch("whatsapp_message", payload, db)

    return {"status": "received"}
