"""add_issue_type_and_due_date_to_tickets

Revision ID: 1e5a7f4f3d20
Revises: 83f2d635ef3d
Create Date: 2026-03-15 22:20:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "1e5a7f4f3d20"
down_revision: Union[str, None] = "83f2d635ef3d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "generated_tickets",
        sa.Column("issue_type", sa.String(length=20), nullable=False, server_default="Story"),
    )
    op.add_column(
        "generated_tickets",
        sa.Column("due_date", sa.String(length=10), nullable=True),
    )
    op.alter_column("generated_tickets", "issue_type", server_default=None)


def downgrade() -> None:
    op.drop_column("generated_tickets", "due_date")
    op.drop_column("generated_tickets", "issue_type")
