"""add auth columns to users table

Revision ID: c3d4e5f6a7b8
Revises: b2c3d4e5f6a7
Create Date: 2026-03-25 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c3d4e5f6a7b8'
down_revision: Union[str, None] = 'b2c3d4e5f6a7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add apple_id, email, and display_name columns to users table."""
    # Add apple_id column (nullable, unique) for Apple Sign In users
    op.add_column('users',
        sa.Column('apple_id', sa.String(length=255), nullable=True,
                  comment='Apple Sign In user ID'))

    # Add unique constraint on apple_id
    op.create_index('idx_users_apple_id', 'users', ['apple_id'], unique=True)

    # Add email column (nullable) for users who sign in via Apple
    op.add_column('users',
        sa.Column('email', sa.String(length=255), nullable=True,
                  comment='User email from Apple Sign In'))

    # Add display_name column (nullable) for Apple Sign In display name
    op.add_column('users',
        sa.Column('display_name', sa.String(length=255), nullable=True,
                  comment='User display name from Apple Sign In'))


def downgrade() -> None:
    """Remove auth columns from users table."""
    op.drop_index('idx_users_apple_id', table_name='users')
    op.drop_column('users', 'display_name')
    op.drop_column('users', 'email')
    op.drop_column('users', 'apple_id')
