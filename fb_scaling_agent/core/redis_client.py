"""Redis client for caching and pub/sub."""
import redis
import json
from typing import Optional, Any
from .config import settings
from .models import AdSetState


class RedisClient:
    """Redis client wrapper for caching and pub/sub operations."""

    def __init__(self):
        """Initialize Redis connection."""
        self.client = redis.Redis(
            host=settings.redis_host,
            port=settings.redis_port,
            db=settings.redis_db,
            password=settings.redis_password,
            decode_responses=True
        )
        self.pubsub = self.client.pubsub()

    def get_adset_state(self, adset_id: str) -> Optional[AdSetState]:
        """Retrieve AdSet state from cache."""
        try:
            data = self.client.get(f"adset:{adset_id}")
            if data:
                return AdSetState.model_validate_json(data)
            return None
        except Exception as e:
            print(f"Error getting adset state: {e}")
            return None

    def set_adset_state(self, adset_id: str, state: AdSetState, ttl: int = 3600) -> bool:
        """Store AdSet state in cache."""
        try:
            self.client.setex(
                f"adset:{adset_id}",
                ttl,
                state.model_dump_json()
            )
            return True
        except Exception as e:
            print(f"Error setting adset state: {e}")
            return False

    def get_all_adset_ids(self) -> list[str]:
        """Get all cached adset IDs."""
        try:
            keys = self.client.keys("adset:*")
            return [key.replace("adset:", "") for key in keys]
        except Exception as e:
            print(f"Error getting adset IDs: {e}")
            return []

    def publish_log(self, channel: str, message: dict) -> bool:
        """Publish a log message to a channel."""
        try:
            self.client.publish(channel, json.dumps(message))
            return True
        except Exception as e:
            print(f"Error publishing log: {e}")
            return False

    def subscribe_to_logs(self, channel: str):
        """Subscribe to a log channel."""
        self.pubsub.subscribe(channel)
        return self.pubsub

    def close(self):
        """Close Redis connections."""
        self.pubsub.close()
        self.client.close()
