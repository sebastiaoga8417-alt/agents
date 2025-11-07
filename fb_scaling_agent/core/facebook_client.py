"""
Cliente para interação com a Facebook Marketing API.
Encapsula todas as operações de leitura e escrita de dados de campanhas.
"""

import logging
import time
from typing import List, Dict, Any, Optional
from datetime import datetime

from facebook_business.api import FacebookAdsApi
from facebook_business.adobjects.adaccount import AdAccount
from facebook_business.adobjects.adset import AdSet
from facebook_business.exceptions import FacebookRequestError

from config import settings
from .data_models import AdSetMetrics

logger = logging.getLogger(__name__)


class FacebookClient:
    """
    Cliente robusto para interagir com a Facebook Marketing API
    Implementa rate limiting, retry logic e tratamento de erros
    """

    # Janela de atribuição: 1 dia de clique ou 1 dia de visualização
    DEFAULT_ACTION_ATTRIBUTION_WINDOWS = ["1d_click", "1d_view"]

    def __init__(self):
        """Inicializa a API do Facebook com as credenciais do config"""
        try:
            FacebookAdsApi.init(
                app_id=settings.FB_APP_ID,
                app_secret=settings.FB_APP_SECRET,
                access_token=settings.FB_ACCESS_TOKEN,
            )
            self.ad_account = AdAccount(settings.FB_AD_ACCOUNT_ID)
            logger.info(f"Facebook API inicializada para conta: {settings.FB_AD_ACCOUNT_ID}")
        except Exception as e:
            logger.error(f"Erro ao inicializar Facebook API: {e}")
            raise

    def get_active_adsets(
        self,
        fields: Optional[List[str]] = None,
        max_retries: int = 3
    ) -> List[AdSetMetrics]:
        """
        Busca adsets ativos com suas métricas de performance

        Args:
            fields: Lista de campos para buscar. Se None, usa campos padrão.
            max_retries: Número máximo de tentativas em caso de erro

        Returns:
            Lista de objetos AdSetMetrics com os dados dos adsets ativos
        """
        if fields is None:
            fields = [
                'id',
                'name',
                'status',
                'daily_budget',
                'lifetime_budget',
                'insights{spend,actions,action_values,impressions,clicks,ctr,frequency}',
            ]

        params = {
            'effective_status': ['ACTIVE'],
            'time_range': {'since': 'today', 'until': 'today'},
        }

        adset_metrics_list = []
        retry_count = 0

        while retry_count < max_retries:
            try:
                adsets = self.ad_account.get_ad_sets(
                    fields=fields,
                    params=params
                )

                for adset in adsets:
                    try:
                        metrics = self._parse_adset_to_metrics(adset)
                        if metrics:
                            adset_metrics_list.append(metrics)
                    except Exception as e:
                        logger.error(f"Erro ao processar adset {adset.get('id', 'unknown')}: {e}")
                        continue

                logger.info(f"Coletados {len(adset_metrics_list)} adsets ativos")
                return adset_metrics_list

            except FacebookRequestError as e:
                retry_count += 1

                # Verifica rate limiting
                if e.api_error_code() == 17:  # Rate limit error
                    throttle_header = e.http_headers().get('X-FB-Ads-Insights-Throttle')
                    logger.warning(f"Rate limit atingido. Header: {throttle_header}")

                    if retry_count < max_retries:
                        wait_time = min(2 ** retry_count * 5, 60)  # Exponential backoff, max 60s
                        logger.info(f"Aguardando {wait_time}s antes de tentar novamente...")
                        time.sleep(wait_time)
                    else:
                        logger.error("Número máximo de tentativas atingido")
                        raise
                else:
                    logger.error(f"Erro na API do Facebook: {e.api_error_message()}")
                    raise

            except Exception as e:
                logger.error(f"Erro inesperado ao buscar adsets: {e}")
                raise

        return adset_metrics_list

    def _parse_adset_to_metrics(self, adset: Dict[str, Any]) -> Optional[AdSetMetrics]:
        """
        Converte um objeto de adset da API do Facebook em AdSetMetrics

        Args:
            adset: Dicionário com dados do adset da API

        Returns:
            Objeto AdSetMetrics ou None se não houver dados suficientes
        """
        try:
            adset_id = adset.get('id', '')
            name = adset.get('name', 'Unknown')
            status = adset.get('status', 'UNKNOWN')

            # Busca o orçamento (diário ou vitalício)
            budget = float(adset.get('daily_budget', 0)) / 100  # API retorna em centavos
            if budget == 0:
                budget = float(adset.get('lifetime_budget', 0)) / 100

            # Insights podem não existir se o adset não teve impressões ainda
            insights = adset.get('insights', {})
            if not insights or 'data' not in insights or len(insights['data']) == 0:
                logger.debug(f"Adset {adset_id} sem insights disponíveis")
                return None

            insight_data = insights['data'][0]

            # Extrai métricas básicas
            spend = float(insight_data.get('spend', 0))
            impressions = int(insight_data.get('impressions', 0))
            clicks = int(insight_data.get('clicks', 0))
            ctr = float(insight_data.get('ctr', 0))
            frequency = float(insight_data.get('frequency', 0))

            # Extrai conversões e valores (com atribuição 1d)
            conversions = 0
            conversion_value = 0.0

            actions = insight_data.get('actions', [])
            for action in actions:
                if action.get('action_type') in ['purchase', 'offsite_conversion.fb_pixel_purchase']:
                    conversions += int(action.get('value', 0))

            action_values = insight_data.get('action_values', [])
            for action_value in action_values:
                if action_value.get('action_type') in ['purchase', 'offsite_conversion.fb_pixel_purchase']:
                    conversion_value += float(action_value.get('value', 0))

            # Calcula métricas derivadas
            roas = conversion_value / spend if spend > 0 else 0.0
            cpa = spend / conversions if conversions > 0 else 0.0

            return AdSetMetrics(
                adset_id=adset_id,
                name=name,
                spend=spend,
                roas=roas,
                cpa=cpa,
                ctr=ctr,
                frequency=frequency,
                conversions=conversions,
                impressions=impressions,
                clicks=clicks,
                budget=budget,
                status=status,
                timestamp=datetime.now()
            )

        except Exception as e:
            logger.error(f"Erro ao parsear adset para métricas: {e}")
            return None

    def update_adset_budget(
        self,
        adset_id: str,
        new_budget: float,
        dry_run: bool = None
    ) -> bool:
        """
        Atualiza o orçamento diário de um adset

        Args:
            adset_id: ID do adset
            new_budget: Novo orçamento diário em USD
            dry_run: Se True, apenas simula. Se None, usa settings.DRY_RUN

        Returns:
            True se sucesso, False caso contrário
        """
        if dry_run is None:
            dry_run = settings.DRY_RUN

        if dry_run:
            logger.info(f"[DRY RUN] Atualizaria orçamento do adset {adset_id} para ${new_budget:.2f}")
            return True

        try:
            adset = AdSet(adset_id)
            # A API espera o valor em centavos
            budget_cents = int(new_budget * 100)

            adset.api_update(
                fields=[],
                params={'daily_budget': budget_cents}
            )

            logger.info(f"Orçamento do adset {adset_id} atualizado para ${new_budget:.2f}")
            return True

        except FacebookRequestError as e:
            logger.error(f"Erro ao atualizar orçamento do adset {adset_id}: {e.api_error_message()}")
            return False
        except Exception as e:
            logger.error(f"Erro inesperado ao atualizar orçamento: {e}")
            return False

    def pause_adset(
        self,
        adset_id: str,
        dry_run: bool = None
    ) -> bool:
        """
        Pausa um adset

        Args:
            adset_id: ID do adset
            dry_run: Se True, apenas simula. Se None, usa settings.DRY_RUN

        Returns:
            True se sucesso, False caso contrário
        """
        if dry_run is None:
            dry_run = settings.DRY_RUN

        if dry_run:
            logger.info(f"[DRY RUN] Pausaria o adset {adset_id}")
            return True

        try:
            adset = AdSet(adset_id)
            adset.api_update(
                fields=[],
                params={'status': AdSet.Status.paused}
            )

            logger.info(f"Adset {adset_id} pausado com sucesso")
            return True

        except FacebookRequestError as e:
            logger.error(f"Erro ao pausar adset {adset_id}: {e.api_error_message()}")
            return False
        except Exception as e:
            logger.error(f"Erro inesperado ao pausar adset: {e}")
            return False

    def get_adset_status(self, adset_id: str) -> Optional[str]:
        """
        Retorna o status atual de um adset

        Args:
            adset_id: ID do adset

        Returns:
            Status do adset ou None em caso de erro
        """
        try:
            adset = AdSet(adset_id)
            adset_data = adset.api_get(fields=['status'])
            return adset_data.get('status')
        except Exception as e:
            logger.error(f"Erro ao buscar status do adset {adset_id}: {e}")
            return None
