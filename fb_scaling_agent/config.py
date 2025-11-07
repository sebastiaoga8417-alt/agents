"""
Configurações centralizadas do sistema usando Pydantic Settings.
Todas as credenciais e parâmetros são carregados de variáveis de ambiente.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional


class Settings(BaseSettings):
    """
    Configurações da aplicação carregadas do arquivo .env
    """
    # Facebook Ads API
    FB_APP_ID: str
    FB_APP_SECRET: str
    FB_ACCESS_TOKEN: str
    FB_AD_ACCOUNT_ID: str

    # Redis
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    REDIS_PASSWORD: Optional[str] = None

    # Telegram Bot
    TELEGRAM_BOT_TOKEN: str
    TELEGRAM_CHAT_ID: str

    # Sistema
    LOG_LEVEL: str = "INFO"
    EXECUTION_INTERVAL_HOURS: int = 1
    DRY_RUN: bool = True  # Se True, apenas simula as ações sem executá-las

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore"
    )


# Instância global de configurações
settings = Settings()
