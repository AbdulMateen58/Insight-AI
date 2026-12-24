import os
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    APP_NAME: str = "InsightAI Analytics Engine"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: str = Field(default="development", description="Environment: development, test, production")
    DEBUG: bool = Field(default=True, description="Debug mode")
    HOST: str = Field(default="127.0.0.1", description="Host address")
    PORT: int = Field(default=8000, description="Port number")

    # CORS origins for frontend communication
    CORS_ORIGINS: List[str] = Field(
        default=["http://localhost:5173", "http://127.0.0.1:5173"],
        description="Allowed CORS origins"
    )

    # Storage and file boundaries
    STORAGE_DIR: str = Field(default="storage/sessions", description="Path for transient session storage")
    MAX_UPLOAD_SIZE_MB: int = Field(default=50, description="Maximum upload size in megabytes")
    SESSION_EXPIRY_HOURS: int = Field(default=24, description="Session retention lifespan in hours")

    # Optional AI Provider Configuration (never exposed to frontend)
    AI_PROVIDER: str = Field(default="mock", description="AI provider: mock, openai, anthropic, ollama")
    AI_API_KEY: str = Field(default="", description="Secret API key for external AI provider")
    AI_MODEL_NAME: str = Field(default="gpt-4o-mini", description="Model identifier")
    AI_TEMPERATURE: float = Field(default=0.2, description="Model sampling temperature")


settings = Settings()
