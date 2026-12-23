"""Assembles the versioned API."""

from fastapi import APIRouter, Depends

from app.api.deps import access_guard
from app.api.routes import demo, entities, health
from app.core.config import Settings
from app.modules import discover_routers


def build_api_router(settings: Settings) -> APIRouter:
    api = APIRouter(prefix=settings.api_prefix)
    api.include_router(health.router)  # health stays reachable without authentication

    protected = APIRouter(dependencies=[Depends(access_guard)])
    for router in [*entities.routers, *discover_routers()]:
        protected.include_router(router)
    if settings.enable_demo_endpoints:
        protected.include_router(demo.router)
    api.include_router(protected)
    return api
