"""
JWT authentication for WebSocket connections.
Tokens passed in ?token=<jwt> query parameter on WebSocket connection.
"""

import jwt
import logging
from datetime import datetime, timedelta, UTC
from typing import Optional

from app.config import get_settings

logger = logging.getLogger(__name__)

settings = get_settings()


def create_token(user_id: str, user_name: str, expires_in_hours: Optional[int] = None) -> str:
    """Create a JWT token for WebSocket auth."""
    if expires_in_hours is None:
        expires_in_hours = settings.jwt_expiry_hours

    payload = {
        "sub": user_id,
        "name": user_name,
        "exp": datetime.now(UTC) + timedelta(hours=expires_in_hours),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def verify_token(token: str) -> Optional[dict]:
    """Verify and decode a JWT token."""
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        return payload
    except jwt.ExpiredSignatureError:
        logger.warning("Token expired")
        return None
    except jwt.InvalidTokenError as e:
        logger.warning(f"Invalid token: {e}")
        return None


def extract_token_from_query(query_string: str) -> Optional[str]:
    """Extract token from WebSocket query string (?token=xyz&other=value)."""
    for param in query_string.split("&"):
        if "=" in param:
            key, value = param.split("=", 1)
            if key == "token":
                return value
    return None
