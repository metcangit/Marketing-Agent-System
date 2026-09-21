"""twitter activities

Revision ID: a31db1c482f7
Revises: 561469859ac1
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a31db1c482f7"
down_revision: str | None = "561469859ac1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "twitter_activities",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "website_id",
            sa.Integer(),
            sa.ForeignKey("websites.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("event_id", sa.String(length=64), nullable=False),
        sa.Column("activity_type", sa.String(length=20), nullable=False),
        sa.Column("author_id", sa.String(length=32), nullable=True),
        sa.Column("author_username", sa.String(length=255), nullable=True),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="stored"),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("stored_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint(
            "website_id", "event_id", name="uq_twitter_activities_website_event"
        ),
    )


def downgrade() -> None:
    op.drop_table("twitter_activities")
