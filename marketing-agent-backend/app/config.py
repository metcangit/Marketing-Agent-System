from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", env_file_encoding="utf-8")

    database_url: str = "postgresql+psycopg2://postgres:postgres@localhost:5432/marketing_agent"
    fernet_key: str
    pagespeed_api_key: str | None = None
    google_search_api_key: str | None = None
    google_search_engine_id: str | None = None

    whatsapp_access_token: str | None = None
    whatsapp_phone_number_id: str | None = None
    whatsapp_app_secret: str | None = None
    whatsapp_verify_token: str | None = None

    instagram_access_token: str | None = None
    instagram_app_secret: str | None = None
    instagram_verify_token: str | None = None

    reddit_client_id: str | None = None
    reddit_client_secret: str | None = None
    reddit_user_agent: str = "marketing-agent-backend/0.1 (site audit bot)"

    # X (Twitter) API v2. Bearer token covers the read-only endpoints TwitterAgent
    # uses (search, mentions, post lookup); the four OAuth 1.0a user-context
    # credentials cover the write endpoints (posting replies, reading/sending DMs).
    # See app/integrations/twitter_client.py - validated via is_read_configured()/
    # is_write_configured(), not just at call time.
    x_bearer_token: str | None = None
    x_api_key: str | None = None
    x_api_secret: str | None = None
    x_access_token: str | None = None
    x_access_token_secret: str | None = None

    # Optional real provider override. Without it, the local sample API is used.
    # Provider URLs must include {awb}.
    shipment_tracking_api_url: str | None = None
    shipment_tracking_api_key: str | None = None
    shipment_tracking_auth_header: str = "Authorization"
    shipment_tracking_auth_scheme: str = "Bearer"

    # OpenAI powers all text generation (InboxAgent, PostCreatorAgent,
    # PostReplyAgent, BlogWriterAgent) and blog featured images.
    openai_api_key: str | None = None
    openai_text_model: str = "gpt-5.5"
    openai_image_model: str = "gpt-image-1"  # dall-e-3 is not available on this account

    generated_image_dir: str = "storage/generated-images"

    dashboard_url: str = "http://localhost:3000"
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = Field(
        default=None,
        validation_alias=AliasChoices("SMTP_USERNAME", "SMTP_USER"),
    )
    smtp_password: str | None = Field(
        default=None,
        validation_alias=AliasChoices("SMTP_PASSWORD", "SMTP_PASS"),
    )
    smtp_from_email: str | None = Field(
        default=None,
        validation_alias=AliasChoices("SMTP_FROM_EMAIL", "EMAIL_FROM"),
    )
    smtp_ssl: bool = False
    smtp_starttls: bool = True


settings = Settings()
