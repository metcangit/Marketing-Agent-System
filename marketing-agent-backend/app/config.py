from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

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

    # OpenAI powers all text generation (InboxAgent, PostCreatorAgent,
    # PostReplyAgent, BlogWriterAgent) and blog featured images.
    openai_api_key: str | None = None
    openai_text_model: str = "gpt-5.5"
    openai_image_model: str = "gpt-image-1"  # dall-e-3 is not available on this account

    generated_image_dir: str = "storage/generated-images"


settings = Settings()
