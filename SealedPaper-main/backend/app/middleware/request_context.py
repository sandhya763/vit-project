"""Assigns a request ID, sets basic security headers and hides unexpected errors."""

import logging
import uuid

from app.core.errors import error_response
from app.utils.context import request_id_var

logger = logging.getLogger("sealedpaper.request")


class RequestContextMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        # Always generated here, so a client cannot inject values into logs or audit rows.
        request_id = str(uuid.uuid4())
        token = request_id_var.set(request_id)
        started = False

        async def send_wrapper(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                message["headers"] = [
                    *message.get("headers", []),
                    (b"x-request-id", request_id.encode()),
                    (b"x-content-type-options", b"nosniff"),
                    (b"cache-control", b"no-store"),
                ]
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        except Exception as exc:
            # Log type and location only: exception text can contain SQL parameters.
            tb = exc.__traceback__
            while tb and tb.tb_next:
                tb = tb.tb_next
            where = f"{tb.tb_frame.f_code.co_filename}:{tb.tb_lineno}" if tb else "unknown"
            logger.error("Unhandled %s at %s (request %s)", type(exc).__name__, where, request_id)
            if started:
                raise
            response = error_response(500, "INTERNAL_ERROR", "An unexpected error occurred")
            await response(scope, receive, send_wrapper)
        finally:
            request_id_var.reset(token)
