"""Database tables.

Import every model module here, so Alembic sees all tables when it generates
a migration.
"""

from app.db import Base
from app.models.chat import ChatTurn
from app.models.family import ConsentStatus, Family, FamilyMember, MemberRole, Parent, User
from app.models.history import HealthProfile, HistoryEntry, HistoryKind
from app.models.lab import LabReport, LabReportKind, LabReportStatus, LabResult
from app.models.llm_call import LlmCall, LlmCallStatus, LlmPurpose
from app.models.medicine import (
    Frequency,
    Medicine,
    MedicineSchedule,
    MedicineSource,
    Prescription,
    PrescriptionStatus,
    StockEntry,
    StockReason,
)
from app.models.ops import RequestCount, WorkerStatus
from app.models.reminder import (
    Alert,
    AlertKind,
    AlertStatus,
    DoseEvent,
    DoseStatus,
    InboundKind,
    InboundMessage,
    MessageKind,
    MessageStatus,
    OutboundMessage,
)

__all__ = [
    "Alert", "AlertKind", "AlertStatus", "Base", "ChatTurn", "ConsentStatus", "DoseEvent",
    "DoseStatus", "Family", "FamilyMember", "Frequency", "HealthProfile",
    "HistoryEntry", "HistoryKind", "InboundKind", "InboundMessage",
    "LabReport", "LabReportKind", "LabReportStatus", "LabResult", "LlmCall",
    "LlmCallStatus", "LlmPurpose", "Medicine", "MedicineSchedule", "MedicineSource", "MemberRole",
    "MessageKind", "MessageStatus", "OutboundMessage", "Parent", "Prescription",
    "PrescriptionStatus", "RequestCount", "StockEntry", "StockReason", "User", "WorkerStatus",
]
