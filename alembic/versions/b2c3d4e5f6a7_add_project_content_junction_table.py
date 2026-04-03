"""add project_content junction table for many-to-many

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-03-23 14:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'b2c3d4e5f6a7'
down_revision: Union[str, None] = 'a1b2c3d4e5f6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create project_content junction table and migrate data from content_items.project_id."""
    # Create junction table
    op.create_table(
        'project_content',
        sa.Column('project_id', postgresql.UUID(as_uuid=True), nullable=False, comment='Reference to project'),
        sa.Column('content_id', postgresql.UUID(as_uuid=True), nullable=False, comment='Reference to content item'),
        sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['content_id'], ['content_items.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('project_id', 'content_id')
    )

    # Index on content_id for reverse lookups (project_id is already covered by PK)
    op.create_index('idx_project_content_content_id', 'project_content', ['content_id'], unique=False)

    # Migrate existing data from content_items.project_id to junction table
    op.execute(
        """
        INSERT INTO project_content (project_id, content_id)
        SELECT project_id, id
        FROM content_items
        WHERE project_id IS NOT NULL
        """
    )

    # Drop the old project_id column, its index, and FK from content_items
    op.drop_index('idx_content_items_project_id', table_name='content_items')
    op.drop_constraint('fk_content_items_project_id_projects', 'content_items', type_='foreignkey')
    op.drop_column('content_items', 'project_id')


def downgrade() -> None:
    """Restore content_items.project_id and migrate data back."""
    # Re-add project_id column to content_items
    op.add_column(
        'content_items',
        sa.Column('project_id', postgresql.UUID(as_uuid=True), nullable=True, comment='Reference to project this content belongs to')
    )

    # Re-create FK and index
    op.create_foreign_key(
        'fk_content_items_project_id_projects',
        'content_items', 'projects',
        ['project_id'], ['id'],
        ondelete='SET NULL'
    )
    op.create_index('idx_content_items_project_id', 'content_items', ['project_id'], unique=False)

    # Migrate data back (pick one project per content item - use the first inserted)
    op.execute(
        """
        UPDATE content_items ci
        SET project_id = pc.project_id
        FROM (
            SELECT DISTINCT ON (content_id) content_id, project_id
            FROM project_content
            ORDER BY content_id, project_id
        ) pc
        WHERE ci.id = pc.content_id
        """
    )

    # Drop junction table
    op.drop_index('idx_project_content_content_id', table_name='project_content')
    op.drop_table('project_content')
