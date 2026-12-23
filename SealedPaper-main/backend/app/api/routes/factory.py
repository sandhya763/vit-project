"""Builds standard CRUD routers so that every entity behaves identically."""

import inspect
from uuid import UUID

from fastapi import APIRouter, Path, Response

from app.api.deps import ActorId, DbSession, Page
from app.schemas.common import ApiResponse, ErrorResponse, PageMeta, PageResponse
from app.services.crud import CRUDService

ERRORS = {code: {"model": ErrorResponse} for code in (404, 409, 422, 500, 503)}


def _set_signature(func, **annotations):
    """Give a generic handler the concrete parameter names and types FastAPI reads."""
    func.__signature__ = inspect.Signature([
        inspect.Parameter(
            name, inspect.Parameter.KEYWORD_ONLY,
            annotation=annotation, default=default,
        )
        for name, (annotation, default) in annotations.items()
    ])
    return func


def build_router(
    *,
    prefix: str,
    tag: str,
    service: CRUDService,
    out_schema,
    id_name: str,
    create_schema=None,
    update_schema=None,
    deletable: bool = False,
    filters: dict[str, type] | None = None,
) -> APIRouter:
    router = APIRouter(prefix=prefix, tags=[tag], responses=ERRORS)
    filters = filters or {}
    required = inspect.Parameter.empty
    record_id = (UUID, Path())
    name = service.entity_type

    def list_records(**kw):
        page = kw["page"]
        items, total = service.list(
            kw["db"], limit=page.limit, offset=page.offset,
            filters={f: kw[f] for f in filters},
        )
        return PageResponse[out_schema](
            data=items, meta=PageMeta(total=total, limit=page.limit, offset=page.offset)
        )

    _set_signature(
        list_records, db=(DbSession, required), page=(Page, required),
        **{f: (t | None, None) for f, t in filters.items()},
    )
    router.add_api_route(
        "", list_records, methods=["GET"], response_model=PageResponse[out_schema],
        operation_id=f"list_{name}",
    )

    def get_record(**kw):
        return ApiResponse[out_schema](data=service.get(kw["db"], kw[id_name]))

    _set_signature(get_record, db=(DbSession, required), **{id_name: record_id})
    router.add_api_route(
        f"/{{{id_name}}}", get_record, methods=["GET"],
        response_model=ApiResponse[out_schema], operation_id=f"get_{name}",
    )

    if create_schema:
        def create_record(**kw):
            record = service.create(kw["db"], kw["body"], kw["actor"])
            return ApiResponse[out_schema](data=record)

        _set_signature(
            create_record, body=(create_schema, required),
            db=(DbSession, required), actor=(ActorId, required),
        )
        router.add_api_route(
            "", create_record, methods=["POST"], status_code=201,
            response_model=ApiResponse[out_schema], operation_id=f"create_{name}",
        )

    if update_schema:
        def update_record(**kw):
            record = service.update(kw["db"], kw[id_name], kw["body"], kw["actor"])
            return ApiResponse[out_schema](data=record)

        _set_signature(
            update_record, body=(update_schema, required), db=(DbSession, required),
            actor=(ActorId, required), **{id_name: record_id},
        )
        router.add_api_route(
            f"/{{{id_name}}}", update_record, methods=["PATCH"],
            response_model=ApiResponse[out_schema], operation_id=f"update_{name}",
        )

    if deletable:
        def delete_record(**kw):
            service.delete(kw["db"], kw[id_name], kw["actor"])
            return Response(status_code=204)

        _set_signature(
            delete_record, db=(DbSession, required), actor=(ActorId, required),
            **{id_name: record_id},
        )
        router.add_api_route(
            f"/{{{id_name}}}", delete_record, methods=["DELETE"], status_code=204,
            response_class=Response, operation_id=f"delete_{name}",
        )

    return router
