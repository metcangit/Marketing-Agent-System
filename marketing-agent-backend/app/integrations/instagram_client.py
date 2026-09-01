import httpx

from app.config import settings

GRAPH_API_BASE = "https://graph.facebook.com/v21.0"
REQUEST_TIMEOUT = 15.0


def _token(access_token: str | None = None) -> str:
    token = access_token or settings.instagram_access_token
    if not token:
        raise RuntimeError("Instagram integration is not configured")
    return token


async def fetch_account_snapshot(instagram_account_id: str, access_token: str | None = None) -> dict:
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
        response = await client.get(
            f"{GRAPH_API_BASE}/{instagram_account_id}",
            params={
                "fields": "username,name,biography,followers_count,follows_count,media_count,profile_picture_url",
                "access_token": _token(access_token),
            },
        )
        response.raise_for_status()
        return response.json()


async def fetch_recent_media(
    instagram_account_id: str, access_token: str | None = None, limit: int = 8
) -> list[dict]:
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
        response = await client.get(
            f"{GRAPH_API_BASE}/{instagram_account_id}/media",
            params={
                "fields": "id,caption,media_type,permalink,timestamp,like_count,comments_count,media_url",
                "limit": limit,
                "access_token": _token(access_token),
            },
        )
        response.raise_for_status()
        return response.json().get("data", [])


async def fetch_media_comments(
    media_id: str, access_token: str | None = None, limit: int = 20
) -> list[dict]:
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
        response = await client.get(
            f"{GRAPH_API_BASE}/{media_id}/comments",
            params={
                "fields": "id,text,username,timestamp,like_count,hidden",
                "limit": limit,
                "access_token": _token(access_token),
            },
        )
        response.raise_for_status()
        return response.json().get("data", [])


async def fetch_recent_conversations(
    instagram_account_id: str, access_token: str | None = None, limit: int = 8
) -> list[dict]:
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
        response = await client.get(
            f"{GRAPH_API_BASE}/{instagram_account_id}/conversations",
            params={
                "platform": "instagram",
                "fields": "id,updated_time,messages.limit(3){id,from,message,created_time}",
                "limit": limit,
                "access_token": _token(access_token),
            },
        )
        response.raise_for_status()
        return response.json().get("data", [])


async def send_text_message(contact_id: str, message: str) -> dict:
    url = f"{GRAPH_API_BASE}/me/messages"
    params = {"access_token": _token()}
    body = {
        "recipient": {"id": contact_id},
        "message": {"text": message},
    }

    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.post(url, params=params, json=body)
        response.raise_for_status()
        return response.json()


async def hide_comment(comment_id: str, hidden: bool = True, access_token: str | None = None) -> dict:
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
        response = await client.post(
            f"{GRAPH_API_BASE}/{comment_id}",
            params={"hide": str(hidden).lower(), "access_token": _token(access_token)},
        )
        response.raise_for_status()
        return response.json()
