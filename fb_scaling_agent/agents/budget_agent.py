"""
Agente de Orçamento - Lógica Principal de Escalonamento.
Responsável por decisões de aumento, redução ou manutenção de budget.
"""

import logging
from typing import Optional, Tuple

from .base_agent import AbstractAgent
from core.data_models import CampaignState, Recommendation, ActionType

logger = logging.getLogger(__name__)


class BudgetAgent(AbstractAgent):
    """
    Agente responsável pela decisão principal de escalonamento de orçamento.

    Estratégia de escalonamento baseada em ROAS D1:
    - ROAS >= 3.5: Aumento de 70%
    - ROAS >= 2.8 e < 3.5: Aumento de 50%
    - ROAS >= 2.3 e < 2.8: Aumento de 30%
    - ROAS >= 2.0 e < 2.3: MAINTAIN
    - ROAS < 2.0: Redução de 30%

    Requer mínimo de 20 conversões para escalar.
    """

    # Limiares de ROAS
    ROAS_TIER_AGGRESSIVE = 3.5  # 70% de aumento
    ROAS_TIER_STRONG = 2.8      # 50% de aumento
    ROAS_TIER_GOOD = 2.3        # 30% de aumento
    ROAS_TIER_ACCEPTABLE = 2.0  # Manter
    # < 2.0: Reduzir 30%

    # Requisitos mínimos
    MIN_CONVERSIONS_TO_SCALE = 20
    MIN_CONVERSIONS_TO_DECIDE = 5

    def __init__(self):
        super().__init__(name="BudgetAgent")

    def execute(self, state: CampaignState) -> Optional[Recommendation]:
        """
        Analisa ROAS e determina ação de orçamento

        Args:
            state: Estado da campanha

        Returns:
            Recomendação de ação de orçamento
        """
        metrics = state.metrics

        # Verifica se há conversões suficientes para decidir
        if metrics.conversions < self.MIN_CONVERSIONS_TO_DECIDE:
            logger.debug(
                f"[{self.name}] Adset {metrics.adset_id}: "
                f"Conversões insuficientes ({metrics.conversions} < {self.MIN_CONVERSIONS_TO_DECIDE})"
            )
            return None  # Deixa StatisticalAgent lidar

        # Usa ROAS previsto se disponível, senão usa ROAS atual
        roas_to_use = state.predicted_roas_d1 if state.predicted_roas_d1 else metrics.roas

        # Determina ação baseada no ROAS
        action, percentage_change, confidence = self._determine_budget_action(
            roas=roas_to_use,
            conversions=metrics.conversions,
            current_budget=metrics.budget
        )

        # Calcula novo orçamento se for mudança
        suggested_values = {}
        if action in [ActionType.INCREASE_BUDGET, ActionType.DECREASE_BUDGET]:
            new_budget = metrics.budget * (1 + percentage_change / 100)
            suggested_values = {
                "current_budget": metrics.budget,
                "new_budget": round(new_budget, 2),
                "change_percentage": percentage_change,
                "absolute_change": round(new_budget - metrics.budget, 2)
            }

        # Constrói reasoning detalhado
        reasoning = self._build_reasoning(
            action=action,
            roas=roas_to_use,
            conversions=metrics.conversions,
            current_budget=metrics.budget,
            percentage_change=percentage_change,
            is_predicted=state.predicted_roas_d1 is not None
        )

        recommendation = Recommendation(
            adset_id=metrics.adset_id,
            adset_name=metrics.name,
            action=action,
            confidence_score=confidence,
            reasoning=reasoning,
            suggested_values=suggested_values,
            agent_source=self.name,
            current_metrics={
                "roas": metrics.roas,
                "predicted_roas": state.predicted_roas_d1,
                "conversions": metrics.conversions,
                "spend": metrics.spend,
                "budget": metrics.budget,
            }
        )

        self._log_decision(state, recommendation)
        return recommendation

    def _determine_budget_action(
        self,
        roas: float,
        conversions: int,
        current_budget: float
    ) -> Tuple[ActionType, float, float]:
        """
        Determina a ação de orçamento baseada em ROAS e conversões

        Args:
            roas: ROAS a ser usado (previsto ou atual)
            conversions: Número de conversões
            current_budget: Orçamento atual em USD

        Returns:
            Tupla (ação, % de mudança, confiança)
        """

        # ROAS >= 3.5: Aumento agressivo de 70%
        if roas >= self.ROAS_TIER_AGGRESSIVE:
            if conversions >= self.MIN_CONVERSIONS_TO_SCALE:
                return ActionType.INCREASE_BUDGET, 70.0, 0.95
            else:
                # Quer escalar mas não tem conversões suficientes
                return ActionType.MAINTAIN, 0.0, 0.80

        # ROAS >= 2.8 e < 3.5: Aumento forte de 50%
        elif roas >= self.ROAS_TIER_STRONG:
            if conversions >= self.MIN_CONVERSIONS_TO_SCALE:
                return ActionType.INCREASE_BUDGET, 50.0, 0.90
            else:
                return ActionType.MAINTAIN, 0.0, 0.75

        # ROAS >= 2.3 e < 2.8: Aumento moderado de 30%
        elif roas >= self.ROAS_TIER_GOOD:
            if conversions >= self.MIN_CONVERSIONS_TO_SCALE:
                return ActionType.INCREASE_BUDGET, 30.0, 0.85
            else:
                return ActionType.MAINTAIN, 0.0, 0.70

        # ROAS >= 2.0 e < 2.3: Mantém
        elif roas >= self.ROAS_TIER_ACCEPTABLE:
            return ActionType.MAINTAIN, 0.0, 0.75

        # ROAS < 2.0: Reduz 30%
        else:
            return ActionType.DECREASE_BUDGET, -30.0, 0.80

    def _build_reasoning(
        self,
        action: ActionType,
        roas: float,
        conversions: int,
        current_budget: float,
        percentage_change: float,
        is_predicted: bool
    ) -> str:
        """
        Constrói explicação detalhada da decisão de orçamento

        Args:
            action: Ação recomendada
            roas: ROAS usado na decisão
            conversions: Número de conversões
            current_budget: Orçamento atual
            percentage_change: Percentual de mudança
            is_predicted: Se o ROAS é previsto ou real

        Returns:
            String com reasoning detalhado
        """
        roas_label = "ROAS D1 previsto" if is_predicted else "ROAS D1"

        if action == ActionType.INCREASE_BUDGET:
            if roas >= self.ROAS_TIER_AGGRESSIVE:
                tier = "EXCELENTE"
                emoji = "🚀"
            elif roas >= self.ROAS_TIER_STRONG:
                tier = "FORTE"
                emoji = "📈"
            else:
                tier = "BONS"
                emoji = "✅"

            reasoning = (
                f"{emoji} Performance {tier}!\n\n"
                f"{roas_label}: {roas:.2f}x com {conversions} conversões.\n"
                f"Performance {'estável e' if conversions >= self.MIN_CONVERSIONS_TO_SCALE else ''} "
                f"acima do limiar de {self._get_threshold_for_roas(roas):.1f}x.\n\n"
                f"💰 Recomendação: Aumentar orçamento em {abs(percentage_change):.0f}%\n"
                f"Novo orçamento sugerido: ${current_budget * (1 + percentage_change/100):.2f}/dia\n\n"
                f"Rationale: ROAS forte indica eficiência. Mais budget = mais conversões rentáveis."
            )

        elif action == ActionType.DECREASE_BUDGET:
            reasoning = (
                f"⚠️ Performance abaixo do aceitável\n\n"
                f"{roas_label}: {roas:.2f}x com {conversions} conversões.\n"
                f"ROAS abaixo do limiar mínimo de {self.ROAS_TIER_ACCEPTABLE:.1f}x.\n\n"
                f"💰 Recomendação: Reduzir orçamento em {abs(percentage_change):.0f}%\n"
                f"Novo orçamento sugerido: ${current_budget * (1 + percentage_change/100):.2f}/dia\n\n"
                f"Rationale: Proteger capital até que a performance melhore. "
                f"Considerar testar novos criativos ou ajustar targeting."
            )

        else:  # MAINTAIN
            if conversions < self.MIN_CONVERSIONS_TO_SCALE and roas >= self.ROAS_TIER_GOOD:
                reasoning = (
                    f"⏳ Performance promissora, mas amostra pequena\n\n"
                    f"{roas_label}: {roas:.2f}x com apenas {conversions} conversões.\n"
                    f"Mínimo para escalonamento: {self.MIN_CONVERSIONS_TO_SCALE} conversões.\n\n"
                    f"💰 Recomendação: MANTER orçamento atual de ${current_budget:.2f}/dia\n\n"
                    f"Rationale: Aguardar mais dados antes de escalar. "
                    f"ROAS é bom, mas precisamos de maior volume para validar consistência."
                )
            else:
                reasoning = (
                    f"📊 Performance estável\n\n"
                    f"{roas_label}: {roas:.2f}x com {conversions} conversões.\n"
                    f"ROAS dentro da faixa aceitável ({self.ROAS_TIER_ACCEPTABLE:.1f}x - {self.ROAS_TIER_GOOD:.1f}x).\n\n"
                    f"💰 Recomendação: MANTER orçamento atual de ${current_budget:.2f}/dia\n\n"
                    f"Rationale: Performance saudável e sustentável. Continuar monitorando."
                )

        return reasoning

    def _get_threshold_for_roas(self, roas: float) -> float:
        """Retorna o limiar que o ROAS ultrapassou"""
        if roas >= self.ROAS_TIER_AGGRESSIVE:
            return self.ROAS_TIER_AGGRESSIVE
        elif roas >= self.ROAS_TIER_STRONG:
            return self.ROAS_TIER_STRONG
        else:
            return self.ROAS_TIER_GOOD
