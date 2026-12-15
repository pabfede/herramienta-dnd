import asyncio
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.errors import register_exception_handlers
from app.middleware.entity_auth import EntityAccessMiddleware
from app.routers import campaigns, encounters, factions, links, locations, npcs, sessions, multiplayer, permissions
from app.services.background import broadcast_sync_changes, prune_sync_logs

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    app = FastAPI(title="Herramienta DnD", version="0.1.0")

    settings = get_settings()

    # Entity-level access control: redacts sensitive fields per role
    app.add_middleware(EntityAccessMiddleware)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)

    app.include_router(campaigns.router)
    app.include_router(npcs.router)
    app.include_router(locations.router)
    app.include_router(factions.router)
    app.include_router(encounters.router)
    app.include_router(sessions.router)
    app.include_router(links.router)
    app.include_router(multiplayer.router)
    app.include_router(permissions.router)

    @app.on_event("startup")
    async def startup_background_tasks():
        """Start background tasks for sync broadcasting and pruning."""
        logger.info("Starting background tasks: sync broadcasting and pruning")
        # Create background tasks but don't await them (they run indefinitely)
        asyncio.create_task(broadcast_sync_changes())
        asyncio.create_task(prune_sync_logs())

    return app


app = create_app()
