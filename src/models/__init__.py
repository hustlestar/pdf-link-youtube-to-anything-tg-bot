"""Database models for the Telegram bot template.

This module contains SQLAlchemy Core table definitions used by Alembic
for database migrations. The actual database operations continue to use
asyncpg for performance and simplicity.
"""

from .base import metadata
from .users import users_table
from .projects import projects_table
from .project_content import project_content_table
from .content import (
    content_items_table,
    processing_jobs_table,
    SourceType,
    ProcessingStatus,
    JobProcessingType,
    JobStatus,
)

__all__ = [
    "metadata",
    "users_table",
    "content_items_table",
    "processing_jobs_table",
    "projects_table",
    "project_content_table",
    "SourceType",
    "ProcessingStatus",
    "JobProcessingType",
    "JobStatus",
]
