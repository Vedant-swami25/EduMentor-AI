
from fastapi import APIRouter, Body, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user
from app.db.connection import get_db
from app.db.models.user import User
from app.schemas.auth import (
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    LogoutRequest,
    RefreshTokenRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserResponse,
)
from app.services.auth.service import AuthService, EmailAlreadyExistsError

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(
    data: RegisterRequest,
    session: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Register a new student account."""
    auth_service = AuthService(session)
    try:
        _, tokens = await auth_service.register(data)
        return tokens
    except EmailAlreadyExistsError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/login", response_model=TokenResponse)
async def login(
    data: LoginRequest,
    session: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Authenticate a student and issue JWT tokens."""
    auth_service = AuthService(session)
    try:
        _, tokens = await auth_service.login(data)
        return tokens
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc


@router.post("/logout")
async def logout(
    data: LogoutRequest | None = Body(default=None),
    session: AsyncSession = Depends(get_db),
) -> dict:
    """Log out and persistently revoke the refresh token if provided."""
    auth_service = AuthService(session)
    refresh_token = data.refresh_token if data else None
    await auth_service.logout(refresh_token)
    return {"success": True, "message": "Logged out successfully"}


@router.post("/refresh", response_model=TokenResponse)
async def refresh(
    data: RefreshTokenRequest,
    session: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Rotate refresh token and issue a new token pair."""
    auth_service = AuthService(session)
    try:
        return await auth_service.refresh(data)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc


@router.get("/profile", response_model=UserResponse)
async def get_profile(
    current_user: User = Depends(get_current_user),
) -> UserResponse:
    """Return the authenticated user's account profile."""
    return UserResponse.model_validate(current_user)


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
async def forgot_password(
    data: ForgotPasswordRequest,
    session: AsyncSession = Depends(get_db),
) -> ForgotPasswordResponse:
    """Request a password reset token.

    NOTE: Real email delivery is not configured in Phase 1. In development/test
    environments the response explicitly sets `delivery_mode="dev_only_no_email_sent"`.
    """
    auth_service = AuthService(session)
    return await auth_service.forgot_password(data)


@router.post("/reset-password")
async def reset_password(
    data: ResetPasswordRequest,
    session: AsyncSession = Depends(get_db),
) -> dict:
    """Reset password using a valid single-use reset token."""
    auth_service = AuthService(session)
    try:
        await auth_service.reset_password(data)
        return {"success": True, "message": "Password reset successfully"}
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
