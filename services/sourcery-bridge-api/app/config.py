from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Sourcery Bridge API"
    app_version: str = "0.2.0"
    transport_enabled: bool = False
    sourcery_integration_configured: bool = False
    webhook_signing_secret: str | None = None
    webhook_max_age_seconds: int = 300
    annaban_internal_api_key: str | None = None
    annaban_operator_token: str | None = None
