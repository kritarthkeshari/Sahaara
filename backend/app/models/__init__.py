"""Database tables.

Import every model module here, so Alembic sees all tables when it generates
a migration.
"""

from app.db import Base
from app.models.family import ConsentStatus, Family, FamilyMember, MemberRole, Parent, User
from app.models.llm_call import LlmCall, LlmCallStatus, LlmPurpose
from app.models.medicine import (
    Frequency,
    Medicine,
    MedicineSchedule,
    MedicineSource,
    Prescription,
    PrescriptionStatus,
)

__all__ = [
    "Base", "ConsentStatus", "Family", "FamilyMember", "Frequency", "LlmCall", "LlmCallStatus",
    "LlmPurpose", "Medicine", "MedicineSchedule", "MedicineSource", "MemberRole", "Parent",
    "Prescription", "PrescriptionStatus", "User",
]
