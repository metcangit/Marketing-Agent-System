"""twitter_posts table

Revision ID: 561469859ac1
Revises: 94a1f620c8d2
Create Date: 2026-09-15 00:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "561469859ac1"
down_revision: str | None = "94a1f620c8d2"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "twitter_posts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("website_id", sa.Integer(), nullable=False),
        sa.Column("post_id", sa.String(length=32), nullable=False),
        sa.Column("author_id", sa.String(length=32), nullable=True),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("matched_query", sa.String(length=512), nullable=True),
        sa.Column("is_relevant", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("relevance_reason", sa.Text(), nullable=True),
        sa.Column("relevance_confidence", sa.Float(), nullable=True),
        sa.Column("posted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "fetched_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.ForeignKeyConstraint(["website_id"], ["websites.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("website_id", "post_id", name="uq_twitter_posts_website_post_id"),
    )


def downgrade() -> None:
    op.drop_table("twitter_posts")
