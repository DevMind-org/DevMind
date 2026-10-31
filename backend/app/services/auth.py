"""Password and access-token helpers."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import bcrypt
import jwt
from jwt.exceptions import InvalidTokenError

from backend.app.config import Settings

JWT_ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    """Hash a password with bcrypt before storing it."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a password against its bcrypt hash."""
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("ascii"))
    except (ValueError, TypeError):
        return False


def create_access_token(user_id: UUID, settings: Settings) -> str:
    """Create a signed access token for a registered user."""
    secret = settings.jwt_secret.get_secret_value()
    if len(secret) < 32:
        raise ValueError("JWT_SECRET must contain at least 32 characters")

    now = datetime.now(UTC)
    return jwt.encode(
        {
            "sub": str(user_id),
            "iat": now,
            "exp": now + timedelta(minutes=settings.jwt_expire_minutes),
            "type": "access",
        },
        secret,
        algorithm=JWT_ALGORITHM,
    )


def decode_access_token(token: str, settings: Settings) -> UUID:
    """Verify an access token and return its user identifier."""
    secret = settings.jwt_secret.get_secret_value()
    if len(secret) < 32:
        raise InvalidTokenError("JWT signing key is not configured")

    payload = jwt.decode(token, secret, algorithms=[JWT_ALGORITHM])
    if payload.get("type") != "access":
        raise InvalidTokenError("Invalid token type")

    try:
        return UUID(payload["sub"])
    except (KeyError, TypeError, ValueError) as error:
        raise InvalidTokenError("Invalid token subject") from error
