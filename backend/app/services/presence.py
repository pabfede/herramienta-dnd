"""
User presence and activity tracking for campaigns.
Tracks who is connected, their activity, and idle status.
Uses Redis for distributed state if available.
"""

import logging
from datetime import datetime, timedelta, UTC
from dataclasses import dataclass, field
from typing import Optional
import json

from app.config import get_settings

logger = logging.getLogger(__name__)

try:
    from redis import Redis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False


@dataclass
class PresenceInfo:
    """Presence info for a connected user."""
    user_id: str
    user_name: str
    color: str
    connected_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    last_activity: datetime = field(default_factory=lambda: datetime.now(UTC))

    def to_dict(self):
        return {
            "user_id": self.user_id,
            "user_name": self.user_name,
            "color": self.color,
            "connected_at": self.connected_at.isoformat(),
            "last_activity": self.last_activity.isoformat(),
            "is_idle": self.is_idle,
        }

    @property
    def is_idle(self) -> bool:
        """Check if user has been inactive for 5 minutes."""
        return (datetime.now(UTC) - self.last_activity) > timedelta(minutes=5)

    @property
    def is_stale(self) -> bool:
        """Check if user connection should be dropped (15 minutes inactive)."""
        return (datetime.now(UTC) - self.last_activity) > timedelta(minutes=15)


class PresenceManager:
    """
    Track user presence per campaign.
    In-memory storage; backed by Redis if available.
    """

    def __init__(self):
        self.presence: dict[str, dict[str, PresenceInfo]] = {}  # {campaign_id: {user_id: PresenceInfo}}
        self.settings = get_settings()
        self.redis: Optional[Redis] = None
        if REDIS_AVAILABLE and self.settings.use_redis:
            try:
                self.redis = Redis.from_url(self.settings.redis_url, decode_responses=True)
                self.redis.ping()
                logger.info("Connected to Redis for presence tracking")
            except Exception as e:
                logger.warning(f"Failed to connect to Redis: {e}")
                self.redis = None

    def join(self, campaign_id: str, user_id: str, user_name: str, color: str = "#3B82F6") -> PresenceInfo:
        """Record user joining a campaign."""
        if campaign_id not in self.presence:
            self.presence[campaign_id] = {}

        info = PresenceInfo(user_id, user_name, color)
        self.presence[campaign_id][user_id] = info

        # Also store in Redis if available
        if self.redis:
            key = f"presence:{campaign_id}:{user_id}"
            self.redis.setex(
                key,
                900,  # 15 min TTL
                json.dumps({
                    "user_name": user_name,
                    "color": color,
                    "connected_at": info.connected_at.isoformat(),
                })
            )

        logger.info(f"User {user_name} joined campaign {campaign_id}")
        return info

    def leave(self, campaign_id: str, user_id: str) -> None:
        """Record user leaving a campaign."""
        if campaign_id in self.presence:
            self.presence[campaign_id].pop(user_id, None)
            if not self.presence[campaign_id]:
                del self.presence[campaign_id]

        if self.redis:
            key = f"presence:{campaign_id}:{user_id}"
            self.redis.delete(key)

        logger.info(f"User {user_id} left campaign {campaign_id}")

    def update_activity(self, campaign_id: str, user_id: str) -> None:
        """Update last activity timestamp for a user."""
        if campaign_id in self.presence and user_id in self.presence[campaign_id]:
            self.presence[campaign_id][user_id].last_activity = datetime.now(UTC)

        if self.redis:
            key = f"presence:{campaign_id}:{user_id}"
            # Refresh TTL
            self.redis.expire(key, 900)

    def get_active_users(self, campaign_id: str) -> list[dict]:
        """Get all active (non-idle) users in a campaign."""
        if campaign_id not in self.presence:
            return []

        return [
            info.to_dict()
            for info in self.presence[campaign_id].values()
            if not info.is_stale
        ]

    def get_idle_users(self, campaign_id: str) -> list[dict]:
        """Get all idle users in a campaign."""
        if campaign_id not in self.presence:
            return []

        return [
            info.to_dict()
            for info in self.presence[campaign_id].values()
            if info.is_idle and not info.is_stale
        ]

    def prune_stale_connections(self, campaign_id: str) -> list[str]:
        """Remove stale connections, return list of removed user IDs."""
        removed = []
        if campaign_id not in self.presence:
            return removed

        stale_users = [
            user_id for user_id, info in self.presence[campaign_id].items()
            if info.is_stale
        ]

        for user_id in stale_users:
            self.leave(campaign_id, user_id)
            removed.append(user_id)

        return removed


presence_manager = PresenceManager()
