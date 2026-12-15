"""Entity-level access control middleware: filters and redacts responses."""

import json
from collections.abc import Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.middleware.permissions import get_user_from_request
from app.services import entity_access, permission_service


class EntityAccessMiddleware(BaseHTTPMiddleware):
    """Middleware that redacts sensitive fields in API responses based on user role.

    shortcut: only redacts list/detail responses, not nested objects in complex payloads.
    When needed, upgrade to recursive redaction or handle in routers directly.
    """

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        response = await call_next(request)

        # Only process successful JSON responses
        if response.status_code >= 400:
            return response

        content_type = response.headers.get("content-type", "")
        if "application/json" not in content_type:
            return response

        # Extract user info from request
        user_id = get_user_from_request(request)
        if not user_id:
            return response

        # Try to extract campaign_id from path
        path_parts = request.url.path.split("/")
        campaign_id = None
        try:
            if "/campaigns/" in request.url.path:
                idx = path_parts.index("campaigns")
                campaign_id = path_parts[idx + 1] if idx + 1 < len(path_parts) else None
        except (ValueError, IndexError):
            pass

        if not campaign_id:
            return response

        # Get user role
        user_role = permission_service.get_role(campaign_id, user_id)
        if not user_role:
            return response

        # Read and redact response body
        body = b""
        async for chunk in response.body_iterator:
            body += chunk

        try:
            data = json.loads(body)

            # Redact entity responses (list or single entity)
            entity_type = self._extract_entity_type(request.url.path)
            if entity_type and isinstance(data, dict) and "id" in data:
                # Single entity response
                data = entity_access.redact_entity_fields(data, entity_type, user_role)
            elif entity_type and isinstance(data, list) and len(data) > 0 and isinstance(data[0], dict):
                # List response
                data = [
                    entity_access.redact_entity_fields(e, entity_type, user_role)
                    for e in data
                    if isinstance(e, dict) and "id" in e
                ]

            body = json.dumps(data).encode()
        except (json.JSONDecodeError, KeyError, TypeError):
            # If we can't parse or modify, return original
            pass

        return Response(
            content=body,
            status_code=response.status_code,
            headers=dict(response.headers),
            media_type=response.media_type,
        )

    @staticmethod
    def _extract_entity_type(path: str) -> str | None:
        """Extract entity type from request path: /npcs, /locations, /sessions."""
        if "/npcs" in path:
            return "npc"
        elif "/locations" in path:
            return "location"
        elif "/sessions" in path:
            return "session"
        elif "/encounters" in path:
            return "encounter"
        elif "/factions" in path:
            return "faction"
        return None
