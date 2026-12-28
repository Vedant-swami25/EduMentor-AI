from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.logging import get_logger
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_opaque_token,
    hash_opaque_token,
    hash_password,
    verify_password,
    verify_token_type,
)
from app.db.models.user import User
from app.db.repositories.auth_tokens import AuthTokenRepository
from app.db.repositories.learning_events import LearningEventRepository
from app.db.repositories.users import UserRepository
from app.schemas.auth import (
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    RefreshTokenRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
)
from app.services.auth.email import is_email_configured, send_password_reset_email

logger = get_logger("auth")


class EmailAlreadyExistsError(ValueError):
    """Raised when registering an email that already exists."""


class AuthService:
    """Authentication service backed by persistent database tokens."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.user_repo = UserRepository(session)
        self.token_repo = AuthTokenRepository(session)
        self.event_repo = LearningEventRepository(session)

    async def register(self, data: RegisterRequest) -> tuple[User, TokenResponse]:
        normalized_email = data.email.lower().strip()
        existing = await self.user_repo.get_by_email(normalized_email)
        if existing:
            raise EmailAlreadyExistsError("An account with this email already exists")

        user = User(
            email=normalized_email,
            password_hash=hash_password(data.password),
            name=data.name.strip(),
        )
        user = await self.user_repo.create(user)

        await self.event_repo.record(
            user_id=user.id,
            event_type="account_created",
            payload={"email": user.email},
        )
        tokens = await self._issue_tokens(user.id)
        return user, tokens

    async def login(self, data: LoginRequest) -> tuple[User, TokenResponse]:
        normalized_email = data.email.lower().strip()
        user = await self.user_repo.get_by_email(normalized_email)
        if not user or not verify_password(data.password, user.password_hash):
            raise ValueError("Invalid email or password")

        if not user.is_active:
            raise ValueError("Account is deactivated")

        await self.event_repo.record(
            user_id=user.id,
            event_type="user_logged_in",
            payload={},
        )
        tokens = await self._issue_tokens(user.id)
        return user, tokens

    async def logout(self, refresh_token: str | None) -> None:
        """Persistently revoke the supplied refresh token."""
        if not refresh_token:
            return
        try:
            payload = decode_token(refresh_token)
            if verify_token_type(payload, "refresh") and payload.get("jti"):
                jti_hash = hash_opaque_token(str(payload["jti"]))
                await self.token_repo.revoke_refresh_token(jti_hash)
        except ValueError:
            # Invalid/expired token on logout is treated as already logged out
            return

    async def refresh(self, data: RefreshTokenRequest) -> TokenResponse:
        """Validate, rotate, and reissue JWT tokens using DB revocation state."""
        payload = decode_token(data.refresh_token)
        if not verify_token_type(payload, "refresh"):
            raise ValueError("Invalid token type")

        user_id_str = payload.get("sub")
        jti = payload.get("jti")
        if not user_id_str or not jti:
            raise ValueError("Invalid refresh token payload")

        jti_hash = hash_opaque_token(str(jti))
        stored = await self.token_repo.get_refresh_token(jti_hash)
        if stored is None:
            raise ValueError("Refresh token not recognized")
        if stored.revoked_at is not None:
            raise ValueError("Refresh token has been revoked")

        expires_at = stored.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at <= datetime.now(timezone.utc):
            raise ValueError("Refresh token has expired")

        user = await self.user_repo.get_by_id(UUID(user_id_str))
        if not user or not user.is_active:
            raise ValueError("User not found or inactive")

        # Rotate token: revoke old token and issue new pair
        await self.token_repo.revoke_refresh_token(jti_hash)
        return await self._issue_tokens(user.id)

    async def get_profile(self, user_id: UUID) -> User | None:
        return await self.user_repo.get_by_id(user_id)

    async def forgot_password(self, data: ForgotPasswordRequest) -> ForgotPasswordResponse:
        """Generate and persistently store a hashed single-use password reset token.

        Email delivery is not configured in Phase 1. In development/test mode, we
        return the token explicitly marked as `dev_only_no_email_sent`. We never
        pretend an email was delivered.
        """
        normalized_email = data.email.lower().strip()
        user = await self.user_repo.get_by_email(normalized_email)
        base_message = (
            "If an account exists for that email, a password reset token has been created. "
            "Email delivery is not configured in this environment."
        )
        delivery_mode = "dev_only_no_email_sent" if settings.is_development else "not_configured"

        if not user or not user.is_active:
            return ForgotPasswordResponse(
                message=base_message,
                delivery_mode=delivery_mode,
                reset_token=None,
            )

        raw_token = generate_opaque_token(32)
        token_hash = hash_opaque_token(raw_token)
        expires_at = datetime.now(timezone.utc) + timedelta(
            minutes=settings.RESET_TOKEN_EXPIRE_MINUTES
        )
        await self.token_repo.create_password_reset_token(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=expires_at,
        )

        sent = False
        if is_email_configured():
            sent = await send_password_reset_email(user.email, raw_token)
            delivery_mode = "email_sent" if sent else "email_failed"

        # Log event without ever logging the raw token in structured logs
        logger.info("password_reset_token_created", user_id=str(user.id), mode=delivery_mode)
        await self.event_repo.record(
            user_id=user.id,
            event_type="password_reset_requested",
            payload={"delivery_mode": delivery_mode},
        )

        return ForgotPasswordResponse(
            message=(
                "If an account exists for that email, we've sent password reset instructions."
                if sent
                else base_message
            ),
            delivery_mode=delivery_mode,
            reset_token=(raw_token if (settings.is_development and not sent) else None),
        )

    async def reset_password(self, data: ResetPasswordRequest) -> bool:
        """Verify hashed single-use reset token, update password, and revoke sessions."""
        token_hash = hash_opaque_token(data.token.strip())
        record = await self.token_repo.get_password_reset_token(token_hash)

        if record is None:
            raise ValueError("Invalid or expired reset token")
        if record.used_at is not None:
            raise ValueError("Reset token has already been used")

        expires_at = record.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at <= datetime.now(timezone.utc):
            raise ValueError("Reset token has expired")

        user = await self.user_repo.get_by_id(record.user_id)
        if not user or not user.is_active:
            raise ValueError("User not found or inactive")

        user.password_hash = hash_password(data.password)
        await self.user_repo.update(user)
        await self.token_repo.mark_reset_token_used(record.id)
        await self.token_repo.revoke_all_user_refresh_tokens(user.id)
        await self.event_repo.record(
            user_id=user.id,
            event_type="password_reset_completed",
            payload={},
        )
        return True

    async def change_password(
        self, user: User, current_password: str, new_password: str
    ) -> None:
        if not verify_password(current_password, user.password_hash):
            raise ValueError("Current password is incorrect.")
        if current_password == new_password:
            raise ValueError("New password must be different from your current password.")
        user.password_hash = hash_password(new_password)
        await self.user_repo.update(user)
        await self.token_repo.revoke_all_user_refresh_tokens(user.id)
        await self.event_repo.record(
            user_id=user.id,
            event_type="password_changed",
            payload={},
        )

    async def delete_account(self, user: User, password: str) -> None:
        if not verify_password(password, user.password_hash):
            raise ValueError("Password is incorrect.")
        await self.token_repo.revoke_all_user_refresh_tokens(user.id)
        await self.session.delete(user)
        await self.session.flush()

    async def _issue_tokens(self, user_id: UUID) -> TokenResponse:
        access_token = create_access_token(subject=str(user_id))
        refresh_token, jti, expires_at = create_refresh_token(subject=str(user_id))

        await self.token_repo.create_refresh_token(
            user_id=user_id,
            jti_hash=hash_opaque_token(jti),
            expires_at=expires_at,
        )

        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        )
