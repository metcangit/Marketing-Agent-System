"""conversations and support_config

Revision ID: 17d33434e666
Revises: fb793006b61a
Create Date: 2026-08-24 00:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "17d33434e666"
down_revision: str | None = "fb793006b61a"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "conversations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("contact_id", sa.String(length=255), nullable=False),
        sa.Column("source", sa.String(length=50), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )

    op.create_table(
        "support_config",
        sa.Column("client_id", sa.Integer(), primary_key=True),
        sa.Column("knowledge_base_doc", sa.Text(), nullable=True),
        sa.Column("tone_instructions", sa.Text(), nullable=True),
        sa.Column(
            "confidence_threshold", sa.Float(), nullable=False, server_default="0.8"
        ),
        sa.ForeignKeyConstraint(["client_id"], ["clients.id"], ondelete="CASCADE"),
    )


def downgrade() -> None:
    op.drop_table("support_config")
    op.drop_table("conversations")
