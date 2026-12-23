from fastapi import APIRouter
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app import __version__
from app.api.deps import DbSession
from app.core.errors import error_response
from app.schemas.common import ApiResponse
from app.websocket.manager import manager

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=ApiResponse[dict])
def health():
    return ApiResponse[dict](
        data={"status": "ok", "version": __version__, "websocket_clients": manager.count}
    )


@router.get("/health/db", response_model=ApiResponse[dict])
def database_health(db: DbSession):
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return error_response(503, "DATABASE_UNAVAILABLE", "The database is unavailable")
    return ApiResponse[dict](data={"status": "ok", "database": "reachable"})
