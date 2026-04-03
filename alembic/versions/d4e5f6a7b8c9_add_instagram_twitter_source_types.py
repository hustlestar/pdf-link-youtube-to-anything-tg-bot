"""add instagram and twitter source types and storage_states table

Revision ID: d4e5f6a7b8c9
Revises: c3d4e5f6a7b8
Create Date: 2026-03-27 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'd4e5f6a7b8c9'
down_revision: Union[str, None] = 'c3d4e5f6a7b8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add instagram/twitter to source_type_enum and create storage_states table."""
    # Add new values to source_type_enum
    op.execute("ALTER TYPE source_type_enum ADD VALUE IF NOT EXISTS 'instagram'")
    op.execute("ALTER TYPE source_type_enum ADD VALUE IF NOT EXISTS 'twitter'")

    # Create storage_states table for Playwright cookie/session management
    op.create_table(
        'storage_states',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False, comment='Unique storage state ID'),
        sa.Column('data', postgresql.JSONB(), nullable=False, comment='Playwright storage state data (cookies, localStorage, etc.)'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('true'), comment='Whether this storage state is currently usable'),
        sa.Column('last_used_at', sa.DateTime(timezone=True), nullable=True, comment='Last time this storage state was used'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False, comment='Storage state creation timestamp'),
        sa.PrimaryKeyConstraint('id')
    )

    # Index on is_active for quick lookup of available states
    op.create_index('idx_storage_states_is_active', 'storage_states', ['is_active'], unique=False)


def downgrade() -> None:
    """Drop storage_states table. Note: PostgreSQL cannot easily remove enum values."""
    op.drop_index('idx_storage_states_is_active', table_name='storage_states')
    op.drop_table('storage_states')
    # Note: PostgreSQL does not support removing individual values from an enum type.
    # The 'instagram' and 'twitter' values will remain in source_type_enum.
    # To fully remove them, you would need to recreate the enum type, which is
    # complex and risky. This is an accepted limitation.
