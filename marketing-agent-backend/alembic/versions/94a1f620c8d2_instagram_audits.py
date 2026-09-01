"""instagram_audits table

Revision ID: 94a1f620c8d2
Revises: 82d071c835b9
Create Date: 2026-09-01 00:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "94a1f620c8d2"
down_revision: str | None = "82d071c835b9"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "instagram_audits",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("website_id", sa.Integer(), nullable=False),
        sa.Column("instagram_account_id", sa.String(length=255), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column("report_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("posts_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("comments_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("messages_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("flagged_comments_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "started_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["website_id"], ["websites.id"], ondelete="CASCADE"),
    )


def downgrade() -> None:
    op.drop_table("instagram_audits")
