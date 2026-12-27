from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError as PydanticValidationError
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger("errors")


class AppError(Exception):
    """Base application error."""

    def __init__(
        self,
        message: str,
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        code: str = "INTERNAL_ERROR",
        details: dict[str, Any] | None = None,
    ) -> None:
        self.message = message
        self.status_code = status_code
        self.code = code
        self.details = details or {}
        super().__init__(message)


class NotFoundError(AppError):
    def __init__(self, resource: str, identifier: str = "") -> None:
        msg = f"{resource} not found" + (f": {identifier}" if identifier else "")
        super().__init__(msg, status.HTTP_404_NOT_FOUND, "NOT_FOUND")


class ConflictError(AppError):
    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(message, status.HTTP_409_CONFLICT, "CONFLICT", details)


class UnauthorizedError(AppError):
    def __init__(self, message: str = "Unauthorized") -> None:
        super().__init__(message, status.HTTP_401_UNAUTHORIZED, "UNAUTHORIZED")


class ForbiddenError(AppError):
    def __init__(self, message: str = "Forbidden") -> None:
        super().__init__(message, status.HTTP_403_FORBIDDEN, "FORBIDDEN")


class AppValidationError(AppError):
    """Application-level validation error (does not shadow pydantic.ValidationError)."""

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(
            message, status.HTTP_422_UNPROCESSABLE_CONTENT, "VALIDATION_ERROR", details
        )


def _format_validation_errors(errors: list) -> tuple[str, list]:
    sanitized = []
    first_msg = "Validation failed"
    for err in errors:
        msg = str(err.get("msg", "Invalid value")).replace("Value error, ", "")
        loc = [str(part) for part in err.get("loc", []) if part != "body"]
        if first_msg == "Validation failed" and msg:
            first_msg = msg
        sanitized.append({"field": ".".join(loc) or "body", "message": msg})
    return first_msg, sanitized


def create_error_response(
    status_code: int,
    message: str,
    code: str = "ERROR",
    details: dict[str, Any] | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "success": False,
            "message": message,
            "detail": message,
            "code": code,
            "details": details,
        },
    )


def setup_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
        logger.warning(
            "application_error",
            path=request.url.path,
            code=exc.code,
            message=exc.message,
        )
        return create_error_response(exc.status_code, exc.message, exc.code, exc.details)

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        logger.warning(
            "http_exception",
            path=request.url.path,
            status_code=exc.status_code,
            detail=str(exc.detail),
        )
        return create_error_response(exc.status_code, str(exc.detail), "HTTP_ERROR")

    @app.exception_handler(RequestValidationError)
    async def request_validation_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        message, fields = _format_validation_errors(list(exc.errors()))
        logger.warning("validation_error", path=request.url.path, errors=fields)
        return create_error_response(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            message,
            "VALIDATION_ERROR",
            {"fields": fields},
        )

    @app.exception_handler(PydanticValidationError)
    async def pydantic_validation_handler(
        request: Request, exc: PydanticValidationError
    ) -> JSONResponse:
        message, fields = _format_validation_errors(list(exc.errors()))
        logger.warning("pydantic_validation_error", path=request.url.path, errors=fields)
        return create_error_response(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            message,
            "VALIDATION_ERROR",
            {"fields": fields},
        )

    @app.exception_handler(SQLAlchemyError)
    async def sqlalchemy_exception_handler(
        request: Request, exc: SQLAlchemyError
    ) -> JSONResponse:
        logger.error("database_error", path=request.url.path, error=str(exc), exc_info=True)
        detail = str(exc) if settings.DEBUG else "Database error occurred"
        return create_error_response(
            status.HTTP_500_INTERNAL_SERVER_ERROR, detail, "DATABASE_ERROR"
        )

    @app.exception_handler(RuntimeError)
    async def runtime_exception_handler(request: Request, exc: RuntimeError) -> JSONResponse:
        msg = str(exc)
        if "NOT_CONFIGURED" in msg or "not properly configured" in msg:
            return create_error_response(
                status.HTTP_503_SERVICE_UNAVAILABLE, msg, "NOT_CONFIGURED"
            )
        logger.error("runtime_error", path=request.url.path, error=msg, exc_info=True)
        detail = msg if settings.DEBUG else "An unexpected error occurred"
        return create_error_response(
            status.HTTP_500_INTERNAL_SERVER_ERROR, detail, "INTERNAL_ERROR"
        )

    @app.exception_handler(Exception)
    async def generic_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.error(
            "unhandled_exception",
            path=request.url.path,
            error_type=type(exc).__name__,
            error_message=str(exc),
            exc_info=True,
        )
        detail = f"{type(exc).__name__}: {exc}" if settings.DEBUG else "An unexpected error occurred"
        return create_error_response(
            status.HTTP_500_INTERNAL_SERVER_ERROR, detail, "INTERNAL_ERROR"
        )
