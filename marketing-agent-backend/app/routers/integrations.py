from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.integration_credentials import load_tenant_credentials, save_tenant_credentials

router = APIRouter(prefix="/integrations", tags=["integrations"])


class TwitterCredentialsUpdate(BaseModel):
    bearer_token: str = ""
    api_key: str = ""
    api_secret: str = ""
    access_token: str = ""
    access_token_secret: str = ""


class InstagramCredentialsUpdate(BaseModel):
    access_token: str = ""
    app_secret: str = ""
    account_id: str = ""


def _twitter_status(credentials: dict[str, str]) -> dict:
    return {
        "read_configured": bool(credentials.get("bearer_token")),
        "write_configured": all(
            credentials.get(key)
            for key in ("api_key", "api_secret", "access_token", "access_token_secret")
        ),
    }


@router.get("/twitter")
def get_twitter_credentials() -> dict:
    credentials, _ = load_tenant_credentials("twitter")
    return _twitter_status(credentials)


@router.put("/twitter")
def update_twitter_credentials(payload: TwitterCredentialsUpdate) -> dict:
    values = {key: value.strip() for key, value in payload.model_dump().items()}
    save_tenant_credentials("twitter", values)
    credentials, _ = load_tenant_credentials("twitter")
    return _twitter_status(credentials)


@router.get("/instagram")
def get_instagram_credentials() -> dict:
    credentials, metadata = load_tenant_credentials("instagram")
    return {
        "configured": bool(credentials.get("access_token")),
        "app_secret_configured": bool(credentials.get("app_secret")),
        "account_id": metadata.get("account_id", ""),
    }


@router.put("/instagram")
def update_instagram_credentials(payload: InstagramCredentialsUpdate) -> dict:
    account_id = payload.account_id.strip()
    if account_id and not account_id.isdigit():
        raise HTTPException(status_code=400, detail="Instagram account ID must be numeric")
    save_tenant_credentials(
        "instagram",
        {"access_token": payload.access_token.strip(), "app_secret": payload.app_secret.strip()},
        {"account_id": account_id},
    )
    return get_instagram_credentials()
