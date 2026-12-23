"""One service instance per entity, with entity-specific hooks."""

from sqlalchemy import select

from app.core.errors import InvalidReferenceError
from app.models import (
    AuditLog, Exam, ExaminationCentre, GeneratedPaper, PaperDistribution, PaperQuestion,
    Question, QuestionBank, Role, SecurityEvent, User,
)
from app.schemas.entities import SecurityEventOut
from app.services.crud import CRUDService
from app.services.publisher import publish_event
from app.websocket.events import EventType


class CentreService(CRUDService):
    def after_commit(self, record, *, created, changed):
        if created or "status" in changed:
            publish_event(EventType.CENTRE_STATUS, {
                "centre_id": str(record.centre_id), "code": record.code, "status": record.status,
            })


class PaperService(CRUDService):
    def build(self, db, data):
        values = self.values(data)
        question_ids = values.pop("question_ids")
        if len(set(question_ids)) != len(question_ids):
            raise InvalidReferenceError("question_ids contains duplicates")
        if question_ids:
            found = set(db.scalars(
                select(Question.question_id).where(Question.question_id.in_(question_ids))
            ))
            missing = [str(q) for q in question_ids if q not in found]
            if missing:
                raise InvalidReferenceError("Unknown question_id", {"question_ids": missing})
        record = GeneratedPaper(**{k: v for k, v in values.items() if v is not None})
        record.question_links = [
            PaperQuestion(question_id=q, position=i) for i, q in enumerate(question_ids, start=1)
        ]
        return record

    def after_commit(self, record, *, created, changed):
        if created or "status" in changed:
            publish_event(EventType.GENERATION_STATUS, {
                "generation_id": str(record.generation_id), "paper_id": str(record.paper_id),
                "exam_id": str(record.exam_id), "status": record.status,
            })


class DistributionService(CRUDService):
    def after_commit(self, record, *, created, changed):
        if created or "status" in changed:
            publish_event(EventType.DISTRIBUTION_STATUS, {
                "distribution_id": str(record.distribution_id), "paper_id": str(record.paper_id),
                "centre_id": str(record.centre_id), "status": record.status,
            })


class SecurityEventService(CRUDService):
    def after_commit(self, record, *, created, changed):
        if not (created or changed):
            return
        # `details` may hold sensitive forensic data, so it is not broadcast.
        data = SecurityEventOut.model_validate(record).model_dump(mode="json", exclude={"details"})
        event_type = EventType.SECURITY_EVENT_CREATED if created else EventType.SECURITY_EVENT_UPDATED
        publish_event(event_type, data)


roles = CRUDService(Role, "role")
users = CRUDService(User, "user")
centres = CentreService(ExaminationCentre, "examination_centre")
exams = CRUDService(Exam, "exam")
question_banks = CRUDService(QuestionBank, "question_bank")
questions = CRUDService(Question, "question")
papers = PaperService(GeneratedPaper, "generated_paper")
distributions = DistributionService(PaperDistribution, "paper_distribution")
security_events = SecurityEventService(SecurityEvent, "security_event")
audit_logs = CRUDService(AuditLog, "audit_log")
