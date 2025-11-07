"""
Classe base abstrata para todos os agentes do sistema.
Define a interface comum que todos os agentes devem implementar.
"""

from abc import ABC, abstractmethod
from typing import Optional
import logging

from core.data_models import CampaignState, Recommendation

logger = logging.getLogger(__name__)


class AbstractAgent(ABC):
    """
    Classe base abstrata para agentes de decisão.

    Cada agente implementa uma estratégia específica de análise
    e pode gerar uma recomendação baseada no estado da campanha.
    """

    def __init__(self, name: str = None):
        """
        Inicializa o agente

        Args:
            name: Nome do agente (usado para logging e tracking)
        """
        self.name = name or self.__class__.__name__
        logger.info(f"Agente '{self.name}' inicializado")

    @abstractmethod
    def execute(self, state: CampaignState) -> Optional[Recommendation]:
        """
        Executa a lógica do agente e retorna uma recomendação

        Args:
            state: Estado atual da campanha com todas as métricas

        Returns:
            Recomendação de ação ou None se o agente não tiver sugestões
        """
        pass

    def _log_decision(self, state: CampaignState, recommendation: Optional[Recommendation]):
        """
        Log padronizado das decisões do agente

        Args:
            state: Estado analisado
            recommendation: Recomendação gerada (ou None)
        """
        adset_id = state.metrics.adset_id
        adset_name = state.metrics.name

        if recommendation:
            logger.info(
                f"[{self.name}] Recomendação para {adset_name} ({adset_id}): "
                f"{recommendation.action.value} (confiança: {recommendation.confidence_score:.2f})"
            )
        else:
            logger.debug(f"[{self.name}] Nenhuma recomendação para {adset_name} ({adset_id})")

    def __repr__(self) -> str:
        return f"<{self.name}>"
