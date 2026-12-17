"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for ProductPulse AI backend."""

    app_name: str = "ProductPulse AI"
    app_version: str = "0.1.0"
    environment: str = "development"

    # Database (MongoDB)
    mongodb_uri: str = ""
    mongodb_db_name: str = "productpulse"

    # Groq
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"

    # Hindsight Cloud
    hindsight_api_key: str = ""
    hindsight_base_url: str = "https://api.hindsight.ai"
    hindsight_bank_id: str = "productpulse-main"

    # CORS
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Optional protection for production seed/reset endpoint
    admin_seed_token: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a clean list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
