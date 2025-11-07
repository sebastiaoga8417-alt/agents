"""
FastAPI server - The hub of data communication.

This server acts as the central communication hub between the agent and the dashboard.
It provides:
- REST endpoints for dashboard data and actions
- WebSocket endpoint for real-time log streaming
- Integration with Redis Pub/Sub for agent communication
"""
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Dict
import asyncio
import json
from datetime import datetime

from core.config import settings
from core.models import (
    ActionPayload,
    DashboardData,
    AdSetMetrics,
    ActionType,
    AdSetStatus
)
from core.facebook_client import FacebookClient
from core.redis_client import RedisClient


app = FastAPI(
    title="FB Scaling Agent API",
    description="API for the Facebook Ads Scaling Agent Dashboard",
    version="1.0.0"
)

# CORS middleware for dashboard communication
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global instances
fb_client = FacebookClient()
redis_client = RedisClient()


class ConnectionManager:
    """Manages WebSocket connections for real-time log streaming."""

    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        """Accept and register a new WebSocket connection."""
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        """Remove a WebSocket connection."""
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        """Broadcast a message to all connected clients."""
        disconnected = []
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception as e:
                print(f"Error sending to client: {e}")
                disconnected.append(connection)

        # Clean up disconnected clients
        for conn in disconnected:
            self.disconnect(conn)


manager = ConnectionManager()


async def redis_pubsub_listener():
    """
    Background task that listens to Redis Pub/Sub and broadcasts to WebSocket clients.
    This creates the real-time pipeline: Agent -> Redis -> WebSocket -> Dashboard
    """
    pubsub = redis_client.subscribe_to_logs("agent_logs")

    while True:
        try:
            message = pubsub.get_message()
            if message and message['type'] == 'message':
                data = json.loads(message['data'])
                await manager.broadcast(data)
            await asyncio.sleep(0.1)  # Small delay to prevent tight loop
        except Exception as e:
            print(f"Error in pubsub listener: {e}")
            await asyncio.sleep(1)


@app.on_event("startup")
async def startup_event():
    """Start background tasks on server startup."""
    asyncio.create_task(redis_pubsub_listener())


@app.get("/")
async def root():
    """Health check endpoint."""
    return {
        "status": "running",
        "service": "FB Scaling Agent API",
        "timestamp": datetime.utcnow().isoformat()
    }


@app.get("/api/v1/dashboard/data", response_model=DashboardData)
async def get_dashboard_data():
    """
    Fetch the current state of all monitored adsets.

    Returns:
        DashboardData: Complete dashboard data including all adsets and summary metrics
    """
    try:
        # Get all cached adset IDs from Redis
        adset_ids = redis_client.get_all_adset_ids()

        adsets: List[AdSetMetrics] = []
        total_spend = 0.0
        total_revenue = 0.0
        active_count = 0
        paused_count = 0

        # Fetch each adset's state from cache
        for adset_id in adset_ids:
            state = redis_client.get_adset_state(adset_id)
            if state and state.metrics:
                adsets.append(state.metrics)
                total_spend += state.metrics.spend
                total_revenue += state.metrics.revenue

                if state.metrics.status == AdSetStatus.ACTIVE:
                    active_count += 1
                elif state.metrics.status == AdSetStatus.PAUSED:
                    paused_count += 1

        # Calculate average ROAS
        avg_roas = total_revenue / total_spend if total_spend > 0 else 0.0

        return DashboardData(
            adsets=adsets,
            total_spend=total_spend,
            total_revenue=total_revenue,
            average_roas=avg_roas,
            active_adsets=active_count,
            paused_adsets=paused_count
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching dashboard data: {str(e)}")


@app.post("/api/v1/dashboard/action")
async def execute_action(payload: ActionPayload):
    """
    Execute an action on one or more adsets.

    This endpoint allows the dashboard to send commands to modify adsets.

    Args:
        payload: ActionPayload containing action type, adset IDs, and optional value

    Returns:
        dict: Results of the action execution
    """
    try:
        results = {
            "success": [],
            "failed": [],
            "action": payload.action.value,
            "timestamp": datetime.utcnow().isoformat()
        }

        for adset_id in payload.adset_ids:
            try:
                success = False

                if payload.action == ActionType.PAUSE:
                    success = fb_client.pause_adset(adset_id)

                elif payload.action == ActionType.ACTIVATE:
                    success = fb_client.activate_adset(adset_id)

                elif payload.action == ActionType.INCREASE_BUDGET_PERCENT:
                    if payload.value is None:
                        raise ValueError("Value required for budget increase")

                    # Get current state to know current budget
                    state = redis_client.get_adset_state(adset_id)
                    if not state:
                        raise ValueError(f"AdSet {adset_id} not found in cache")

                    current_budget = state.metrics.daily_budget
                    new_budget = current_budget * (1 + payload.value / 100)
                    success = fb_client.update_adset_budget(adset_id, new_budget)

                elif payload.action == ActionType.SET_BUDGET:
                    if payload.value is None:
                        raise ValueError("Value required for budget setting")

                    success = fb_client.update_adset_budget(adset_id, payload.value)

                if success:
                    results["success"].append(adset_id)

                    # Publish action to logs for real-time monitoring
                    redis_client.publish_log("agent_logs", {
                        "type": "manual_action",
                        "action": payload.action.value,
                        "adset_id": adset_id,
                        "value": payload.value,
                        "timestamp": datetime.utcnow().isoformat()
                    })
                else:
                    results["failed"].append(adset_id)

            except Exception as e:
                results["failed"].append({"adset_id": adset_id, "error": str(e)})

        return results

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error executing action: {str(e)}")


@app.websocket("/ws/logs")
async def websocket_logs(websocket: WebSocket):
    """
    WebSocket endpoint for real-time log streaming.

    Clients connect here to receive live updates from the agent as it makes decisions.
    The flow is: Agent -> Redis Pub/Sub -> This WebSocket -> Dashboard
    """
    await manager.connect(websocket)
    try:
        while True:
            # Keep connection alive and handle any incoming messages
            data = await websocket.receive_text()
            # Echo back for heartbeat
            await websocket.send_json({"type": "heartbeat", "timestamp": datetime.utcnow().isoformat()})

    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        print(f"WebSocket error: {e}")
        manager.disconnect(websocket)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "server:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=True
    )
