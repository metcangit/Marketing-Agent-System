"""google_audits table

Revision ID: 82d071c835b9
Revises: 0e8ae934d2c6
Create Date: 2026-09-01 00:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "82d071c835b9"
down_revision: str | None = "0e8ae934d2c6"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "google_audits",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("website_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column("issues_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("robots_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("sitemap_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("indexing_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("pages_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "started_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["website_id"], ["websites.id"], ondelete="CASCADE"),
    )


def downgrade() -> None:
    op.drop_table("google_audits")
