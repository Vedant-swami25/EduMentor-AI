from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user
from app.db.connection import get_db
from app.db.models.enums import BoardType, EducationLevel
from app.db.models.student_profile import StudentProfile
from app.db.models.user import User
from app.db.repositories.learning_events import LearningEventRepository
from app.db.repositories.student_profiles import StudentProfileRepository
from app.db.repositories.users import UserRepository
from app.schemas.curriculum import SubjectResponse
from app.schemas.student import (
    ActivityEventResponse,
    OnboardingStatusResponse,
    StudentDashboardResponse,
    StudentProfileCreate,
    StudentProfileResponse,
    StudentProfileUpdate,
)
from app.services.curriculum.service import CurriculumService

router = APIRouter(prefix="/students", tags=["students"])


async def _build_profile_response(
    session: AsyncSession, profile: StudentProfile
) -> StudentProfileResponse:
    repo = StudentProfileRepository(session)
    curriculum_svc = CurriculumService(session)

    enrolled_codes = await repo.get_enrolled_subjects(profile.user_id)
    strong_codes = await repo.get_strong_subjects(profile.user_id)
    weak_codes = await repo.get_weak_subjects(profile.user_id)
    prefs = await repo.get_preferences(profile.user_id)
    subject_rows = await curriculum_svc.get_subjects_by_codes(enrolled_codes)

    return StudentProfileResponse(
        user_id=profile.user_id,
        education_level=profile.education_level,
        board=profile.board,
        board_region=profile.board_region,
        subjects=enrolled_codes,
        subject_details=[SubjectResponse.model_validate(s) for s in subject_rows],
        strong_subjects=strong_codes,
        weak_subjects=weak_codes,
        learning_objectives=list(prefs.learning_objectives) if prefs else [],
        preferred_language=prefs.preferred_language if prefs else profile.preferred_language,
        teaching_style=list(prefs.teaching_style) if prefs else [],
        available_learning_time=prefs.available_learning_time if prefs else "30_minutes",
        custom_learning_time=prefs.custom_learning_time if prefs else None,
        desired_depth=prefs.desired_depth if prefs else "standard",
        existing_knowledge=prefs.existing_knowledge if prefs else "beginner",
        additional_context=prefs.additional_context if prefs else None,
        onboarding_completed=profile.onboarding_completed,
        theme_preference=profile.theme_preference,
        created_at=profile.created_at,
        updated_at=profile.updated_at,
    )


@router.post("/profile", response_model=StudentProfileResponse, status_code=status.HTTP_201_CREATED)
async def create_profile(
    data: StudentProfileCreate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> StudentProfileResponse:
    """Create the student's onboarding profile and persist subjects/preferences."""
    user_id: UUID = current_user.id
    repo = StudentProfileRepository(session)
    curriculum_svc = CurriculumService(session)
    event_repo = LearningEventRepository(session)

    existing = await repo.get_by_user_id(user_id)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Profile already exists. Use PATCH /api/v1/students/profile to update.",
        )

    # Validate state code against configured curriculum states when State Board selected
    if data.board == BoardType.STATE_BOARD and data.board_region:
        state_obj = await curriculum_svc.validate_state(data.board_region)
        if state_obj is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Unknown state code: {data.board_region}",
            )

    # Validate enrolled subject codes exist in the centralized curriculum
    if data.education_level != EducationLevel.OTHERS and data.subjects:
        valid_subjects = await curriculum_svc.get_subjects_by_codes(data.subjects)
        valid_codes = {s.code for s in valid_subjects}
        unknown_codes = [c for c in data.subjects if c not in valid_codes]
        if unknown_codes:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Unknown subject code(s): {', '.join(unknown_codes)}",
            )

    profile = StudentProfile(
        user_id=user_id,
        education_level=data.education_level,
        board=None if data.education_level == EducationLevel.OTHERS else data.board,
        board_region=(
            data.board_region
            if data.education_level != EducationLevel.OTHERS
            and data.board == BoardType.STATE_BOARD
            else None
        ),
        preferred_language=data.preferred_language,
        theme_preference=data.theme_preference,
        onboarding_completed=True,
    )
    profile = await repo.create(profile)

    if data.education_level != EducationLevel.OTHERS:
        await repo.set_enrolled_subjects(user_id, data.subjects)
        await repo.set_strong_subjects(user_id, data.strong_subjects)
        await repo.set_weak_subjects(user_id, data.weak_subjects)

    await repo.upsert_preferences(
        user_id=user_id,
        preferred_language=data.preferred_language,
        theme_preference=data.theme_preference,
        learning_objectives=data.learning_objectives,
        teaching_style=data.teaching_style,
        available_learning_time=data.available_learning_time,
        custom_learning_time=data.custom_learning_time,
        desired_depth=data.desired_depth,
        existing_knowledge=data.existing_knowledge,
        additional_context=data.additional_context,
    )

    await event_repo.record(
        user_id=user_id,
        event_type="onboarding_completed",
        payload={
            "education_level": data.education_level.value,
            "board": profile.board.value if profile.board else None,
            "board_region": profile.board_region,
            "subject_count": len(data.subjects),
        },
    )

    return await _build_profile_response(session, profile)


@router.get("/profile", response_model=StudentProfileResponse)
async def get_profile(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> StudentProfileResponse:
    """Get the authenticated student's profile."""
    repo = StudentProfileRepository(session)
    profile = await repo.get_by_user_id(current_user.id)
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student profile not found. Complete onboarding first.",
        )
    return await _build_profile_response(session, profile)


