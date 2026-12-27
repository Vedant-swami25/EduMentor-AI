from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.user import PasswordResetToken, RefreshToken


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AuthTokenRepository:
    """Persistent repository for refresh and password reset tokens."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # Refresh tokens
    async def create_refresh_token(
        self, user_id: UUID, jti_hash: str, expires_at: datetime
    ) -> RefreshToken:
        record = RefreshToken(
            user_id=user_id,
            jti_hash=jti_hash,
            expires_at=expires_at,
        )
        self.session.add(record)
        await self.session.flush()
        return record

    async def get_refresh_token(self, jti_hash: str) -> RefreshToken | None:
        result = await self.session.execute(
            select(RefreshToken).where(RefreshToken.jti_hash == jti_hash)
        )
        return result.scalar_one_or_none()

    async def revoke_refresh_token(self, jti_hash: str) -> None:
        await self.session.execute(
            update(RefreshToken)
            .where(RefreshToken.jti_hash == jti_hash, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=_utcnow())
        )
        await self.session.flush()

    async def revoke_all_user_refresh_tokens(self, user_id: UUID) -> None:
        await self.session.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=_utcnow())
        )
        await self.session.flush()

    # Password reset tokens
    async def create_password_reset_token(
        self, user_id: UUID, token_hash: str, expires_at: datetime
    ) -> PasswordResetToken:
        # Invalidate prior unused reset tokens for the same user
        await self.session.execute(
            update(PasswordResetToken)
            .where(
                PasswordResetToken.user_id == user_id,
                PasswordResetToken.used_at.is_(None),
            )
            .values(used_at=_utcnow())
        )
        record = PasswordResetToken(
            user_id=user_id,
            token_hash=token_hash,
            expires_at=expires_at,
        )
        self.session.add(record)
        await self.session.flush()
        return record

    async def get_password_reset_token(self, token_hash: str) -> PasswordResetToken | None:
        result = await self.session.execute(
            select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)
        )
        return result.scalar_one_or_none()

    async def mark_reset_token_used(self, token_id: UUID) -> None:
        await self.session.execute(
            update(PasswordResetToken)
            .where(PasswordResetToken.id == token_id)
            .values(used_at=_utcnow())
        )
        await self.session.flush()
