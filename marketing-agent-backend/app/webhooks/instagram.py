import json

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.orchestrator.dispatcher import dispatch
from app.webhooks.signature import verify_meta_signature

router = APIRouter(prefix="/webhooks/instagram", tags=["webhooks"])


@router.get("")
def verify_webhook(
    hub_mode: str = Query(alias="hub.mode"),
    hub_verify_token: str = Query(alias="hub.verify_token"),
    hub_challenge: str = Query(alias="hub.challenge"),
) -> PlainTextResponse:
    if hub_mode == "subscribe" and hub_verify_token == settings.instagram_verify_token:
        return PlainTextResponse(hub_challenge)
    raise HTTPException(status_code=403, detail="Verification failed")


def _message_type(message: dict) -> str:
    if "text" in message:
        return "text"
    attachments = message.get("attachments") or []
    if attachments:
        return attachments[0].get("type", "unknown")
    return "unknown"


@router.post("")
async def receive_webhook(request: Request, db: Session = Depends(get_db)) -> dict:
    if not settings.instagram_app_secret:
        raise HTTPException(status_code=500, detail="Instagram webhook is not configured")

    body = await request.body()
    signature = request.headers.get("x-hub-signature-256")
    if not verify_meta_signature(body, signature, settings.instagram_app_secret):
        raise HTTPException(status_code=403, detail="Invalid signature")

    data = json.loads(body)

    for entry in data.get("entry", []):
        for event in entry.get("messaging", []):
            message = event.get("message")
            if message is None:
                continue  # read receipts, postbacks, reactions, etc.

            payload = {
                "source": "instagram",
                "contact_id": event.get("sender", {}).get("id"),
                "text": message.get("text"),
                "message_type": _message_type(message),
            }
            await dispatch("instagram_dm", payload, db)

    return {"status": "received"}
