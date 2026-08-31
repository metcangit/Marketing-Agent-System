import httpx

from app.config import settings

GRAPH_API_BASE = "https://graph.facebook.com/v21.0"


async def send_text_message(contact_id: str, message: str) -> dict:
    if not settings.instagram_access_token:
        raise RuntimeError("Instagram integration is not configured")

    url = f"{GRAPH_API_BASE}/me/messages"
    params = {"access_token": settings.instagram_access_token}
    body = {
        "recipient": {"id": contact_id},
        "message": {"text": message},
    }

    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.post(url, params=params, json=body)
        response.raise_for_status()
        return response.json()
