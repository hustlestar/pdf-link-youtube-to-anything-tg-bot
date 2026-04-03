"""Project-content junction table for many-to-many relationship."""

from sqlalchemy import Table, Column, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID

from models.base import metadata


# Junction table for many-to-many relationship between projects and content items
project_content_table = Table(
    "project_content",
    metadata,
    Column("project_id", UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True, comment="Reference to project"),
    Column("content_id", UUID(as_uuid=True), ForeignKey("content_items.id", ondelete="CASCADE"), primary_key=True, comment="Reference to content item"),
)

# Index on content_id for reverse lookups (project_id is already covered by composite PK)
project_content_content_index = Index("idx_project_content_content_id", project_content_table.c.content_id)
