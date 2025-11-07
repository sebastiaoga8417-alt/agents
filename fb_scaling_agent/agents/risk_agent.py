"""
Agente de Risco - Circuit Breaker do Sistema.
Identifica condições de alto risco e gera recomendações de proteção.
"""

import logging
from typing import Optional, List, Tuple

from .base_agent import AbstractAgent
from core.data_models import CampaignState, Recommendation, ActionType

logger = logging.getLogger(__name__)


class RiskAgent(AbstractAgent):
    """
    Agente responsável por identificar e mitigar riscos.

    Atua como um circuit breaker - se detectar condições perigosas,
    suas recomendações têm prioridade máxima sobre outros agentes.

    Condições de risco monitoradas:
    - Gasto alto sem conversões
    - Frequência excessiva (saturação de audiência)
    - CTR muito baixo (criativo fraco)
    - Anomalias de leilão (CPA explosivo)
    """

    # Limiares de risco
    MAX_SPEND_WITHOUT_CONVERSIONS = 50.0  # USD
    MAX_FREQUENCY = 5.0  # Impressões por pessoa
    MIN_CTR_THRESHOLD = 0.5  # %
    MAX_CPA_MULTIPLIER = 3.0  # Em relação ao CPA histórico médio

    def __init__(self, target_cpa: float = 50.0):
        """
        Args:
            target_cpa: CPA alvo para comparação (pode vir de configuração)
        """
        super().__init__(name="RiskAgent")
        self.target_cpa = target_cpa

    def execute(self, state: CampaignState) -> Optional[Recommendation]:
        """
        Analisa riscos e retorna recomendação de mitigação se necessário

        Args:
            state: Estado da campanha

        Returns:
            Recomendação de PAUSE ou MAINTAIN se risco detectado, None caso contrário
        """
        metrics = state.metrics

        # Verifica cada condição de risco
        risk_flags = []

        # Risco 1: Gasto alto sem retorno
        if metrics.spend >= self.MAX_SPEND_WITHOUT_CONVERSIONS and metrics.conversions == 0:
            risk_flags.append((
                "CRITICAL",
                f"Gasto de ${metrics.spend:.2f} sem conversões. Possível problema de tracking ou targeting."
            ))

        # Risco 2: Saturação de audiência
        if metrics.frequency > self.MAX_FREQUENCY:
            risk_flags.append((
                "HIGH",
                f"Frequência excessiva ({metrics.frequency:.2f}). Audiência saturada, queda de performance iminente."
            ))

        # Risco 3: Criativo fraco
        if metrics.impressions > 5000 and metrics.ctr < self.MIN_CTR_THRESHOLD:
            risk_flags.append((
                "MEDIUM",
                f"CTR muito baixo ({metrics.ctr:.2f}%). Criativo não está ressoando com a audiência."
            ))

        # Risco 4: CPA explosivo
        if metrics.conversions > 0 and metrics.cpa > self.target_cpa * self.MAX_CPA_MULTIPLIER:
            risk_flags.append((
                "HIGH",
                f"CPA explosivo (${metrics.cpa:.2f} vs. alvo ${self.target_cpa:.2f}). "
                f"Anomalia de leilão ou queda brusca de CR."
            ))

        # Risco 5: ROAS criticamente baixo com gasto significativo
        if metrics.spend > 30 and metrics.conversions > 5 and metrics.roas < 1.0:
            risk_flags.append((
                "CRITICAL",
                f"ROAS crítico ({metrics.roas:.2f}x) com gasto de ${metrics.spend:.2f}. Perda garantida."
            ))

        # Se não há riscos, permite outros agentes decidirem
        if not risk_flags:
            logger.debug(f"[{self.name}] Adset {metrics.adset_id}: Nenhum risco detectado")
            state.risk_score = 0.0
            return None

        # Calcula score de risco agregado
        risk_score = self._calculate_risk_score(risk_flags)
        state.risk_score = risk_score
        state.metadata["risk_analysis"] = {
            "risk_score": risk_score,
            "flags": [flag[1] for flag in risk_flags]
        }

        # Decide ação baseada no nível de risco
        action, confidence = self._determine_action(risk_score, risk_flags)

        reasoning = self._build_reasoning(risk_flags, risk_score)

        recommendation = Recommendation(
            adset_id=metrics.adset_id,
            adset_name=metrics.name,
            action=action,
            confidence_score=confidence,
            reasoning=reasoning,
            agent_source=self.name,
            current_metrics={
                "spend": metrics.spend,
                "conversions": metrics.conversions,
                "roas": metrics.roas,
                "cpa": metrics.cpa,
                "frequency": metrics.frequency,
                "ctr": metrics.ctr,
                "risk_score": risk_score,
            }
        )

        self._log_decision(state, recommendation)
        return recommendation

    def _calculate_risk_score(self, risk_flags: List[Tuple[str, str]]) -> float:
        """
        Calcula score agregado de risco

        Args:
            risk_flags: Lista de tuplas (severity, reason)

        Returns:
            Score de 0 (sem risco) a 1 (risco máximo)
        """
        severity_weights = {
            "CRITICAL": 0.4,
            "HIGH": 0.25,
            "MEDIUM": 0.15,
            "LOW": 0.05
        }

        total_risk = sum(severity_weights.get(severity, 0.1) for severity, _ in risk_flags)

        # Normaliza entre 0 e 1
        return min(total_risk, 1.0)

    def _determine_action(
        self,
        risk_score: float,
        risk_flags: List[Tuple[str, str]]
    ) -> Tuple[ActionType, float]:
        """
        Determina a ação baseada no score de risco

        Args:
            risk_score: Score de risco calculado
            risk_flags: Flags de risco detectadas

        Returns:
            Tupla (ação, confiança)
        """
        # Se há flag CRITICAL, pausa imediatamente
        critical_flags = [flag for flag in risk_flags if flag[0] == "CRITICAL"]
        if critical_flags:
            return ActionType.PAUSE, 0.95

        # Risco alto: pausa
        if risk_score >= 0.6:
            return ActionType.PAUSE, 0.85

        # Risco médio: mantém e monitora
        if risk_score >= 0.3:
            return ActionType.MAINTAIN, 0.75

        # Risco baixo: mantém
        return ActionType.MAINTAIN, 0.65

    def _build_reasoning(self, risk_flags: List[Tuple[str, str]], risk_score: float) -> str:
        """
        Constrói explicação detalhada do risco

        Args:
            risk_flags: Lista de flags de risco
            risk_score: Score calculado

        Returns:
            String com reasoning detalhado
        """
        reasons = [flag[1] for flag in risk_flags]

        reasoning = (
            f"🚨 ALERTA DE RISCO (Score: {risk_score:.2f})\n\n"
            f"Condições de risco detectadas:\n"
        )

        for i, reason in enumerate(reasons, 1):
            reasoning += f"{i}. {reason}\n"

        reasoning += (
            f"\nRecomendação: Ação imediata necessária para prevenir perdas. "
            f"Revisar targeting, creative e configurações do adset."
        )

        return reasoning