@router.patch("/profile", response_model=StudentProfileResponse)
async def update_profile(
    data: StudentProfileUpdate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> StudentProfileResponse:
    """Update student account name, curriculum profile, preferences, and strong/weak subjects."""
    repo = StudentProfileRepository(session)
    curriculum_svc = CurriculumService(session)
    event_repo = LearningEventRepository(session)
    profile = await repo.get_by_user_id(current_user.id)
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student profile not found. Complete onboarding first.",
        )

    if data.name is not None:
        cleaned_name = data.name.strip()
        if not cleaned_name:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Name cannot be empty.",
            )
        current_user.name = cleaned_name
        await UserRepository(session).update(current_user)

    next_level = data.education_level if data.education_level is not None else profile.education_level
    next_board = data.board if data.board is not None else profile.board
    next_region = data.board_region if data.board_region is not None else profile.board_region

    if next_level == EducationLevel.OTHERS:
        profile.education_level = next_level
        profile.board = None
        profile.board_region = None
    else:
        if next_board is None or next_board == BoardType.OTHER:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Please select a valid board: CBSE, ICSE, or State Board.",
            )
        if next_board == BoardType.STATE_BOARD:
            if not (next_region and next_region.strip()):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Please select a state when State Board is chosen.",
                )
            state_obj = await curriculum_svc.validate_state(next_region)
            if state_obj is None:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"Unknown state code: {next_region}",
                )
        else:
            next_region = None
        profile.education_level = next_level
        profile.board = next_board
        profile.board_region = next_region

    if data.preferred_language is not None:
        profile.preferred_language = data.preferred_language
    if data.theme_preference is not None:
        profile.theme_preference = data.theme_preference
    profile = await repo.update(profile)

    if data.subjects is not None:
        if next_level == EducationLevel.OTHERS:
            await repo.set_enrolled_subjects(current_user.id, [])
            await repo.set_strong_subjects(current_user.id, [])
            await repo.set_weak_subjects(current_user.id, [])
        else:
            dedup_subjects = list(dict.fromkeys(data.subjects))
            if dedup_subjects:
                valid_subjects = await curriculum_svc.get_subjects_by_codes(dedup_subjects)
                valid_codes = {s.code for s in valid_subjects}
                unknown = [c for c in dedup_subjects if c not in valid_codes]
                if unknown:
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail=f"Unknown subject code(s): {', '.join(unknown)}",
                    )
            await repo.set_enrolled_subjects(current_user.id, dedup_subjects)

    # Validate strong/weak subject updates against enrolled subjects & mutual exclusivity
    if next_level != EducationLevel.OTHERS and (
        data.subjects is not None
        or data.strong_subjects is not None
        or data.weak_subjects is not None
    ):
        enrolled = set(await repo.get_enrolled_subjects(current_user.id))
        cur_strong = await repo.get_strong_subjects(current_user.id)
        cur_weak = await repo.get_weak_subjects(current_user.id)
        new_strong = (
            list(dict.fromkeys(data.strong_subjects))
            if data.strong_subjects is not None
            else [s for s in cur_strong if s in enrolled]
        )
        new_weak = (
            list(dict.fromkeys(data.weak_subjects))
            if data.weak_subjects is not None
            else [s for s in cur_weak if s in enrolled]
        )
        overlap = set(new_strong) & set(new_weak)
        if overlap:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Subjects cannot be both strong and weak: {', '.join(sorted(overlap))}",
            )
        if enrolled:
            invalid = (set(new_strong) | set(new_weak)) - enrolled
            if invalid:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"Subjects must be among enrolled subjects: {', '.join(sorted(invalid))}",
                )
        elif new_strong or new_weak:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Select subjects before marking strong or weak subjects.",
            )
        await repo.set_strong_subjects(current_user.id, new_strong)
        await repo.set_weak_subjects(current_user.id, new_weak)

    pref_updates = {}
    for field in (
        "preferred_language",
        "theme_preference",
        "learning_objectives",
        "teaching_style",
        "available_learning_time",
        "custom_learning_time",
        "desired_depth",
        "additional_context",
    ):
        val = getattr(data, field)
        if val is not None:
            pref_updates[field] = val
    if pref_updates:
        await repo.upsert_preferences(current_user.id, **pref_updates)

    await event_repo.record(
        user_id=current_user.id,
        event_type="profile_updated",
        payload={"updated_fields": sorted(data.model_dump(exclude_unset=True).keys())},
    )

    return await _build_profile_response(session, profile)


@router.get("/profile/onboarding-status", response_model=OnboardingStatusResponse)
async def get_onboarding_status(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> OnboardingStatusResponse:
    """Check whether the authenticated student has completed onboarding."""
    repo = StudentProfileRepository(session)
    profile = await repo.get_by_user_id(current_user.id)
    if not profile:
        return OnboardingStatusResponse(onboarding_completed=False)

    return OnboardingStatusResponse(
        onboarding_completed=profile.onboarding_completed,
        education_level=profile.education_level,
        board=profile.board,
        board_region=profile.board_region,
    )


@router.get("/dashboard", response_model=StudentDashboardResponse)
async def get_dashboard(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> StudentDashboardResponse:
    """Return real Phase 1 dashboard summary data for the authenticated student."""
    repo = StudentProfileRepository(session)
    event_repo = LearningEventRepository(session)

    profile = await repo.get_by_user_id(current_user.id)
    profile_response = (
        await _build_profile_response(session, profile) if profile else None
    )
    events = await event_repo.list_recent(current_user.id, limit=8)

    return StudentDashboardResponse(
        user_name=current_user.name,
        user_email=current_user.email,
        profile=profile_response,
        total_subjects=len(profile_response.subjects) if profile_response else 0,
        strong_count=len(profile_response.strong_subjects) if profile_response else 0,
        weak_count=len(profile_response.weak_subjects) if profile_response else 0,
        recent_activity=[ActivityEventResponse.model_validate(e) for e in events],
    )
