"""Configuration management using pydantic-settings."""
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Facebook API
    facebook_access_token: str = ""
    facebook_app_secret: str = ""
    facebook_ad_account_id: str = ""

    # Redis
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0
    redis_password: Optional[str] = None

    # API
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    # Dashboard
    dashboard_port: int = 8501

    # Agent
    check_interval_seconds: int = 300
    min_roas_threshold: float = 2.0
    target_roas: float = 2.3
    max_budget_increase_percent: int = 20

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
