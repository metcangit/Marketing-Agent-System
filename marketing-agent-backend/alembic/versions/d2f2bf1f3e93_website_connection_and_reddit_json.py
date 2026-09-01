"""website connection fields and reddit_json

Revision ID: d2f2bf1f3e93
Revises: 17d33434e666
Create Date: 2026-08-24 00:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d2f2bf1f3e93"
down_revision: str | None = "17d33434e666"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("websites", sa.Column("access_token_encrypted", sa.String(length=512), nullable=True))
    op.add_column(
        "websites",
        sa.Column(
            "connection_status", sa.String(length=20), nullable=False, server_default="disconnected"
        ),
    )
    op.add_column(
        "audit_runs",
        sa.Column("reddit_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("audit_runs", "reddit_json")
    op.drop_column("websites", "connection_status")
    op.drop_column("websites", "access_token_encrypted")
