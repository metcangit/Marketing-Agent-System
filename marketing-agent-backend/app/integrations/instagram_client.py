import httpx

from app.config import settings
from app.integration_credentials import load_tenant_credentials

FACEBOOK_GRAPH_API_BASE = "https://graph.facebook.com/v21.0"
INSTAGRAM_GRAPH_API_BASE = "https://graph.instagram.com/v21.0"
REQUEST_TIMEOUT = 15.0


def _token(access_token: str | None = None) -> str:
    credentials, _ = load_tenant_credentials("instagram")
    token = access_token or credentials.get("access_token") or settings.instagram_access_token
    if not token:
        raise RuntimeError("Instagram integration is not configured")
    return token


def _graph_api_base(access_token: str | None = None) -> str:
    token = _token(access_token)
    if token.startswith("IG"):
        return INSTAGRAM_GRAPH_API_BASE
    return FACEBOOK_GRAPH_API_BASE


def _raise_for_graph_error(response: httpx.Response) -> None:
    try:
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        try:
            payload = response.json()
        except ValueError:
            payload = {}

        graph_error = payload.get("error") if isinstance(payload, dict) else None
        if isinstance(graph_error, dict):
            message = graph_error.get("message") or str(exc)
            details = [
                f"Meta Graph API error: {message}",
                f"status={response.status_code}",
            ]
            if graph_error.get("type"):
                details.append(f"type={graph_error['type']}")
            if graph_error.get("code"):
                details.append(f"code={graph_error['code']}")
            if graph_error.get("error_subcode"):
                details.append(f"subcode={graph_error['error_subcode']}")
            if graph_error.get("fbtrace_id"):
                details.append(f"fbtrace_id={graph_error['fbtrace_id']}")
            raise RuntimeError("; ".join(details)) from exc

        raise RuntimeError(f"Meta Graph API request failed with status {response.status_code}") from exc


async def fetch_account_snapshot(instagram_account_id: str, access_token: str | None = None) -> dict:
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
        response = await client.get(
            f"{_graph_api_base(access_token)}/{instagram_account_id}",
            params={
                "fields": "username,name,biography,followers_count,follows_count,media_count,profile_picture_url",
                "access_token": _token(access_token),
            },
        )
        _raise_for_graph_error(response)
        return response.json()


async def fetch_recent_media(
    instagram_account_id: str, access_token: str | None = None, limit: int = 8
) -> list[dict]:
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
        response = await client.get(
            f"{_graph_api_base(access_token)}/{instagram_account_id}/media",
            params={
                "fields": (
                    "id,caption,media_type,permalink,timestamp,like_count,comments_count,"
                    "media_url,thumbnail_url,children{id,media_type,media_url,thumbnail_url}"
                ),
                "limit": limit,
                "access_token": _token(access_token),
            },
        )
        _raise_for_graph_error(response)
        return response.json().get("data", [])


async def fetch_media_comments(
    media_id: str, access_token: str | None = None, limit: int = 20
) -> list[dict]:
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
        response = await client.get(
            f"{_graph_api_base(access_token)}/{media_id}/comments",
            params={
                "fields": "id,text,username,timestamp,like_count,hidden",
                "limit": limit,
                "access_token": _token(access_token),
            },
        )
        _raise_for_graph_error(response)
        return response.json().get("data", [])


async def fetch_recent_conversations(
    instagram_account_id: str, access_token: str | None = None, limit: int = 8
) -> list[dict]:
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
        response = await client.get(
            f"{_graph_api_base(access_token)}/{instagram_account_id}/conversations",
            params={
                "platform": "instagram",
                "fields": "id,updated_time,messages.limit(3){id,from,message,created_time}",
                "limit": limit,
                "access_token": _token(access_token),
            },
        )
        _raise_for_graph_error(response)
        return response.json().get("data", [])


async def send_text_message(contact_id: str, message: str) -> dict:
    url = f"{_graph_api_base()}/me/messages"
    params = {"access_token": _token()}
    body = {
        "recipient": {"id": contact_id},
        "message": {"text": message},
    }

    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.post(url, params=params, json=body)
        _raise_for_graph_error(response)
        return response.json()


async def hide_comment(comment_id: str, hidden: bool = True, access_token: str | None = None) -> dict:
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
        response = await client.post(
            f"{_graph_api_base(access_token)}/{comment_id}",
            params={"hide": str(hidden).lower(), "access_token": _token(access_token)},
        )
        _raise_for_graph_error(response)
        return response.json()
