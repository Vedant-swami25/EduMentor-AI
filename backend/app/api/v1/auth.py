
from fastapi import APIRouter, Body, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user
from app.db.connection import get_db
from app.db.models.user import User
from app.schemas.auth import (
    ChangePasswordRequest,
    DeleteAccountRequest,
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
from app.services.auth.service import (
    AuthService,
    EmailAlreadyExistsError,
)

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


@router.post("/change-password")
async def change_password(
    data: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    """Change password for an authenticated user and revoke existing refresh tokens."""
    auth_service = AuthService(session)
    try:
        await auth_service.change_password(
            current_user, data.current_password, data.new_password
        )
        return {"success": True, "message": "Password updated successfully."}
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/export")
async def export_account_data(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    """Export the authenticated student's own account and learning summary as JSON."""
    from sqlalchemy import select

    from app.db.models import LearningEvent
    from app.db.models.teaching import TeachingDocument, TeachingLesson
    from app.db.repositories.student_profiles import StudentProfileRepository

    repo = StudentProfileRepository(session)
    profile = await repo.get_by_user_id(current_user.id)
    subjects = await repo.get_enrolled_subjects(current_user.id) if profile else []
    strong = await repo.get_strong_subjects(current_user.id) if profile else []
    weak = await repo.get_weak_subjects(current_user.id) if profile else []
    lessons = (
        await session.execute(
            select(TeachingLesson.topic, TeachingLesson.mode, TeachingLesson.language, TeachingLesson.completed, TeachingLesson.created_at)
            .where(TeachingLesson.user_id == current_user.id)
        )
    ).all()
    docs = (
        await session.execute(
            select(TeachingDocument.title, TeachingDocument.status, TeachingDocument.page_count, TeachingDocument.created_at)
            .where(TeachingDocument.user_id == current_user.id)
        )
    ).all()
    events = (
        await session.execute(
            select(LearningEvent.event_type, LearningEvent.created_at)
            .where(LearningEvent.user_id == current_user.id)
            .limit(200)
        )
    ).all()

    return {
        "account": {
            "name": current_user.name,
            "email": current_user.email,
            "created_at": current_user.created_at.isoformat(),
        },
        "profile": {
            "education_level": profile.education_level.value if profile else None,
            "board": profile.board.value if (profile and profile.board) else None,
            "board_region": profile.board_region if profile else None,
            "subjects": subjects,
            "strong_subjects": strong,
            "weak_subjects": weak,
            "preferred_language": profile.preferred_language if profile else None,
            "theme_preference": profile.theme_preference if profile else None,
        }
        if profile
        else None,
        "lessons": [
            {
                "topic": r.topic,
                "mode": r.mode,
                "language": r.language,
                "completed": bool(r.completed),
                "created_at": r.created_at.isoformat(),
            }
            for r in lessons
        ],
        "documents": [
            {
                "title": r.title,
                "status": r.status,
                "page_count": r.page_count,
                "created_at": r.created_at.isoformat(),
            }
            for r in docs
        ],
        "activity_history": [
            {"event_type": r.event_type, "created_at": r.created_at.isoformat()}
            for r in events
        ],
    }


@router.delete("/account")
async def delete_account(
    data: DeleteAccountRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    """Permanently delete the authenticated user's account after password verification."""
    auth_service = AuthService(session)
    try:
        await auth_service.delete_account(current_user, data.password)
        return {"success": True, "message": "Account deleted."}
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
