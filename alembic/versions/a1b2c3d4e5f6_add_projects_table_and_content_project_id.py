"""add projects table and content_items project_id

Revision ID: a1b2c3d4e5f6
Revises: 029bcafb7929
Create Date: 2026-03-23 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'a1b2c3d4e5f6'
down_revision: Union[str, None] = '029bcafb7929'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Create projects table
    op.create_table(
        'projects',
        sa.Column('id', postgresql.UUID(as_uuid=True), server_default=sa.text('gen_random_uuid()'), nullable=False, comment='Unique project ID'),
        sa.Column('user_id', sa.BigInteger(), nullable=False, comment='User who owns this project'),
        sa.Column('name', sa.String(length=255), nullable=False, comment='Project name'),
        sa.Column('description', sa.Text(), nullable=True, comment='Project description'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False, comment='Project creation timestamp'),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False, comment='Last update timestamp'),
        sa.ForeignKeyConstraint(['user_id'], ['users.user_id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )

    # Create indexes for projects
    op.create_index('idx_projects_user_id', 'projects', ['user_id'], unique=False)
    op.create_index('idx_projects_created_at', 'projects', [sa.text('created_at DESC')], unique=False)

    # Add project_id column to content_items
    op.add_column('content_items', sa.Column('project_id', postgresql.UUID(as_uuid=True), nullable=True, comment='Reference to project this content belongs to'))

    # Create foreign key constraint for project_id on content_items
    op.create_foreign_key('fk_content_items_project_id_projects', 'content_items', 'projects', ['project_id'], ['id'], ondelete='SET NULL')

    # Create index on content_items.project_id
    op.create_index('idx_content_items_project_id', 'content_items', ['project_id'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    # Drop project_id column and related constraints from content_items
    op.drop_index('idx_content_items_project_id', table_name='content_items')
    op.drop_constraint('fk_content_items_project_id_projects', 'content_items', type_='foreignkey')
    op.drop_column('content_items', 'project_id')

    # Drop indexes for projects
    op.drop_index('idx_projects_created_at', table_name='projects')
    op.drop_index('idx_projects_user_id', table_name='projects')

    # Drop projects table
    op.drop_table('projects')
