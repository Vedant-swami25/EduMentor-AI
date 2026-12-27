import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from jose import ExpiredSignatureError, JWTError, jwt
from passlib.context import CryptContext

from app.core.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def _get_jwt_secret() -> str:
    """Return configured JWT secret or raise explicit configuration error."""
    if not settings.JWT_SECRET or len(settings.JWT_SECRET) < 16:
        raise RuntimeError(
            "JWT_SECRET is not properly configured. Set a strong JWT_SECRET (>=32 chars) in .env."
        )
    return settings.JWT_SECRET


def hash_password(password: str) -> str:
    """Hash a password using bcrypt."""
    return str(pwd_context.hash(password))


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain password against a bcrypt hash."""
    return bool(pwd_context.verify(plain_password, hashed_password))


def generate_opaque_token(nbytes: int = 32) -> str:
    """Generate a cryptographically secure random URL-safe token."""
    return secrets.token_urlsafe(nbytes)


def hash_opaque_token(token: str) -> str:
    """Return SHA-256 hex digest of an opaque token for safe DB storage."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_access_token(
    subject: str,
    expires_delta: timedelta | None = None,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    """Create a JWT access token."""
    now = datetime.now(timezone.utc)
    expire = now + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))

    to_encode: dict[str, Any] = {
        "sub": subject,
        "iat": int(now.timestamp()),
        "exp": expire,
        "jti": secrets.token_hex(16),
        "type": "access",
    }
    if extra_claims:
        to_encode.update(extra_claims)

    return str(jwt.encode(to_encode, _get_jwt_secret(), algorithm=settings.JWT_ALGORITHM))


def create_refresh_token(subject: str, jti: str | None = None) -> tuple[str, str, datetime]:
    """Create a JWT refresh token and return (token, jti, expires_at)."""
    now = datetime.now(timezone.utc)
    expire = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    token_jti = jti or secrets.token_hex(16)

    to_encode: dict[str, Any] = {
        "sub": subject,
        "iat": int(now.timestamp()),
        "exp": expire,
        "jti": token_jti,
        "type": "refresh",
    }
    encoded = str(jwt.encode(to_encode, _get_jwt_secret(), algorithm=settings.JWT_ALGORITHM))
    return encoded, token_jti, expire


def decode_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT token."""
    try:
        decoded: dict[str, Any] = jwt.decode(
            token,
            _get_jwt_secret(),
            algorithms=[settings.JWT_ALGORITHM],
        )
        return decoded
    except ExpiredSignatureError as exc:
        raise ValueError("Token has expired") from exc
    except JWTError as exc:
        raise ValueError(f"Invalid token: {exc}") from exc


def verify_token_type(payload: dict[str, Any], expected_type: str) -> bool:
    """Verify the token type matches expected type."""
    return payload.get("type") == expected_type
