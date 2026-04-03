"""Projects table definition."""

from sqlalchemy import Table, Column, String, Text, BigInteger, DateTime, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func

from models.base import metadata


# Projects table
projects_table = Table(
    "projects",
    metadata,
    Column("id", UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid(), comment="Unique project ID"),
    Column("user_id", BigInteger, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, comment="User who owns this project"),
    Column("name", String(255), nullable=False, comment="Project name"),
    Column("description", Text, nullable=True, comment="Project description"),
    Column(
        "created_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=func.current_timestamp(),
        comment="Project creation timestamp"
    ),
    Column(
        "updated_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
        comment="Last update timestamp"
    ),
)

# Indexes for projects
projects_user_index = Index("idx_projects_user_id", projects_table.c.user_id)
projects_created_index = Index("idx_projects_created_at", projects_table.c.created_at.desc())
