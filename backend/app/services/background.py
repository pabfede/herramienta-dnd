"""
Background tasks for sync broadcasting and pruning.
Runs periodically to broadcast changes to WebSocket clients and clean old SyncLog entries.
"""

import asyncio
import logging
from datetime import UTC, datetime, timedelta
from typing import Dict

from sqlalchemy.orm import sessionmaker

from app.db import engine_for, list_campaign_ids
from app.services.multiplayer import multiplayer_manager
from app.services import sync_service

logger = logging.getLogger(__name__)

# Track last broadcast timestamp per campaign to avoid re-broadcasting
_last_broadcast_per_campaign: Dict[str, datetime] = {}

# Interval for checking new changes (seconds)
BROADCAST_CHECK_INTERVAL = 1
PRUNING_CHECK_INTERVAL = 3600  # Once per hour


async def broadcast_sync_changes() -> None:
    """
    Background task: periodically check for new SyncLog entries and broadcast to WebSocket clients.
    Runs continuously at BROADCAST_CHECK_INTERVAL seconds.
    """
    while True:
        try:
            await asyncio.sleep(BROADCAST_CHECK_INTERVAL)

            # Get all active campaigns
            for campaign_id in list_campaign_ids():
                # Get last broadcast time for this campaign, default to 5 seconds ago if not set
                # This ensures we catch all changes even on first run
                now = datetime.now(UTC)
                last_broadcast = _last_broadcast_per_campaign.get(campaign_id, now - timedelta(seconds=5))

                try:
                    # Connect to campaign DB and get new changes
                    session = sessionmaker(bind=engine_for(campaign_id))()
                    try:
                        changes = sync_service.get_changed_entities(session, last_broadcast)

                        # Broadcast each change
                        for entity_type, entities in changes.items():
                            for entity in entities:
                                await multiplayer_manager.broadcast_sync_change(
                                    campaign_id=campaign_id,
                                    entity_id=entity.get("id"),
                                    entity_type=entity_type,
                                    action=entity.get("action", "update"),
                                    version=entity.get("version"),
                                )

                        # Update last broadcast time
                        _last_broadcast_per_campaign[campaign_id] = now
                    finally:
                        session.close()
                except Exception as e:
                    logger.error(f"Error broadcasting changes for campaign {campaign_id}: {e}")
        except Exception as e:
            logger.error(f"Error in broadcast_sync_changes: {e}")


async def prune_sync_logs() -> None:
    """
    Background task: periodically delete old SyncLog entries.
    Runs once per hour.
    """
    while True:
        try:
            await asyncio.sleep(PRUNING_CHECK_INTERVAL)

            # Prune old entries from all campaigns
            for campaign_id in list_campaign_ids():
                try:
                    session = sessionmaker(bind=engine_for(campaign_id))()
                    try:
                        deleted_count = sync_service.prune_sync_log(session, datetime.now(UTC), keep_days=30)
                        if deleted_count > 0:
                            logger.info(f"Pruned {deleted_count} old SyncLog entries from campaign {campaign_id}")
                    finally:
                        session.close()
                except Exception as e:
                    logger.error(f"Error pruning SyncLog for campaign {campaign_id}: {e}")
        except Exception as e:
            logger.error(f"Error in prune_sync_logs: {e}")
