"""
Agente de Criativo - Identificação de Winners e Sugestões de Expansão.
Identifica adsets vencedores e sugere clonagem para novas audiências.
"""

import logging
from typing import Optional

from .base_agent import AbstractAgent
from core.data_models import CampaignState, Recommendation, ActionType

logger = logging.getLogger(__name__)


class CreativeAgent(AbstractAgent):
    """
    Agente responsável por identificar "winners" e sugerir expansão criativa.

    Um adset é considerado winner quando:
    - ROAS > 3.0x
    - Volume significativo (>30 conversões)
    - Métricas de engajamento fortes (CTR > 2%, Freq < 3)

    Para winners, sugere clonagem para novas audiências e geração de variações.
    """

    # Critérios de winner
    MIN_ROAS_WINNER = 3.0
    MIN_CONVERSIONS_WINNER = 30
    MIN_CTR_WINNER = 2.0  # %
    MAX_FREQUENCY_WINNER = 3.0

    def __init__(self):
        super().__init__(name="CreativeAgent")

    def execute(self, state: CampaignState) -> Optional[Recommendation]:
        """
        Identifica winners e sugere ações de expansão

        Args:
            state: Estado da campanha

        Returns:
            Recomendação de CLONE_WINNER se for um winner, None caso contrário
        """
        metrics = state.metrics

        # Verifica se é um winner
        is_winner = self._is_winner(state)

        if not is_winner:
            logger.debug(f"[{self.name}] Adset {metrics.adset_id} não é um winner")
            return None

        # Constrói recomendação de clonagem
        reasoning = self._build_winner_reasoning(state)

        # Gera sugestões de variações criativas
        creative_suggestions = self._generate_creative_variations(state)

        recommendation = Recommendation(
            adset_id=metrics.adset_id,
            adset_name=metrics.name,
            action=ActionType.CLONE_WINNER,
            confidence_score=0.88,
            reasoning=reasoning,
            suggested_values={
                "creative_variations": creative_suggestions,
                "suggested_audiences": self._suggest_expansion_audiences(state),
                "winner_metrics": {
                    "roas": metrics.roas,
                    "conversions": metrics.conversions,
                    "ctr": metrics.ctr,
                    "frequency": metrics.frequency,
                }
            },
            agent_source=self.name,
            current_metrics={
                "roas": metrics.roas,
                "conversions": metrics.conversions,
                "spend": metrics.spend,
                "ctr": metrics.ctr,
            }
        )

        self._log_decision(state, recommendation)
        return recommendation

    def _is_winner(self, state: CampaignState) -> bool:
        """
        Determina se o adset é um winner

        Args:
            state: Estado da campanha

        Returns:
            True se for winner, False caso contrário
        """
        metrics = state.metrics

        # Usa ROAS previsto se disponível para decisão mais informada
        roas_to_check = state.predicted_roas_d1 if state.predicted_roas_d1 else metrics.roas

        criteria_met = [
            roas_to_check >= self.MIN_ROAS_WINNER,
            metrics.conversions >= self.MIN_CONVERSIONS_WINNER,
            metrics.ctr >= self.MIN_CTR_WINNER,
            metrics.frequency <= self.MAX_FREQUENCY_WINNER,
        ]

        # Deve atender todos os critérios
        return all(criteria_met)

    def _build_winner_reasoning(self, state: CampaignState) -> str:
        """
        Constrói reasoning para winner identificado

        Args:
            state: Estado da campanha

        Returns:
            String com reasoning detalhado
        """
        metrics = state.metrics

        reasoning = (
            f"🏆 WINNER IDENTIFICADO!\n\n"
            f"Este adset apresenta performance excepcional em todos os indicadores:\n\n"
            f"📊 Métricas:\n"
            f"• ROAS: {metrics.roas:.2f}x (>{self.MIN_ROAS_WINNER:.1f}x)\n"
            f"• Conversões: {metrics.conversions} (>{self.MIN_CONVERSIONS_WINNER})\n"
            f"• CTR: {metrics.ctr:.2f}% (>{self.MIN_CTR_WINNER:.1f}%)\n"
            f"• Frequência: {metrics.frequency:.2f} (<{self.MAX_FREQUENCY_WINNER:.1f})\n\n"
            f"🎯 Recomendação de Expansão:\n"
            f"1. Clonar para novas audiências similares\n"
            f"2. Testar variações do criativo vencedor\n"
            f"3. Expandir para placements adicionais\n\n"
            f"💡 Este criativo/mensagem está claramente ressoando com a audiência. "
            f"Maximize o potencial replicando a fórmula vencedora."
        )

        return reasoning

    def _generate_creative_variations(self, state: CampaignState) -> list:
        """
        Gera sugestões de variações criativas baseadas no winner

        Args:
            state: Estado da campanha

        Returns:
            Lista de sugestões de variação
        """
        metrics = state.metrics

        # Prompt para geração de novas copies (pode ser usado com GPT-4)
        copy_generation_prompt = f"""
Contexto: O adset "{metrics.name}" está performando excepcionalmente com:
- ROAS: {metrics.roas:.2f}x
- CTR: {metrics.ctr:.2f}%
- {metrics.conversions} conversões

Gere 3 variações de copy publicitário que mantenham o conceito vencedor
mas testem diferentes ângulos emocionais e calls-to-action.

Variações devem testar:
1. Urgência vs. Benefício de longo prazo
2. Social proof vs. Autoridade
3. Problema-Solução vs. Aspiracional
"""

        suggestions = [
            {
                "type": "angle_variation",
                "description": "Testar diferentes ângulos emocionais (urgência, social proof, aspiração)",
                "prompt": copy_generation_prompt
            },
            {
                "type": "format_variation",
                "description": "Adaptar para diferentes formatos (Carrossel → Vídeo → Stories)",
            },
            {
                "type": "cta_variation",
                "description": "Testar diferentes CTAs ('Saiba Mais' vs. 'Compre Agora' vs. 'Teste Grátis')",
            },
            {
                "type": "visual_variation",
                "description": "Manter copy, variar visual (cores, composição, lifestyle vs. produto)",
            }
        ]

        return suggestions

    def _suggest_expansion_audiences(self, state: CampaignState) -> list:
        """
        Sugere audiências para expansão baseado no winner

        Args:
            state: Estado da campanha

        Returns:
            Lista de sugestões de audiência
        """
        suggestions = [
            {
                "type": "lookalike",
                "description": "Lookalike 1-2% da audiência vencedora",
                "priority": "HIGH"
            },
            {
                "type": "interest_expansion",
                "description": "Expandir para interesses adjacentes/complementares",
                "priority": "MEDIUM"
            },
            {
                "type": "behavioral",
                "description": "Testar audiências comportamentais similares",
                "priority": "MEDIUM"
            },
            {
                "type": "geographic",
                "description": "Se limitado geograficamente, expandir para regiões similares",
                "priority": "LOW"
            }
        ]

        return suggestions
