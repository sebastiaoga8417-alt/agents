"""
Main Agent Loop - The Autonomous Optimization Engine

This is the core of the fb_scaling_agent. It continuously monitors Facebook adsets,
analyzes their performance, and makes optimization decisions.

The agent:
1. Fetches adset metrics from Facebook
2. Analyzes performance using the Supervisor
3. Executes recommendations
4. Publishes all actions to Redis for real-time monitoring
5. Caches state in Redis for the dashboard
"""
import time
from datetime import datetime
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.live import Live
from rich.layout import Layout

from core.config import settings
from core.facebook_client import FacebookClient
from core.redis_client import RedisClient
from core.supervisor import Supervisor
from core.models import AdSetState, RecommendationType


console = Console()


def create_status_table(recommendations: list) -> Table:
    """Create a rich table for displaying recommendations."""
    table = Table(title="Agent Decisions", show_header=True, header_style="bold magenta")

    table.add_column("AdSet", style="cyan", no_wrap=True)
    table.add_column("ROAS", justify="right", style="green")
    table.add_column("Budget", justify="right", style="yellow")
    table.add_column("Action", style="bold")
    table.add_column("Reason", style="dim")

    for rec in recommendations:
        action_style = {
            RecommendationType.INCREASE_BUDGET: "green bold",
            RecommendationType.PAUSE: "red bold",
            RecommendationType.MAINTAIN: "yellow",
            RecommendationType.REACTIVATE: "blue bold"
        }.get(rec.recommendation_type, "white")

        table.add_row(
            rec.adset_name[:30],
            f"{rec.current_roas:.2f}",
            f"${rec.current_budget:.2f}",
            f"[{action_style}]{rec.recommendation_type.value}[/{action_style}]",
            rec.reason[:50]
        )

    return table


def main():
    """Main agent loop."""
    console.print(Panel.fit(
        "[bold cyan]🤖 FB Scaling Agent Started[/bold cyan]\n"
        f"Check Interval: {settings.check_interval_seconds}s\n"
        f"Min ROAS Threshold: {settings.min_roas_threshold}\n"
        f"Target ROAS: {settings.target_roas}",
        title="Commander Dashboard Agent",
        border_style="cyan"
    ))

    # Initialize clients
    fb_client = FacebookClient()
    redis_client = RedisClient()
    supervisor = Supervisor(fb_client)

    console.print("[yellow]Initializing connections...[/yellow]")

    iteration = 0

    try:
        while True:
            iteration += 1
            console.print(f"\n[bold blue]═══ Iteration {iteration} - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} ═══[/bold blue]")

            try:
                # Step 1: Fetch all active adsets
                console.print("[cyan]📊 Fetching active adsets...[/cyan]")
                adset_ids = fb_client.get_active_adsets()
                console.print(f"[green]✓ Found {len(adset_ids)} adsets to monitor[/green]")

                recommendations = []

                # Step 2: Process each adset
                for idx, adset_id in enumerate(adset_ids, 1):
                    console.print(f"[dim]Processing adset {idx}/{len(adset_ids)}: {adset_id}[/dim]")

                    # Fetch metrics
                    metrics = fb_client.get_adset_metrics(adset_id)
                    if not metrics:
                        console.print(f"[red]✗ Failed to fetch metrics for {adset_id}[/red]")
                        continue

                    # Create state
                    state = AdSetState(metrics=metrics)

                    # Cache in Redis for dashboard
                    redis_client.set_adset_state(adset_id, state)

                    # Get recommendation from supervisor
                    recommendation = supervisor.process_adset(state)
                    recommendations.append(recommendation)

                    # Publish to Redis for real-time monitoring
                    redis_client.publish_log("agent_logs", {
                        "type": "recommendation",
                        "adset_id": recommendation.adset_id,
                        "adset_name": recommendation.adset_name,
                        "recommendation_type": recommendation.recommendation_type.value,
                        "current_roas": recommendation.current_roas,
                        "current_budget": recommendation.current_budget,
                        "new_budget": recommendation.new_budget,
                        "reason": recommendation.reason,
                        "timestamp": recommendation.timestamp.isoformat()
                    })

                    # Execute if not MAINTAIN
                    if recommendation.recommendation_type != RecommendationType.MAINTAIN:
                        console.print(f"[yellow]⚡ Executing: {recommendation.recommendation_type.value}[/yellow]")
                        success = supervisor.execute_recommendation(recommendation)

                        if success:
                            console.print(f"[green]✓ Action executed successfully[/green]")

                            # Publish execution result
                            redis_client.publish_log("agent_logs", {
                                "type": "action_executed",
                                "adset_id": recommendation.adset_id,
                                "action": recommendation.recommendation_type.value,
                                "status": "success",
                                "timestamp": datetime.utcnow().isoformat()
                            })
                        else:
                            console.print(f"[red]✗ Action failed[/red]")

                            # Publish failure
                            redis_client.publish_log("agent_logs", {
                                "type": "action_failed",
                                "adset_id": recommendation.adset_id,
                                "action": recommendation.recommendation_type.value,
                                "timestamp": datetime.utcnow().isoformat()
                            })

                # Step 3: Display summary
                if recommendations:
                    console.print("\n")
                    console.print(create_status_table(recommendations))

                # Summary statistics
                total_actions = len([r for r in recommendations if r.recommendation_type != RecommendationType.MAINTAIN])
                console.print(f"\n[bold green]✓ Iteration complete: {total_actions} actions taken[/bold green]")

            except Exception as e:
                console.print(f"[red]✗ Error in iteration: {str(e)}[/red]")

                # Publish error
                redis_client.publish_log("agent_logs", {
                    "type": "error",
                    "message": str(e),
                    "timestamp": datetime.utcnow().isoformat()
                })

            # Wait for next iteration
            console.print(f"[dim]Sleeping for {settings.check_interval_seconds} seconds...[/dim]")
            time.sleep(settings.check_interval_seconds)

    except KeyboardInterrupt:
        console.print("\n[yellow]⚠ Agent stopped by user[/yellow]")

    finally:
        redis_client.close()
        console.print("[cyan]👋 Goodbye![/cyan]")


if __name__ == "__main__":
    main()
