"""Generic audited CRUD service."""

from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.services.audit import record_audit
from app.utils.time import utcnow


class CRUDService:
    #: request field -> model attribute ("metadata" is reserved by SQLAlchemy)
    aliases = {"metadata": "extra"}

    def __init__(self, model, entity_type: str):
        self.model = model
        self.entity_type = entity_type
        self.pk = model.__mapper__.primary_key[0]

    def get(self, db: Session, record_id: UUID, *, for_update: bool = False):
        record = db.get(self.model, record_id, with_for_update=True if for_update else None)
        if record is None:
            raise NotFoundError(f"{self.entity_type} not found")
        return record

    def list(self, db: Session, *, limit: int, offset: int, filters: dict):
        query = select(self.model)
        for field, value in filters.items():
            if value is not None:
                query = query.where(getattr(self.model, field) == value)
        total = db.scalar(select(func.count()).select_from(query.subquery()))
        query = query.order_by(self.model.created_at.desc(), self.pk).limit(limit).offset(offset)
        return list(db.scalars(query)), total

    def values(self, data: BaseModel, **dump_options) -> dict:
        return {self.aliases.get(k, k): v for k, v in data.model_dump(**dump_options).items()}

    def build(self, db: Session, data: BaseModel):
        values = self.values(data)
        return self.model(**{k: v for k, v in values.items() if v is not None})

    def create(self, db: Session, data: BaseModel, actor: UUID | None):
        record = self.build(db, data)
        db.add(record)
        db.flush()
        self._audit(db, "create", record, actor, {"fields": sorted(data.model_fields_set)})
        db.commit()
        db.refresh(record)
        self.after_commit(record, created=True, changed=set())
        return record

    def update(self, db: Session, record_id: UUID, data: BaseModel, actor: UUID | None):
        record = self.get(db, record_id, for_update=True)
        changes = self.values(data, exclude_unset=True)
        changed = {k for k, v in changes.items() if getattr(record, k) != v}
        previous_status = record.status
        for field, value in changes.items():
            setattr(record, field, value)
        if changed:
            record.updated_at = utcnow()
            details = {"fields": sorted(changed)}
            if "status" in changed:
                details["status"] = {"from": str(previous_status), "to": str(record.status)}
            self._audit(db, "update", record, actor, details)
        db.commit()
        db.refresh(record)
        self.after_commit(record, created=False, changed=changed)
        return record

    def delete(self, db: Session, record_id: UUID, actor: UUID | None) -> None:
        record = self.get(db, record_id, for_update=True)
        db.delete(record)
        db.flush()
        self._audit(db, "delete", record, actor, {})
        db.commit()

    def _audit(self, db, action, record, actor, details):
        record_audit(
            db,
            action=f"{self.entity_type}.{action}",
            entity_type=self.entity_type,
            entity_id=getattr(record, self.pk.key),
            actor_user_id=actor,
            details=details,
        )

    def after_commit(self, record, *, created: bool, changed: set[str]) -> None:
        """Hook for real-time events."""
