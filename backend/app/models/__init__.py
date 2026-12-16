"""Database tables.

Import every model module here, so Alembic sees all tables when it generates
a migration. (No tables yet; they're added after discovery confirms the design.)
"""

from app.db import Base

__all__ = ["Base"]
