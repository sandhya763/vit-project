"""Entity routers. Chain-of-custody records (papers, distributions, events) cannot be deleted."""

from uuid import UUID

from app.api.routes.factory import build_router
from app.models import enums as e
from app.schemas import entities as s
from app.services import entities as svc


def crud(prefix, tag, service, id_name, create, update, out, **options):
    return build_router(
        prefix=prefix, tag=tag, service=service, id_name=id_name,
        create_schema=create, update_schema=update, out_schema=out, **options,
    )


routers = [
    crud("/roles", "Roles", svc.roles, "role_id", s.RoleCreate, s.RoleUpdate, s.RoleOut,
         deletable=True, filters={"status": e.RecordStatus}),
    crud("/users", "Users", svc.users, "user_id", s.UserCreate, s.UserUpdate, s.UserOut,
         deletable=True,
         filters={"status": e.RecordStatus, "role_id": UUID, "centre_id": UUID}),
    crud("/centres", "Examination centres", svc.centres, "centre_id",
         s.CentreCreate, s.CentreUpdate, s.CentreOut,
         deletable=True, filters={"status": e.RecordStatus, "city": str}),
    crud("/exams", "Exams", svc.exams, "exam_id", s.ExamCreate, s.ExamUpdate, s.ExamOut,
         deletable=True, filters={"status": e.ExamStatus}),
    crud("/question-banks", "Question banks", svc.question_banks, "question_bank_id",
         s.QuestionBankCreate, s.QuestionBankUpdate, s.QuestionBankOut,
         deletable=True, filters={"status": e.RecordStatus, "exam_id": UUID}),
    crud("/questions", "Questions", svc.questions, "question_id",
         s.QuestionCreate, s.QuestionUpdate, s.QuestionOut,
         deletable=True, filters={"status": e.QuestionStatus, "question_bank_id": UUID}),
    crud("/papers", "Generated papers", svc.papers, "paper_id",
         s.PaperCreate, s.PaperUpdate, s.PaperOut,
         filters={"status": e.PaperStatus, "exam_id": UUID, "generation_id": UUID}),
    crud("/distributions", "Distributions", svc.distributions, "distribution_id",
         s.DistributionCreate, s.DistributionUpdate, s.DistributionOut,
         filters={"status": e.DistributionStatus, "paper_id": UUID, "centre_id": UUID}),
    crud("/security-events", "Security events", svc.security_events, "event_id",
         s.SecurityEventCreate, s.SecurityEventUpdate, s.SecurityEventOut,
         filters={"status": e.SecurityEventStatus, "severity": e.Severity, "event_type": str}),
    crud("/audit-logs", "Audit logs", svc.audit_logs, "audit_id", None, None, s.AuditLogOut,
         filters={"entity_type": str, "entity_id": UUID, "action": str}),
]
