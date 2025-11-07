"""
Ponto de entrada principal do sistema de otimização de anúncios.
Executa o loop de orquestração que coleta dados e processa recomendações.
"""

import logging
import time
import sys
from datetime import datetime
from typing import List

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.logging import RichHandler

from config import settings
from core import FacebookClient, RedisClient, CampaignState
from agents import SupervisorAgent

# Configuração de logging com Rich
logging.basicConfig(
    level=settings.LOG_LEVEL,
    format="%(message)s",
    datefmt="[%X]",
    handlers=[RichHandler(rich_tracebacks=True)]
)

logger = logging.getLogger(__name__)
console = Console()


class AdOptimizationOrchestrator:
    """
    Orquestrador principal do sistema de otimização.
    Coordena a coleta de dados, processamento e aplicação de recomendações.
    """

    def __init__(self):
        """Inicializa todos os componentes do sistema"""
        console.print("\n[bold cyan]🚀 Inicializando FB Scaling Agent...[/bold cyan]\n")

        try:
            # Inicializa clientes
            console.print("[yellow]Conectando ao Facebook...[/yellow]")
            self.facebook_client = FacebookClient()

            console.print("[yellow]Conectando ao Redis...[/yellow]")
            self.redis_client = RedisClient()

            # Inicializa supervisor e agentes
            console.print("[yellow]Inicializando agentes de IA...[/yellow]")
            self.supervisor = SupervisorAgent(target_cpa=50.0)

            # Display agent summary
            self._display_agent_summary()

            console.print("\n[bold green]✅ Sistema inicializado com sucesso![/bold green]\n")

        except Exception as e:
            console.print(f"[bold red]❌ Erro na inicialização: {e}[/bold red]")
            logger.error(f"Erro fatal na inicialização: {e}", exc_info=True)
            sys.exit(1)

    def _display_agent_summary(self):
        """Exibe resumo dos agentes carregados"""
        summary = self.supervisor.get_agent_summary()

        table = Table(title="🤖 Agentes Ativos", show_header=True, header_style="bold magenta")
        table.add_column("Agente", style="cyan", width=20)
        table.add_column("Função", style="white", width=40)

        for agent in summary["agents"]:
            table.add_row(agent["name"], agent["role"])

        console.print(table)

    def run(self):
        """
        Loop principal de execução.
        Executa a cada N horas conforme configurado.
        """
        console.print(
            Panel.fit(
                f"[bold]Loop de otimização iniciado[/bold]\n"
                f"Intervalo: {settings.EXECUTION_INTERVAL_HOURS} hora(s)\n"
                f"Modo: {'🔒 DRY RUN (simulação)' if settings.DRY_RUN else '⚡ PRODUÇÃO'}",
                title="⚙️ Configuração",
                border_style="green"
            )
        )

        iteration = 0

        try:
            while True:
                iteration += 1
                console.print(f"\n[bold blue]{'='*80}[/bold blue]")
                console.print(f"[bold blue]🔄 Iteração #{iteration} - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}[/bold blue]")
                console.print(f"[bold blue]{'='*80}[/bold blue]\n")

                try:
                    self.process_all_adsets()
                except Exception as e:
                    logger.error(f"Erro durante processamento: {e}", exc_info=True)
                    console.print(f"[bold red]❌ Erro: {e}[/bold red]")

                # Aguarda próximo ciclo
                sleep_seconds = settings.EXECUTION_INTERVAL_HOURS * 3600
                console.print(
                    f"\n[dim]💤 Aguardando {settings.EXECUTION_INTERVAL_HOURS}h até próxima execução...[/dim]\n"
                )
                time.sleep(sleep_seconds)

        except KeyboardInterrupt:
            console.print("\n[yellow]⚠️  Interrupção recebida. Encerrando graciosamente...[/yellow]")
            self.shutdown()

    def process_all_adsets(self):
        """
        Processa todos os adsets ativos do ad account.
        """
        console.print("[bold]📊 Coletando adsets ativos...[/bold]")

        # Busca adsets ativos
        adsets_metrics = self.facebook_client.get_active_adsets()

        if not adsets_metrics:
            console.print("[yellow]⚠️  Nenhum adset ativo encontrado.[/yellow]")
            return

        console.print(f"[green]✓ {len(adsets_metrics)} adsets coletados[/green]\n")

        # Processa cada adset
        recommendations_made = 0

        for metrics in adsets_metrics:
            try:
                recommendation = self.process_single_adset(metrics)

                if recommendation:
                    recommendations_made += 1
                    self._display_recommendation(recommendation)

                    # Aplica a recomendação (se não for dry run)
                    self._apply_recommendation(recommendation, metrics)

            except Exception as e:
                logger.error(f"Erro ao processar adset {metrics.adset_id}: {e}", exc_info=True)
                continue

        # Resumo da execução
        console.print(f"\n[bold green]✅ Processamento concluído: {recommendations_made} recomendações geradas[/bold green]")

    def process_single_adset(self, metrics):
        """
        Processa um único adset através do sistema multi-agente

        Args:
            metrics: AdSetMetrics do adset

        Returns:
            Recommendation ou None
        """
        adset_id = metrics.adset_id

        # Adquire lock distribuído para evitar condições de corrida
        lock_key = f"adset_{adset_id}"

        try:
            with self.redis_client.lock(lock_key, timeout=300, blocking_timeout=10):
                # Cria estado da campanha
                state = CampaignState(metrics=metrics)

                # Busca histórico do Redis (se existir)
                historical_state = self.redis_client.get_campaign_state(adset_id)
                if historical_state:
                    state.historical_avg_roas = historical_state.get("avg_roas")
                    logger.debug(f"Histórico carregado para {adset_id}: ROAS médio {state.historical_avg_roas}")

                # Processa através do supervisor
                recommendation = self.supervisor.process_adset(state)

                # Atualiza estado no Redis
                self._update_state_in_redis(state)

                return recommendation

        except RuntimeError as e:
            logger.warning(f"Não foi possível adquirir lock para {adset_id}: {e}")
            return None

    def _display_recommendation(self, recommendation):
        """
        Exibe recomendação formatada no console usando Rich

        Args:
            recommendation: Objeto Recommendation
        """
        # Determina cor baseada na ação
        action_colors = {
            "INCREASE_BUDGET": "green",
            "DECREASE_BUDGET": "yellow",
            "PAUSE": "red",
            "MAINTAIN": "blue",
            "CLONE_WINNER": "magenta",
        }

        color = action_colors.get(recommendation.action.value, "white")

        # Cria tabela de recomendação
        table = Table(
            title=f"💡 Recomendação: {recommendation.adset_name}",
            show_header=True,
            header_style="bold",
            border_style=color
        )

        table.add_column("Campo", style="cyan", width=20)
        table.add_column("Valor", style="white", width=60)

        table.add_row("Adset ID", recommendation.adset_id)
        table.add_row("Ação", f"[bold {color}]{recommendation.action.value}[/bold {color}]")
        table.add_row("Confiança", f"{recommendation.confidence_score:.0%}")
        table.add_row("Agente", recommendation.agent_source)

        # Adiciona valores sugeridos se existirem
        if recommendation.suggested_values:
            if "new_budget" in recommendation.suggested_values:
                current = recommendation.suggested_values.get("current_budget", 0)
                new = recommendation.suggested_values.get("new_budget", 0)
                change = recommendation.suggested_values.get("change_percentage", 0)
                table.add_row(
                    "Orçamento",
                    f"${current:.2f} → ${new:.2f} ({change:+.0f}%)"
                )

        console.print("\n")
        console.print(table)

        # Exibe reasoning em painel separado
        console.print(
            Panel(
                recommendation.reasoning,
                title="📝 Análise Detalhada",
                border_style=color
            )
        )

    def _apply_recommendation(self, recommendation, metrics):
        """
        Aplica a recomendação ao adset (ou simula se DRY_RUN)

        Args:
            recommendation: Objeto Recommendation
            metrics: AdSetMetrics original
        """
        action = recommendation.action
        adset_id = recommendation.adset_id

        if settings.DRY_RUN:
            console.print(f"[dim]🔒 [DRY RUN] Ação {action.value} não foi aplicada (modo simulação)[/dim]\n")
            return

        # TODO: Descomentar para execução real
        # ATENÇÃO: Só ative em produção após validação completa!

        # if action == ActionType.INCREASE_BUDGET or action == ActionType.DECREASE_BUDGET:
        #     new_budget = recommendation.suggested_values.get("new_budget")
        #     if new_budget:
        #         success = self.facebook_client.update_adset_budget(
        #             adset_id=adset_id,
        #             new_budget=new_budget,
        #             dry_run=False
        #         )
        #         if success:
        #             console.print(f"[green]✅ Orçamento atualizado para ${new_budget:.2f}[/green]\n")
        #         else:
        #             console.print(f"[red]❌ Falha ao atualizar orçamento[/red]\n")
        #
        # elif action == ActionType.PAUSE:
        #     success = self.facebook_client.pause_adset(
        #         adset_id=adset_id,
        #         dry_run=False
        #     )
        #     if success:
        #         console.print(f"[green]✅ Adset pausado com sucesso[/green]\n")
        #     else:
        #         console.print(f"[red]❌ Falha ao pausar adset[/red]\n")

        console.print(f"[dim]⚡ [PRODUÇÃO] Ação {action.value} seria aplicada aqui (descomente o código acima)[/dim]\n")

    def _update_state_in_redis(self, state: CampaignState):
        """
        Atualiza o estado da campanha no Redis para tracking histórico

        Args:
            state: CampaignState processado
        """
        state_dict = {
            "adset_id": state.metrics.adset_id,
            "last_roas": state.metrics.roas,
            "last_conversions": state.metrics.conversions,
            "last_spend": state.metrics.spend,
            "predicted_roas": state.predicted_roas_d1,
            "risk_score": state.risk_score,
            "timestamp": state.metrics.timestamp.isoformat(),
        }

        self.redis_client.set_campaign_state(
            adset_id=state.metrics.adset_id,
            state=state_dict,
            ttl=86400 * 7  # 7 dias
        )

    def shutdown(self):
        """Encerra graciosamente todos os componentes"""
        console.print("[yellow]🔌 Fechando conexões...[/yellow]")

        try:
            self.redis_client.close()
            console.print("[green]✅ Sistema encerrado com sucesso[/green]")
        except Exception as e:
            console.print(f"[red]Erro ao encerrar: {e}[/red]")


def main():
    """Ponto de entrada da aplicação"""
    orchestrator = AdOptimizationOrchestrator()
    orchestrator.run()


if __name__ == "__main__":
    main()
