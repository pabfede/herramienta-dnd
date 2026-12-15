"""Permission enforcement middleware."""

from typing import Optional
from fastapi import Request, HTTPException, status


class PermissionDeniedError(HTTPException):
    """User does not have permission to perform this action."""

    def __init__(self, action: str = "perform", resource: str = "resource"):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Permission denied: cannot {action} {resource}",
        )


def require_permission(action: str):
    """Decorator to enforce permission checks on endpoints.

    Usage:
        @require_permission("delete")
        def delete_entity(campaign_id: str, entity_id: str, user_id: str, ...): ...
    """
    def decorator(func):
        async def wrapper(*args, **kwargs):
            # This is a skeleton; actual enforcement happens in route handlers
            # via has_permission() calls, not middleware
            return await func(*args, **kwargs) if hasattr(func, '__call__') else func(*args, **kwargs)
        return wrapper
    return decorator


def get_user_from_request(request: Request) -> Optional[str]:
    """Extract user_id from request headers or query params.

    Expects: X-User-ID header or ?user_id query param
    """
    user_id = request.headers.get("X-User-ID")
    if not user_id and request.query_params:
        user_id = request.query_params.get("user_id")
    return user_id
