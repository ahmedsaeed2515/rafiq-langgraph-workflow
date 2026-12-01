"""Application configuration loaded from environment variables."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for the Rafiq Medicine Reader workflow."""

    ocr_provider: str = "mock"  # easyocr | gemini | mock
    llm_provider: str = "none"  # gemini | groq | none
    llm_model: str = ""  # optional override; otherwise uses provider-specific model
    gemini_model: str = "gemini-2.0-flash"
    groq_model: str = "openai/gpt-oss-120b"
    google_api_key: str = ""
    groq_api_key: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
