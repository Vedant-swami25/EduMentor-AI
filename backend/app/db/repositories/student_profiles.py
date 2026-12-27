from typing import Any
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.student_profile import (
    StudentPreference,
    StudentProfile,
    StudentStrongSubject,
    StudentSubject,
    StudentWeakSubject,
)


class StudentProfileRepository:
    """Repository for student profile, enrolled subjects, strong/weak tags, and preferences."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, profile: StudentProfile) -> StudentProfile:
        self.session.add(profile)
        await self.session.flush()
        await self.session.refresh(profile)
        return profile

    async def get_by_user_id(self, user_id: UUID) -> StudentProfile | None:
        result = await self.session.execute(
            select(StudentProfile).where(StudentProfile.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def update(self, profile: StudentProfile) -> StudentProfile:
        await self.session.flush()
        await self.session.refresh(profile)
        return profile

    # Enrolled subjects
    async def get_enrolled_subjects(self, user_id: UUID) -> list[str]:
        result = await self.session.execute(
            select(StudentSubject.subject_code).where(
                StudentSubject.student_profile_id == user_id
            )
        )
        return [row[0] for row in result.all()]

    async def set_enrolled_subjects(self, user_id: UUID, subject_codes: list[str]) -> None:
        await self.session.execute(
            delete(StudentSubject).where(StudentSubject.student_profile_id == user_id)
        )
        for code in dict.fromkeys(subject_codes):
            self.session.add(StudentSubject(student_profile_id=user_id, subject_code=code))
        await self.session.flush()

    # Strong subjects
    async def get_strong_subjects(self, user_id: UUID) -> list[str]:
        result = await self.session.execute(
            select(StudentStrongSubject.subject_code).where(
                StudentStrongSubject.student_profile_id == user_id
            )
        )
        return [row[0] for row in result.all()]

    async def set_strong_subjects(self, user_id: UUID, subject_codes: list[str]) -> None:
        await self.session.execute(
            delete(StudentStrongSubject).where(
                StudentStrongSubject.student_profile_id == user_id
            )
        )
        for code in dict.fromkeys(subject_codes):
            self.session.add(
                StudentStrongSubject(student_profile_id=user_id, subject_code=code)
            )
        await self.session.flush()

    # Weak subjects
    async def get_weak_subjects(self, user_id: UUID) -> list[str]:
        result = await self.session.execute(
            select(StudentWeakSubject.subject_code).where(
                StudentWeakSubject.student_profile_id == user_id
            )
        )
        return [row[0] for row in result.all()]

    async def set_weak_subjects(self, user_id: UUID, subject_codes: list[str]) -> None:
        await self.session.execute(
            delete(StudentWeakSubject).where(
                StudentWeakSubject.student_profile_id == user_id
            )
        )
        for code in dict.fromkeys(subject_codes):
            self.session.add(
                StudentWeakSubject(student_profile_id=user_id, subject_code=code)
            )
        await self.session.flush()

    # Normalized preferences
    async def get_preferences(self, user_id: UUID) -> StudentPreference | None:
        result = await self.session.execute(
            select(StudentPreference).where(
                StudentPreference.student_profile_id == user_id
            )
        )
        return result.scalar_one_or_none()

    async def upsert_preferences(
        self,
        user_id: UUID,
        **kwargs: Any,
    ) -> StudentPreference:
        pref = await self.get_preferences(user_id)
        if pref is None:
            pref = StudentPreference(student_profile_id=user_id, **kwargs)
            self.session.add(pref)
        else:
            for key, value in kwargs.items():
                if value is not None and hasattr(pref, key):
                    setattr(pref, key, value)
        await self.session.flush()
        await self.session.refresh(pref)
        return pref
