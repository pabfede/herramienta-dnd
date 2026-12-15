"""
Redis Pub/Sub integration for multi-server campaign synchronization.
Allows multiple servers to broadcast and receive sync changes.
Optional: Install with `pip install redis` to enable Redis features.
"""

import json
import logging
from typing import Callable, Optional

logger = logging.getLogger(__name__)

try:
    from redis import Redis
    from redis.exceptions import ConnectionError

    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False
    logger.warning("Redis not installed; multi-server sync disabled. Install with: pip install redis")

    class Redis:  # type: ignore
        pass

    class ConnectionError(Exception):  # type: ignore
        pass


class RedisSyncManager:
    """
    Pub/Sub manager for multi-server sync.
    - Each server subscribes to campaigns/{id}:changes
    - On mutation, server publishes to Redis
    - All subscribed servers relay to their connected clients
    """

    def __init__(self, redis_url: str = "redis://localhost:6379"):
        self.redis_url = redis_url
        self.redis: Optional[Redis] = None
        self.pubsub = None
        self.change_callbacks: list[Callable] = []
        self.connected = False

    async def connect(self) -> bool:
        """Establish Redis connection."""
        try:
            self.redis = Redis.from_url(self.redis_url, decode_responses=True)
            self.redis.ping()
            self.connected = True
            logger.info(f"Connected to Redis: {self.redis_url}")
            return True
        except ConnectionError as e:
            logger.error(f"Failed to connect to Redis: {e}")
            self.connected = False
            return False

    async def subscribe_to_campaign(self, campaign_id: str) -> None:
        """Subscribe to changes for a specific campaign."""
        if not self.redis or not self.connected:
            logger.warning("Redis not connected; cannot subscribe")
            return

        channel = f"campaigns/{campaign_id}:changes"
        self.pubsub = self.redis.pubsub()
        self.pubsub.subscribe(channel)
        logger.info(f"Subscribed to channel: {channel}")

    def publish_change(
        self, campaign_id: str, entity_id: str, entity_type: str, action: str, version: int
    ) -> bool:
        """Publish a sync change to Redis."""
        if not self.redis or not self.connected:
            logger.warning("Redis not connected; cannot publish")
            return False

        channel = f"campaigns/{campaign_id}:changes"
        message = {
            "entity_id": entity_id,
            "entity_type": entity_type,
            "action": action,
            "version": version,
        }

        try:
            self.redis.publish(channel, json.dumps(message))
            logger.debug(f"Published to {channel}: {entity_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to publish to Redis: {e}")
            return False

    def on_change(self, callback: Callable) -> None:
        """Register callback for sync changes."""
        self.change_callbacks.append(callback)

    def get_messages(self) -> list[dict]:
        """Get pending messages from subscription."""
        if not self.pubsub:
            return []

        messages = []
        try:
            while True:
                msg = self.pubsub.get_message()
                if msg is None:
                    break
                if msg["type"] == "message":
                    try:
                        data = json.loads(msg["data"])
                        messages.append(data)
                    except json.JSONDecodeError:
                        logger.error(f"Failed to parse message: {msg['data']}")
        except Exception as e:
            logger.error(f"Error reading messages: {e}")

        return messages

    async def close(self) -> None:
        """Close Redis connection."""
        if self.pubsub:
            self.pubsub.close()
        if self.redis:
            await self.redis.aclose()
        self.connected = False
        logger.info("Redis connection closed")


# Global instance (lazy-initialized)
_redis_sync_manager: Optional[RedisSyncManager] = None


def get_redis_sync_manager(redis_url: str = "redis://localhost:6379") -> RedisSyncManager:
    """Get or create global Redis sync manager."""
    global _redis_sync_manager
    if _redis_sync_manager is None:
        _redis_sync_manager = RedisSyncManager(redis_url)
    return _redis_sync_manager
