"""
Core module - Componentes fundamentais do sistema.
Contém modelos de dados, clientes de API e utilitários base.
"""

from .data_models import (
    AdSetMetrics,
    ActionType,
    Recommendation,
    CampaignState,
)
from .facebook_client import FacebookClient
from .redis_client import RedisClient

__all__ = [
    "AdSetMetrics",
    "ActionType",
    "Recommendation",
    "CampaignState",
    "FacebookClient",
    "RedisClient",
]
