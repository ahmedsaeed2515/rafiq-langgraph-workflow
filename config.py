"""Application configuration loaded from environment variables."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for the Rafiq LangGraph workflow."""

    source_provider: str = "openfoodfacts"  # "openfoodfacts" | "c0r"
    openfoodfacts_url: str = "https://world.openfoodfacts.org/cgi/search.pl"
    openfoodfacts_user_agent: str = "RafiqUniProject/1.0 (student)"

    c0r_api_url: str = "https://api.c0r.ai/v1/search"
    c0r_api_key: str = ""
    c0r_auth_header: str = "Authorization"
    c0r_timeout_seconds: float = 45.0

    mock_mode: bool = False

    llm_provider: str = "openai"
    llm_model: str = "gpt-4o-mini"
    openai_api_key: str = ""
    google_api_key: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
