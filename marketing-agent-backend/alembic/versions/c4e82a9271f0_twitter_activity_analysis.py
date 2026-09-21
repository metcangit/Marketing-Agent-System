"""twitter activity analysis and shipment tracking

Revision ID: c4e82a9271f0
Revises: a31db1c482f7
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c4e82a9271f0"
down_revision: str | None = "a31db1c482f7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("twitter_activities", sa.Column("intent", sa.String(50), nullable=True))
    op.add_column("twitter_activities", sa.Column("intent_confidence", sa.Float(), nullable=True))
    op.add_column("twitter_activities", sa.Column("awb_number", sa.String(64), nullable=True))
    op.add_column("twitter_activities", sa.Column("courier", sa.String(50), nullable=True))
    op.add_column("twitter_activities", sa.Column("tracking_status", sa.String(100), nullable=True))
    op.add_column("twitter_activities", sa.Column("tracking_json", sa.JSON(), nullable=True))
    op.add_column("twitter_activities", sa.Column("tracking_error", sa.Text(), nullable=True))
    op.add_column("twitter_activities", sa.Column("analyzed_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    for column in (
        "analyzed_at",
        "tracking_error",
        "tracking_json",
        "tracking_status",
        "courier",
        "awb_number",
        "intent_confidence",
        "intent",
    ):
        op.drop_column("twitter_activities", column)
