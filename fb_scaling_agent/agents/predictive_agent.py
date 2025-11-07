"""
Agente Preditivo - Previsão de Performance Futura.
Usa modelos de ML para prever ROAS final baseado em dados parciais.
"""

import logging
from typing import Optional
import numpy as np

from .base_agent import AbstractAgent
from core.data_models import CampaignState, Recommendation

logger = logging.getLogger(__name__)


class PredictiveAgent(AbstractAgent):
    """
    Agente responsável por prever a performance futura dos adsets.

    Em produção, usaria um modelo LightGBM treinado com dados históricos.
    Nesta implementação, simula predições baseadas em heurísticas.
    """

    def __init__(self):
        super().__init__(name="PredictiveAgent")
        self.model = None  # Em produção: carregar modelo LightGBM treinado
        logger.info(f"[{self.name}] Modelo preditivo carregado (simulado)")

    def execute(self, state: CampaignState) -> Optional[Recommendation]:
        """
        Prediz o ROAS final e atualiza o estado da campanha

        Este agente não gera recomendações diretas, mas enriquece o estado
        com predições que outros agentes podem usar.

        Args:
            state: Estado da campanha

        Returns:
            None (agente enriquecedor, não decisor)
        """
        metrics = state.metrics

        # Prediz ROAS D1 final
        predicted_roas = self.predict_final_roas(state)

        # Atualiza o estado com a predição
        state.predicted_roas_d1 = predicted_roas

        # Adiciona metadados
        state.metadata["prediction"] = {
            "predicted_roas_d1": predicted_roas,
            "current_roas": metrics.roas,
            "confidence": self._calculate_confidence(state),
            "model_version": "simulated_v1.0"
        }

        logger.info(
            f"[{self.name}] Adset {metrics.adset_id}: "
            f"ROAS atual {metrics.roas:.2f} → Predição D1 final {predicted_roas:.2f}"
        )

        # Este agente não gera recomendações, apenas enriquece o estado
        return None

    def predict_final_roas(self, state: CampaignState) -> float:
        """
        Prediz o ROAS D1 final baseado nos dados atuais

        Em produção, usaria features como:
        - Hora do dia
        - Taxa de conversão parcial
        - Velocidade de gasto
        - Performance histórica
        - Sazonalidade

        Args:
            state: Estado da campanha

        Returns:
            ROAS D1 previsto
        """
        metrics = state.metrics

        # Simulação de predição (substituir por modelo real em produção)
        if self.model:
            # features = self._extract_features(state)
            # return self.model.predict([features])[0]
            pass

        # Heurística simulada baseada em padrões reais
        current_roas = metrics.roas

        # Se já tem conversões, ajusta baseado em padrões típicos
        if metrics.conversions > 0:
            # Early signals costumam subestimar ROAS final
            # Aplica fator de correção baseado no volume de dados
            volume_factor = min(metrics.impressions / 50000, 1.0)

            # CTR alto sugere melhor performance futura
            ctr_factor = 1.0 + (max(metrics.ctr - 1.0, 0) * 0.1)

            # Frequência baixa é melhor (menos saturação)
            frequency_factor = 1.0 if metrics.frequency < 2.0 else 0.95

            # Calcula predição
            adjustment_factor = 1.05 + (0.15 * volume_factor) * ctr_factor * frequency_factor
            predicted_roas = current_roas * adjustment_factor

            # Aplica limites realistas
            predicted_roas = max(0, min(predicted_roas, current_roas * 1.5))

            return round(predicted_roas, 2)

        # Sem conversões ainda - retorna predição conservadora
        return 0.0

    def _calculate_confidence(self, state: CampaignState) -> float:
        """
        Calcula a confiança na predição baseada na quantidade de dados

        Args:
            state: Estado da campanha

        Returns:
            Score de confiança entre 0 e 1
        """
        metrics = state.metrics

        # Mais impressões = maior confiança
        impression_confidence = min(metrics.impressions / 50000, 1.0)

        # Mais conversões = maior confiança
        conversion_confidence = min(metrics.conversions / 20, 1.0) if metrics.conversions > 0 else 0

        # Média ponderada
        confidence = (impression_confidence * 0.4) + (conversion_confidence * 0.6)

        return round(confidence, 2)

    def _extract_features(self, state: CampaignState) -> np.ndarray:
        """
        Extrai features para o modelo de ML (para uso futuro)

        Args:
            state: Estado da campanha

        Returns:
            Array de features
        """
        metrics = state.metrics

        features = [
            metrics.spend,
            metrics.impressions,
            metrics.clicks,
            metrics.conversions,
            metrics.ctr,
            metrics.frequency,
            metrics.roas,
            # Adicionar mais features: hora do dia, dia da semana, etc.
        ]

        return np.array(features)
