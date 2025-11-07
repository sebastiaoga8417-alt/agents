"""
Agente Estatístico - Validação de Significância de Dados.
Garante que há dados suficientes antes de tomar decisões críticas.
"""

import logging
from typing import Optional

from .base_agent import AbstractAgent
from core.data_models import CampaignState, Recommendation, ActionType

logger = logging.getLogger(__name__)


class StatisticalAgent(AbstractAgent):
    """
    Agente responsável por validar se há dados estatisticamente significativos
    antes de permitir que outros agentes tomem decisões.

    Atua como um gate-keeper do sistema de decisão.
    """

    # Limiares de significância
    MIN_IMPRESSIONS = 5000
    MIN_CLICKS = 50
    MIN_SPEND = 10.0  # USD

    def __init__(self):
        super().__init__(name="StatisticalAgent")

    def execute(self, state: CampaignState) -> Optional[Recommendation]:
        """
        Verifica se há dados suficientes para uma decisão confiável

        Args:
            state: Estado da campanha

        Returns:
            Recomendação de MAINTAIN se dados insuficientes, None caso contrário
        """
        metrics = state.metrics

        # Verifica cada critério de significância
        insufficient_reasons = []

        if metrics.impressions < self.MIN_IMPRESSIONS:
            insufficient_reasons.append(
                f"Impressões insuficientes ({metrics.impressions} < {self.MIN_IMPRESSIONS})"
            )

        if metrics.clicks < self.MIN_CLICKS:
            insufficient_reasons.append(
                f"Cliques insuficientes ({metrics.clicks} < {self.MIN_CLICKS})"
            )

        if metrics.spend < self.MIN_SPEND:
            insufficient_reasons.append(
                f"Gasto insuficiente (${metrics.spend:.2f} < ${self.MIN_SPEND})"
            )

        # Se há dados insuficientes, recomenda manter
        if insufficient_reasons:
            reasoning = (
                f"Dados insuficientes para decisão estatisticamente significativa. "
                f"Motivos: {'; '.join(insufficient_reasons)}. "
                f"Recomendação: aguardar mais dados antes de escalar ou modificar."
            )

            recommendation = Recommendation(
                adset_id=metrics.adset_id,
                adset_name=metrics.name,
                action=ActionType.MAINTAIN,
                confidence_score=0.95,  # Alta confiança na necessidade de manter
                reasoning=reasoning,
                agent_source=self.name,
                current_metrics={
                    "impressions": metrics.impressions,
                    "clicks": metrics.clicks,
                    "spend": metrics.spend,
                }
            )

            self._log_decision(state, recommendation)
            return recommendation

        # Dados suficientes - permite que outros agentes decidam
        logger.debug(
            f"[{self.name}] Adset {metrics.adset_id} tem dados suficientes "
            f"({metrics.impressions} imp, {metrics.clicks} cliques, ${metrics.spend:.2f})"
        )

        # Adiciona metadata ao estado para outros agentes
        state.metadata["statistical_validation"] = {
            "sufficient_data": True,
            "impressions": metrics.impressions,
            "clicks": metrics.clicks,
            "spend": metrics.spend,
        }

        return None  # Permite que outros agentes decidam
