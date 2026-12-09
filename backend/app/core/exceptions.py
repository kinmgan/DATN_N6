"""Exception nghiệp vụ dùng chung và global handler (trả JSON thống nhất)."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.logging import get_request_id

logger = logging.getLogger(__name__)


class AppError(Exception):
    status_code: int = 500
    code: str = "INTERNAL_ERROR"

    def __init__(self, message: str = "", *, details: Any = None, code: str | None = None):
        super().__init__(message or self.code)
        self.message = message or self.code
        self.details = details
        if code:
            self.code = code


class NotFoundError(AppError):
    status_code, code = 404, "NOT_FOUND"


class ConflictError(AppError):
    status_code, code = 409, "CONFLICT"


class BadRequestError(AppError):
    status_code, code = 400, "BAD_REQUEST"


class UnprocessableError(AppError):
    status_code, code = 422, "UNPROCESSABLE"


class UnauthorizedError(AppError):
    status_code, code = 401, "UNAUTHORIZED"


class ForbiddenError(AppError):
    status_code, code = 403, "FORBIDDEN"


class TooManyRequestsError(AppError):
    status_code, code = 429, "TOO_MANY_REQUESTS"

    def __init__(self, message: str = "", *, retry_after: int):
        super().__init__(message, details={"retry_after_seconds": retry_after})
        self.headers = {"Retry-After": str(retry_after)}


class ExternalSourceError(AppError):
    """Nguồn ngoài (CIC/T24/DMS/LOS) không phản hồi - NFR-003.

    Ghi nhận `system_code` để câu trả lời nêu rõ nguồn nào không truy cập được.
    """

    status_code, code = 503, "EXTERNAL_SOURCE_UNAVAILABLE"

    def __init__(self, system_code: str, message: str = "", *, details: Any = None):
        super().__init__(message or f"Nguồn {system_code} không khả dụng", details=details)
        self.system_code = system_code


class CircuitOpenError(ExternalSourceError):
    code = "EXTERNAL_SOURCE_CIRCUIT_OPEN"


class ExternalQuotaExceededError(ExternalSourceError):
    """Hết hạn mức gọi nguồn ngoài trong ngày (AI-04). Không có request nào được gửi đi."""

    status_code, code = 429, "EXTERNAL_QUOTA_EXCEEDED"


class CicConfirmationRequiredError(AppError):
    """Agent cần dữ liệu CIC chưa có snapshot, nhưng không được tự gọi (AI-09)."""

    status_code, code = 409, "CIC_CONFIRMATION_REQUIRED"


class ReadOnlyViolationError(AppError):
    """Agent/gateway cố thực hiện thao tác ghi lên nguồn ngoài - NFR-002."""

    status_code, code = 500, "READ_ONLY_VIOLATION"


class UnsupportedDocumentError(AppError):
    status_code, code = 415, "UNSUPPORTED_DOCUMENT"


class OcrEngineUnavailableError(UnsupportedDocumentError):
    """Engine OCR gặp lỗi khởi tạo/tải model tạm thời (có thể retry trên worker)."""

    status_code, code = 503, "OCR_ENGINE_UNAVAILABLE"


def _payload(code: str, message: str, details: Any = None) -> dict[str, Any]:
    return {"error": {"code": code, "message": message, "details": details, "request_id": get_request_id()}}


def install_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError):
        if exc.status_code >= 500:
            logger.exception("app_error", extra={"code": exc.code})
        return JSONResponse(
            _payload(exc.code, exc.message, exc.details),
            status_code=exc.status_code,
            headers=getattr(exc, "headers", None),
        )

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError):
        return JSONResponse(
            _payload("VALIDATION_ERROR", "Dữ liệu không hợp lệ", exc.errors()), status_code=422
        )

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception):
        logger.exception("unhandled_exception")
        return JSONResponse(_payload("INTERNAL_ERROR", "Lỗi hệ thống"), status_code=500)
