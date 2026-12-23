"""All ORM models. Importing this package registers every table on Base.metadata."""

from app.models.audit import AuditLog
from app.models.centre import ExaminationCentre
from app.models.distribution import PaperDistribution
from app.models.exam import Exam
from app.models.paper import GeneratedPaper, PaperQuestion
from app.models.question import Question, QuestionBank
from app.models.security import SecurityEvent
from app.models.user import Role, User

__all__ = [
    "AuditLog", "ExaminationCentre", "PaperDistribution", "Exam", "GeneratedPaper",
    "PaperQuestion", "Question", "QuestionBank", "SecurityEvent", "Role", "User",
]
