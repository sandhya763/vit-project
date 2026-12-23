"""Application errors and the standard error envelope."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError, IntegrityError, OperationalError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.utils.context import get_request_id
from app.utils.time import utcnow

logger = logging.getLogger("sealedpaper.errors")


class AppError(Exception):
    status_code = 400
    code = "BAD_REQUEST"

    def __init__(self, message: str, details=None):
        super().__init__(message)
        self.message = message
        self.details = details


class NotFoundError(AppError):
    status_code = 404
    code = "NOT_FOUND"


class ConflictError(AppError):
    status_code = 409
    code = "CONFLICT"


class InvalidReferenceError(AppError):
    status_code = 422
    code = "INVALID_REFERENCE"


def error_response(status_code: int, code: str, message: str, details=None) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "success": False,
            "error": {"code": code, "message": message, "details": details},
            "meta": {"request_id": get_request_id(), "timestamp": utcnow().isoformat()},
        },
    )


HTTP_CODES = {
    400: "BAD_REQUEST",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    409: "CONFLICT",
    429: "TOO_MANY_REQUESTS",
}

# PostgreSQL SQLSTATE -> (status, code, message)
SQLSTATES = {
    "23505": (409, "CONFLICT", "A record with the same unique value already exists"),
    "23001": (409, "REFERENCE_CONFLICT", "This record is still in use"),
    "23503": (409, "REFERENCE_CONFLICT", "A referenced record is missing or this record is still in use"),
    "23514": (422, "CONSTRAINT_VIOLATION", "A database constraint was violated"),
    "23502": (422, "CONSTRAINT_VIOLATION", "A required value is missing"),
}


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError):
        return error_response(exc.status_code, exc.code, exc.message, exc.details)

    @app.exception_handler(RequestValidationError)
    async def handle_validation(request: Request, exc: RequestValidationError):
        # Submitted values are deliberately not echoed back.
        details = [
            {"field": ".".join(str(p) for p in e["loc"]), "message": e["msg"], "type": e["type"]}
            for e in exc.errors()
        ]
        return error_response(422, "VALIDATION_ERROR", "Request validation failed", details)

    @app.exception_handler(StarletteHTTPException)
    async def handle_http(request: Request, exc: StarletteHTTPException):
        response = error_response(
            exc.status_code, HTTP_CODES.get(exc.status_code, "HTTP_ERROR"), str(exc.detail)
        )
        response.headers.update(exc.headers or {})
        return response

    @app.exception_handler(IntegrityError)
    async def handle_integrity(request: Request, exc: IntegrityError):
        state = getattr(exc.orig, "sqlstate", None)
        logger.warning("Integrity error, SQLSTATE %s", state)
        return error_response(*SQLSTATES.get(state, (409, "CONFLICT", "Data conflict")))

    @app.exception_handler(DataError)
    async def handle_data_error(request: Request, exc: DataError):
        return error_response(422, "INVALID_DATA", "A value is not accepted by the database")

    @app.exception_handler(OperationalError)
    async def handle_operational(request: Request, exc: OperationalError):
        logger.error("Database unavailable: %s", type(exc.orig).__name__)
        return error_response(503, "DATABASE_UNAVAILABLE", "The database is unavailable")
