from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.db.models.enums import BoardType, EducationLevel
from app.schemas.curriculum import SubjectResponse

ThemePreference = Literal["light", "dark", "system"]


class StudentProfileCreate(BaseModel):
    education_level: EducationLevel
    board: BoardType | None = None
    board_region: str | None = None
    subjects: list[str] = Field(default_factory=list)
    strong_subjects: list[str] = Field(default_factory=list)
    weak_subjects: list[str] = Field(default_factory=list)
    learning_objectives: list[str] = Field(default_factory=list)
    preferred_language: str = "en"
    theme_preference: ThemePreference = "system"
    teaching_style: list[str] = Field(default_factory=list)
    available_learning_time: str = "30_minutes"
    custom_learning_time: int | None = Field(default=None, ge=5, le=480)
    desired_depth: str = "standard"
    existing_knowledge: str = "beginner"
    additional_context: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def validate_onboarding_rules(self) -> "StudentProfileCreate":
        if self.education_level == EducationLevel.OTHERS:
            if self.board is not None:
                raise ValueError("Board must not be provided when education level is 'others'.")
            if self.board_region is not None:
                raise ValueError("State must not be provided when education level is 'others'.")
            if self.subjects or self.strong_subjects or self.weak_subjects:
                raise ValueError(
                    "Subjects, strong subjects, and weak subjects must not be provided for 'others'."
                )
            return self

        # Class 1-12 requires a board (CBSE, ICSE, STATE_BOARD)
        if self.board is None or self.board == BoardType.OTHER:
            raise ValueError("Please select a valid board: CBSE, ICSE, or STATE_BOARD.")

        if self.board == BoardType.STATE_BOARD and not (self.board_region and self.board_region.strip()):
            raise ValueError("State selection is required when State Board is chosen.")

        if self.board != BoardType.STATE_BOARD:
            self.board_region = None

        strong_set = set(self.strong_subjects)
        weak_set = set(self.weak_subjects)
        overlap = strong_set & weak_set
        if overlap:
            raise ValueError(
                f"Subjects cannot be marked as both strong and weak: {', '.join(sorted(overlap))}"
            )

        if self.subjects:
            enrolled_set = set(self.subjects)
            invalid_strong = strong_set - enrolled_set
            invalid_weak = weak_set - enrolled_set
            if invalid_strong:
                raise ValueError(
                    f"Strong subjects must be among selected subjects: {', '.join(sorted(invalid_strong))}"
                )
            if invalid_weak:
                raise ValueError(
                    f"Weak subjects must be among selected subjects: {', '.join(sorted(invalid_weak))}"
                )
        elif strong_set or weak_set:
            raise ValueError("Select subjects before choosing strong or weak subjects.")

        return self


class StudentProfileUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    education_level: EducationLevel | None = None
    board: BoardType | None = None
    board_region: str | None = None
    subjects: list[str] | None = None
    preferred_language: str | None = None
    theme_preference: ThemePreference | None = None
    strong_subjects: list[str] | None = None
    weak_subjects: list[str] | None = None
    learning_objectives: list[str] | None = None
    teaching_style: list[str] | None = None
    available_learning_time: str | None = None
    custom_learning_time: int | None = Field(default=None, ge=5, le=480)
    desired_depth: str | None = None
    additional_context: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def validate_subject_disjointness(self) -> "StudentProfileUpdate":
        if self.strong_subjects is not None and self.weak_subjects is not None:
            overlap = set(self.strong_subjects) & set(self.weak_subjects)
            if overlap:
                raise ValueError(
                    f"Subjects cannot be marked as both strong and weak: {', '.join(sorted(overlap))}"
                )
        return self


class StudentProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: UUID
    education_level: EducationLevel
    board: BoardType | None = None
    board_region: str | None = None
    subjects: list[str] = Field(default_factory=list)
    subject_details: list[SubjectResponse] = Field(default_factory=list)
    strong_subjects: list[str] = Field(default_factory=list)
    weak_subjects: list[str] = Field(default_factory=list)
    learning_objectives: list[str] = Field(default_factory=list)
    preferred_language: str
    teaching_style: list[str] = Field(default_factory=list)
    available_learning_time: str = "30_minutes"
    custom_learning_time: int | None = None
    desired_depth: str = "standard"
    existing_knowledge: str = "beginner"
    additional_context: str | None = None
    onboarding_completed: bool
    theme_preference: str
    created_at: datetime
    updated_at: datetime


class OnboardingStatusResponse(BaseModel):
    onboarding_completed: bool
    education_level: EducationLevel | None = None
    board: BoardType | None = None
    board_region: str | None = None


class ActivityEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    event_type: str
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class StudentDashboardResponse(BaseModel):
    user_name: str
    user_email: str
    profile: StudentProfileResponse | None = None
    total_subjects: int = 0
    strong_count: int = 0
    weak_count: int = 0
    recent_activity: list[ActivityEventResponse] = Field(default_factory=list)
    recommendations_status: str = "READY"
    recommendations_message: str = (
        "Personalized study recommendations tailored to your learning progress."
    )
