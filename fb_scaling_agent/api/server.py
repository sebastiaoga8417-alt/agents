"""
API FastAPI para notificações e integrações externas.
Envia alertas para Telegram quando recomendações importantes são geradas.
"""

import logging
from typing import Optional

import httpx
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse

from config import settings
from core.data_models import Recommendation, ActionType

# Configuração de logging
logging.basicConfig(level=settings.LOG_LEVEL)
logger = logging.getLogger(__name__)

# Inicializa FastAPI
app = FastAPI(
    title="FB Scaling Agent API",
    description="API para notificações e integrações do sistema de otimização de anúncios",
    version="1.0.0"
)


@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "status": "online",
        "service": "FB Scaling Agent API",
        "version": "1.0.0"
    }


@app.get("/health")
async def health_check():
    """Health check detalhado"""
    return {
        "status": "healthy",
        "telegram_configured": bool(settings.TELEGRAM_BOT_TOKEN and settings.TELEGRAM_CHAT_ID),
        "dry_run_mode": settings.DRY_RUN
    }


@app.post("/notify/telegram")
async def send_telegram_notification(
    recommendation: Recommendation,
    background_tasks: BackgroundTasks
):
    """
    Envia uma notificação para o Telegram com a recomendação

    Args:
        recommendation: Objeto Recommendation a ser enviado
        background_tasks: FastAPI background tasks

    Returns:
        JSON com status da operação
    """
    # Valida configuração do Telegram
    if not settings.TELEGRAM_BOT_TOKEN or not settings.TELEGRAM_CHAT_ID:
        raise HTTPException(
            status_code=500,
            detail="Telegram não configurado. Defina TELEGRAM_BOT_TOKEN e TELEGRAM_CHAT_ID no .env"
        )

    # Agenda envio em background para não bloquear a resposta
    background_tasks.add_task(
        _send_telegram_message,
        recommendation=recommendation
    )

    return JSONResponse(
        status_code=202,
        content={
            "status": "accepted",
            "message": "Notificação agendada para envio",
            "adset_id": recommendation.adset_id
        }
    )


async def _send_telegram_message(recommendation: Recommendation):
    """
    Envia mensagem formatada para o Telegram

    Args:
        recommendation: Recomendação a ser enviada
    """
    try:
        # Formata mensagem HTML
        message = _format_telegram_message(recommendation)

        # Envia via API do Telegram
        telegram_api_url = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage"

        payload = {
            "chat_id": settings.TELEGRAM_CHAT_ID,
            "text": message,
            "parse_mode": "HTML",
            "disable_web_page_preview": True
        }

        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(telegram_api_url, json=payload)
            response.raise_for_status()

        logger.info(f"Notificação enviada para Telegram: {recommendation.adset_id}")

    except httpx.HTTPError as e:
        logger.error(f"Erro ao enviar mensagem para Telegram: {e}")
    except Exception as e:
        logger.error(f"Erro inesperado ao enviar notificação: {e}")


def _format_telegram_message(recommendation: Recommendation) -> str:
    """
    Formata a recomendação em uma mensagem HTML para o Telegram

    Args:
        recommendation: Recomendação a formatar

    Returns:
        String HTML formatada
    """
    # Emojis baseados na ação
    action_emojis = {
        ActionType.INCREASE_BUDGET: "🚀",
        ActionType.DECREASE_BUDGET: "⚠️",
        ActionType.PAUSE: "🛑",
        ActionType.MAINTAIN: "📊",
        ActionType.CLONE_WINNER: "🏆",
    }

    emoji = action_emojis.get(recommendation.action, "💡")

    # Monta mensagem
    message = f"{emoji} <b>FB Scaling Agent - Nova Recomendação</b>\n\n"

    message += f"<b>AdSet:</b> {recommendation.adset_name}\n"
    message += f"<b>ID:</b> <code>{recommendation.adset_id}</code>\n\n"

    message += f"<b>Ação:</b> {recommendation.action.value.replace('_', ' ').title()}\n"
    message += f"<b>Confiança:</b> {recommendation.confidence_score:.0%}\n"
    message += f"<b>Agente:</b> {recommendation.agent_source}\n\n"

    # Adiciona detalhes de orçamento se relevante
    if recommendation.suggested_values:
        if "new_budget" in recommendation.suggested_values:
            values = recommendation.suggested_values
            message += "<b>💰 Orçamento:</b>\n"
            message += f"  • Atual: ${values.get('current_budget', 0):.2f}/dia\n"
            message += f"  • Novo: ${values.get('new_budget', 0):.2f}/dia\n"
            message += f"  • Mudança: {values.get('change_percentage', 0):+.0f}%\n\n"

    # Adiciona métricas atuais
    if recommendation.current_metrics:
        metrics = recommendation.current_metrics
        message += "<b>📊 Métricas Atuais:</b>\n"

        if "roas" in metrics:
            message += f"  • ROAS: {metrics['roas']:.2f}x\n"
        if "conversions" in metrics:
            message += f"  • Conversões: {metrics['conversions']}\n"
        if "spend" in metrics:
            message += f"  • Gasto: ${metrics['spend']:.2f}\n"

        message += "\n"

    # Adiciona reasoning (limitado para não ficar muito longo)
    reasoning_preview = recommendation.reasoning[:500]
    if len(recommendation.reasoning) > 500:
        reasoning_preview += "..."

    message += f"<b>📝 Análise:</b>\n{reasoning_preview}\n"

    return message


@app.post("/webhook/facebook")
async def facebook_webhook(data: dict):
    """
    Webhook para receber eventos do Facebook (placeholder para expansão futura)

    Args:
        data: Dados do webhook

    Returns:
        Confirmação de recebimento
    """
    logger.info(f"Webhook recebido do Facebook: {data}")

    # TODO: Implementar lógica de processamento de webhooks
    # Por exemplo: mudanças de status, aprovações de anúncios, etc.

    return {"status": "received"}


if __name__ == "__main__":
    import uvicorn

    logger.info("🚀 Iniciando servidor de notificações...")

    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        log_level=settings.LOG_LEVEL.lower()
    )
