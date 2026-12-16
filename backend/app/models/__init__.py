"""Database tables.

Import every model module here, so Alembic sees all tables when it generates
a migration.
"""

from app.db import Base
from app.models.llm_call import LlmCall, LlmCallStatus, LlmPurpose

__all__ = ["Base", "LlmCall", "LlmCallStatus", "LlmPurpose"]
