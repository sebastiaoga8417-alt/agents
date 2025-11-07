"""
Agente Supervisor - Orquestrador Central do Sistema Multi-Agente.
Coordena a execução de todos os agentes e agrega recomendações.
"""

import logging
from typing import Optional, List

from .base_agent import AbstractAgent
from .statistical_agent import StatisticalAgent
from .predictive_agent import PredictiveAgent
from .risk_agent import RiskAgent
from .budget_agent import BudgetAgent
from .creative_agent import CreativeAgent

from core.data_models import CampaignState, Recommendation, ActionType

logger = logging.getLogger(__name__)


class SupervisorAgent(AbstractAgent):
    """
    Agente supervisor que coordena todos os agentes especializados.

    Fluxo de execução:
    1. StatisticalAgent: Valida significância dos dados
    2. PredictiveAgent: Enriquece estado com predições
    3. RiskAgent: Identifica condições de risco (prioridade máxima)
    4. BudgetAgent: Decisão principal de orçamento
    5. CreativeAgent: Identifica winners e oportunidades de expansão

    Lógica de agregação:
    - RiskAgent tem prioridade absoluta (circuit breaker)
    - Se sem risco, BudgetAgent é a recomendação principal
    - CreativeAgent complementa com insights de expansão
    """

    def __init__(self, target_cpa: float = 50.0):
        """
        Inicializa o supervisor e todos os agentes especializados

        Args:
            target_cpa: CPA alvo para o RiskAgent
        """
        super().__init__(name="SupervisorAgent")

        # Inicializa todos os agentes
        self.statistical_agent = StatisticalAgent()
        self.predictive_agent = PredictiveAgent()
        self.risk_agent = RiskAgent(target_cpa=target_cpa)
        self.budget_agent = BudgetAgent()
        self.creative_agent = CreativeAgent()

        logger.info(f"[{self.name}] Todos os agentes especializados inicializados")

    def execute(self, state: CampaignState) -> Optional[Recommendation]:
        """
        Este método não é usado diretamente. Use process_adset() ao invés.
        """
        return self.process_adset(state)

    def process_adset(self, state: CampaignState) -> Optional[Recommendation]:
        """
        Processa um adset através de todos os agentes e retorna a recomendação final

        Args:
            state: Estado da campanha

        Returns:
            Recomendação final agregada ou None
        """
        adset_id = state.metrics.adset_id
        adset_name = state.metrics.name

        logger.info(f"\n{'='*80}")
        logger.info(f"[{self.name}] Processando adset: {adset_name} ({adset_id})")
        logger.info(f"{'='*80}")

        # Coleta todas as recomendações
        recommendations: List[Recommendation] = []

        # 1. Validação Estatística (gate-keeper)
        logger.info(f"[{self.name}] Executando StatisticalAgent...")
        stat_recommendation = self.statistical_agent.execute(state)
        if stat_recommendation:
            # Se dados insuficientes, retorna imediatamente
            logger.info(f"[{self.name}] Dados insuficientes. Recomendação: MAINTAIN")
            return stat_recommendation

        # 2. Predição (enriquece o estado, não retorna recomendação)
        logger.info(f"[{self.name}] Executando PredictiveAgent...")
        self.predictive_agent.execute(state)

        # 3. Análise de Risco (prioridade máxima)
        logger.info(f"[{self.name}] Executando RiskAgent...")
        risk_recommendation = self.risk_agent.execute(state)
        if risk_recommendation:
            recommendations.append(risk_recommendation)
            # Se risco CRITICAL detectado (PAUSE), retorna imediatamente
            if risk_recommendation.action == ActionType.PAUSE:
                logger.warning(
                    f"[{self.name}] RISCO CRÍTICO detectado para {adset_name}. "
                    f"Recomendação de PAUSE tem prioridade absoluta."
                )
                return risk_recommendation

        # 4. Decisão de Orçamento (recomendação principal)
        logger.info(f"[{self.name}] Executando BudgetAgent...")
        budget_recommendation = self.budget_agent.execute(state)
        if budget_recommendation:
            recommendations.append(budget_recommendation)

        # 5. Análise Criativa (insights complementares)
        logger.info(f"[{self.name}] Executando CreativeAgent...")
        creative_recommendation = self.creative_agent.execute(state)
        if creative_recommendation:
            recommendations.append(creative_recommendation)

        # Agrega recomendações
        final_recommendation = self._aggregate_recommendations(
            recommendations=recommendations,
            state=state
        )

        if final_recommendation:
            logger.info(
                f"[{self.name}] Recomendação final para {adset_name}: "
                f"{final_recommendation.action.value} "
                f"(confiança: {final_recommendation.confidence_score:.2f})"
            )
        else:
            logger.info(f"[{self.name}] Nenhuma recomendação final para {adset_name}")

        logger.info(f"{'='*80}\n")

        return final_recommendation

    def _aggregate_recommendations(
        self,
        recommendations: List[Recommendation],
        state: CampaignState
    ) -> Optional[Recommendation]:
        """
        Agrega múltiplas recomendações em uma decisão final

        Lógica de prioridade:
        1. RiskAgent (se PAUSE ou risco alto)
        2. BudgetAgent (decisão principal)
        3. CreativeAgent (complementar)

        Args:
            recommendations: Lista de recomendações dos agentes
            state: Estado da campanha

        Returns:
            Recomendação final agregada
        """
        if not recommendations:
            return None

        # Separa recomendações por fonte
        risk_rec = next((r for r in recommendations if r.agent_source == "RiskAgent"), None)
        budget_rec = next((r for r in recommendations if r.agent_source == "BudgetAgent"), None)
        creative_rec = next((r for r in recommendations if r.agent_source == "CreativeAgent"), None)

        # Prioridade 1: RiskAgent
        if risk_rec:
            primary_recommendation = risk_rec
            logger.info(f"[{self.name}] RiskAgent tem prioridade. Ação: {risk_rec.action.value}")
        # Prioridade 2: BudgetAgent
        elif budget_rec:
            primary_recommendation = budget_rec
            logger.info(f"[{self.name}] BudgetAgent é a recomendação principal. Ação: {budget_rec.action.value}")
        else:
            # Sem recomendação principal
            logger.info(f"[{self.name}] Nenhuma recomendação principal")
            return None

        # Enriquece a recomendação principal com insights do CreativeAgent
        if creative_rec and creative_rec.action == ActionType.CLONE_WINNER:
            # Adiciona insights de winner ao reasoning
            enhanced_reasoning = (
                f"{primary_recommendation.reasoning}\n\n"
                f"📢 INSIGHT ADICIONAL DO CREATIVE AGENT:\n"
                f"{creative_rec.reasoning}\n\n"
                f"Sugestões de expansão disponíveis nos suggested_values."
            )

            # Merge suggested_values
            merged_values = {**primary_recommendation.suggested_values}
            if creative_rec.suggested_values:
                merged_values["creative_expansion"] = creative_rec.suggested_values

            # Cria nova recomendação enriquecida
            enhanced_recommendation = Recommendation(
                adset_id=primary_recommendation.adset_id,
                adset_name=primary_recommendation.adset_name,
                action=primary_recommendation.action,
                confidence_score=primary_recommendation.confidence_score,
                reasoning=enhanced_reasoning,
                suggested_values=merged_values,
                agent_source=f"{primary_recommendation.agent_source} + {creative_rec.agent_source}",
                current_metrics=primary_recommendation.current_metrics
            )

            return enhanced_recommendation

        return primary_recommendation

    def get_agent_summary(self) -> dict:
        """
        Retorna um resumo de todos os agentes ativos

        Returns:
            Dicionário com informações dos agentes
        """
        return {
            "supervisor": self.name,
            "agents": [
                {"name": self.statistical_agent.name, "role": "Validação de dados"},
                {"name": self.predictive_agent.name, "role": "Predição de ROAS"},
                {"name": self.risk_agent.name, "role": "Detecção de riscos"},
                {"name": self.budget_agent.name, "role": "Decisão de orçamento"},
                {"name": self.creative_agent.name, "role": "Identificação de winners"},
            ]
        }
