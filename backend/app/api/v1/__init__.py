from fastapi import APIRouter

from app.api.v1.assessments import router as assessments_router
from app.api.v1.auth import router as auth_router
from app.api.v1.curriculum import router as curriculum_router
from app.api.v1.files import router as files_router
from app.api.v1.health import router as health_router
from app.api.v1.intelligence import router as intelligence_router
from app.api.v1.learning import router as learning_router
from app.api.v1.media import router as media_router
from app.api.v1.students import router as students_router
from app.api.v1.teaching import router as teaching_router
from app.api.v1.textbooks import router as textbooks_router

# Phase 5 mounts all EduMentorAI routes including Concept Graph, Unified
# Learning State, Personalized Learning Roadmap, and Subject Progress.
api_router = APIRouter(prefix="/api/v1")

api_router.include_router(auth_router)
api_router.include_router(students_router)
api_router.include_router(curriculum_router)
api_router.include_router(files_router)
api_router.include_router(teaching_router)
api_router.include_router(textbooks_router)
api_router.include_router(media_router)
api_router.include_router(learning_router)
api_router.include_router(assessments_router)
api_router.include_router(intelligence_router)
api_router.include_router(health_router)
