"""
Modelos de dados usando Pydantic para garantir validação e tipagem forte.
Define todas as estruturas de dados usadas no sistema de otimização.
"""

from datetime import datetime
from enum import Enum
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field, field_validator


class ActionType(str, Enum):
    """
    Tipos de ações que podem ser recomendadas para um adset
    """
    INCREASE_BUDGET = "INCREASE_BUDGET"
    DECREASE_BUDGET = "DECREASE_BUDGET"
    PAUSE = "PAUSE"
    MAINTAIN = "MAINTAIN"
    CLONE_WINNER = "CLONE_WINNER"


class AdSetMetrics(BaseModel):
    """
    Métricas de performance de um AdSet
    Todas as métricas são calculadas com janela de atribuição de 1 dia (1d click ou 1d view)
    """
    adset_id: str = Field(..., description="ID único do adset")
    name: str = Field(..., description="Nome do adset")

    # Métricas financeiras
    spend: float = Field(..., ge=0, description="Gasto total em USD")
    roas: float = Field(default=0.0, ge=0, description="Return on Ad Spend (1d)")
    cpa: float = Field(default=0.0, ge=0, description="Custo por aquisição (1d)")

    # Métricas de engajamento
    ctr: float = Field(default=0.0, ge=0, le=100, description="Click-through rate (%)")
    frequency: float = Field(default=0.0, ge=0, description="Frequência média de impressão")

    # Métricas de conversão
    conversions: int = Field(default=0, ge=0, description="Total de conversões (1d)")
    impressions: int = Field(default=0, ge=0, description="Total de impressões")
    clicks: int = Field(default=0, ge=0, description="Total de cliques")

    # Metadados
    timestamp: datetime = Field(default_factory=datetime.now, description="Timestamp da coleta")
    budget: float = Field(default=0.0, ge=0, description="Orçamento diário atual em USD")
    status: str = Field(default="ACTIVE", description="Status do adset")

    @field_validator('roas', 'cpa', mode='before')
    @classmethod
    def handle_none_values(cls, v):
        """Converte None para 0.0 para métricas numéricas"""
        return v if v is not None else 0.0

    class Config:
        json_schema_extra = {
            "example": {
                "adset_id": "23851234567890",
                "name": "Remarketing - Abandono de Carrinho",
                "spend": 150.50,
                "roas": 3.2,
                "cpa": 12.50,
                "ctr": 2.8,
                "frequency": 1.5,
                "conversions": 12,
                "impressions": 15000,
                "clicks": 420,
                "budget": 200.0,
                "status": "ACTIVE"
            }
        }


class Recommendation(BaseModel):
    """
    Recomendação de ação para um adset específico
    """
    adset_id: str = Field(..., description="ID do adset alvo")
    adset_name: str = Field(default="", description="Nome do adset")
    action: ActionType = Field(..., description="Ação recomendada")
    confidence_score: float = Field(..., ge=0, le=1, description="Confiança na recomendação (0-1)")
    reasoning: str = Field(..., description="Explicação detalhada da recomendação")

    suggested_values: Dict[str, Any] = Field(
        default_factory=dict,
        description="Valores sugeridos (ex: novo orçamento, % de mudança)"
    )

    agent_source: str = Field(default="Unknown", description="Nome do agente que gerou a recomendação")
    created_at: datetime = Field(default_factory=datetime.now, description="Timestamp da recomendação")

    # Métricas de contexto
    current_metrics: Optional[Dict[str, Any]] = Field(default=None, description="Snapshot das métricas atuais")

    class Config:
        json_schema_extra = {
            "example": {
                "adset_id": "23851234567890",
                "adset_name": "Remarketing - Abandono de Carrinho",
                "action": "INCREASE_BUDGET",
                "confidence_score": 0.92,
                "reasoning": "ROAS de 3.5x com 15 conversões. Performance estável e acima do limiar de 3.5. Aumento de 70% recomendado.",
                "suggested_values": {
                    "current_budget": 200.0,
                    "new_budget": 340.0,
                    "increase_percentage": 70
                },
                "agent_source": "BudgetAgent",
                "current_metrics": {
                    "roas": 3.5,
                    "spend": 150.50,
                    "conversions": 15
                }
            }
        }


class CampaignState(BaseModel):
    """
    Estado completo de um adset, incluindo métricas e predições
    Usado como contexto passado entre os agentes
    """
    metrics: AdSetMetrics = Field(..., description="Métricas atuais do adset")

    # Campos calculados pelos agentes
    predicted_roas_d1: Optional[float] = Field(
        default=None,
        description="ROAS D1 previsto pelo modelo preditivo"
    )

    risk_score: Optional[float] = Field(
        default=None,
        ge=0,
        le=1,
        description="Score de risco calculado (0=baixo, 1=alto)"
    )

    anomaly_detected: bool = Field(
        default=False,
        description="Flag indicando se foi detectada alguma anomalia"
    )

    historical_avg_roas: Optional[float] = Field(
        default=None,
        description="ROAS médio histórico dos últimos 7 dias"
    )

    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Metadados adicionais que os agentes podem usar"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "metrics": {
                    "adset_id": "23851234567890",
                    "name": "Remarketing - Abandono de Carrinho",
                    "spend": 150.50,
                    "roas": 3.2,
                    "conversions": 12,
                    "impressions": 15000
                },
                "predicted_roas_d1": 3.5,
                "risk_score": 0.15,
                "anomaly_detected": False,
                "historical_avg_roas": 3.1
            }
        }
