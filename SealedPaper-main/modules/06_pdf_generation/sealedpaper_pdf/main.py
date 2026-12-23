from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .api import router
from .errors import PdfModuleError


def install(app: FastAPI) -> FastAPI:
    """Mount this module on an existing FastAPI application."""
    app.include_router(router)

    @app.exception_handler(PdfModuleError)
    def handle(_: Request, exc: PdfModuleError):
        return JSONResponse({"detail": str(exc)}, status_code=exc.status_code)

    return app


app = install(FastAPI(title="SealedPaper PDF Generation", version="1.0.0"))
