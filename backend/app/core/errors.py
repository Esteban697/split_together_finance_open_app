from typing import Any


class AppError(Exception):
    """Base class for errors that map to the public API error envelope."""

    def __init__(
        self,
        message: str,
        *,
        code: str,
        status_code: int,
        details: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details or []


class UnauthorizedError(AppError):
    def __init__(
        self,
        message: str = "Authentication required.",
        *,
        code: str = "UNAUTHENTICATED",
    ) -> None:
        super().__init__(message, code=code, status_code=401)


class ForbiddenError(AppError):
    def __init__(
        self,
        message: str = "You do not have permission to do that.",
        *,
        code: str = "FORBIDDEN",
    ) -> None:
        super().__init__(message, code=code, status_code=403)


class NotFoundError(AppError):
    def __init__(
        self,
        message: str = "Resource not found.",
        *,
        code: str = "NOT_FOUND",
    ) -> None:
        super().__init__(message, code=code, status_code=404)


class RateLimitError(AppError):
    def __init__(
        self,
        message: str,
        *,
        code: str = "RATE_LIMITED",
    ) -> None:
        super().__init__(message, code=code, status_code=429)


class ConflictError(AppError):
    def __init__(self, message: str, *, code: str = "CONFLICT") -> None:
        super().__init__(message, code=code, status_code=409)


class ValidationAppError(AppError):
    def __init__(
        self,
        message: str,
        *,
        code: str = "VALIDATION_ERROR",
        details: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(message, code=code, status_code=422, details=details)


class ServiceUnavailableError(AppError):
    def __init__(
        self,
        message: str = "This integration is not configured.",
        *,
        code: str = "SERVICE_UNAVAILABLE",
    ) -> None:
        super().__init__(message, code=code, status_code=503)
