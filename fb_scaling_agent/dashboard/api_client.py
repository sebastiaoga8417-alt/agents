"""
API Client for Dashboard Communication

This module encapsulates all HTTP and WebSocket communication between
the dashboard and the FastAPI backend.
"""
import httpx
import asyncio
import json
from typing import Optional, Dict, Any, AsyncGenerator
import websockets
from datetime import datetime


class APIClient:
    """Client for communicating with the FastAPI backend."""

    def __init__(self, base_url: str = "http://localhost:8000"):
        """
        Initialize the API client.

        Args:
            base_url: Base URL of the FastAPI server
        """
        self.base_url = base_url
        self.ws_url = base_url.replace("http://", "ws://").replace("https://", "wss://")

    def get_dashboard_data(self) -> Optional[Dict[str, Any]]:
        """
        Fetch the current dashboard data from the API.

        Returns:
            dict: Dashboard data including all adsets and metrics
            None: If the request fails
        """
        try:
            with httpx.Client(timeout=30.0) as client:
                response = client.get(f"{self.base_url}/api/v1/dashboard/data")
                response.raise_for_status()
                return response.json()
        except httpx.HTTPError as e:
            print(f"Error fetching dashboard data: {e}")
            return None
        except Exception as e:
            print(f"Unexpected error: {e}")
            return None

    def post_action(self, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Send an action command to the API.

        Args:
            payload: Action payload containing action type, adset IDs, and optional value

        Returns:
            dict: Results of the action execution
            None: If the request fails
        """
        try:
            with httpx.Client(timeout=60.0) as client:
                response = client.post(
                    f"{self.base_url}/api/v1/dashboard/action",
                    json=payload
                )
                response.raise_for_status()
                return response.json()
        except httpx.HTTPError as e:
            print(f"Error posting action: {e}")
            return None
        except Exception as e:
            print(f"Unexpected error: {e}")
            return None

    async def listen_to_logs(self) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Connect to the WebSocket and yield log messages as they arrive.

        This is an async generator that continuously yields log messages
        from the agent in real-time.

        Yields:
            dict: Log message from the agent

        Example:
            async for log in client.listen_to_logs():
                print(log)
        """
        websocket_url = f"{self.ws_url}/ws/logs"

        while True:
            try:
                async with websockets.connect(
                    websocket_url,
                    ping_interval=20,
                    ping_timeout=10
                ) as websocket:
                    print(f"✓ Connected to WebSocket: {websocket_url}")

                    while True:
                        try:
                            message = await websocket.recv()
                            data = json.loads(message)

                            # Skip heartbeat messages
                            if data.get("type") == "heartbeat":
                                continue

                            yield data

                        except websockets.exceptions.ConnectionClosed:
                            print("WebSocket connection closed, reconnecting...")
                            break
                        except json.JSONDecodeError as e:
                            print(f"Error decoding JSON: {e}")
                            continue

            except Exception as e:
                print(f"WebSocket error: {e}")
                print("Retrying in 5 seconds...")
                await asyncio.sleep(5)


# Synchronous wrapper functions for Streamlit compatibility
def get_dashboard_data_sync(base_url: str = "http://localhost:8000") -> Optional[Dict[str, Any]]:
    """
    Synchronous wrapper for getting dashboard data.

    Args:
        base_url: Base URL of the API server

    Returns:
        dict: Dashboard data
    """
    client = APIClient(base_url)
    return client.get_dashboard_data()


def post_action_sync(payload: Dict[str, Any], base_url: str = "http://localhost:8000") -> Optional[Dict[str, Any]]:
    """
    Synchronous wrapper for posting actions.

    Args:
        payload: Action payload
        base_url: Base URL of the API server

    Returns:
        dict: Action results
    """
    client = APIClient(base_url)
    return client.post_action(payload)


async def get_logs_async(base_url: str = "http://localhost:8000") -> AsyncGenerator[Dict[str, Any], None]:
    """
    Async generator for WebSocket logs.

    Args:
        base_url: Base URL of the API server

    Yields:
        dict: Log messages
    """
    client = APIClient(base_url)
    async for log in client.listen_to_logs():
        yield log
