"""tenant integration credentials

Revision ID: 93a4f2d71c80
Revises: 7e62a890d4b1
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "93a4f2d71c80"
down_revision: str | None = "7e62a890d4b1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "integration_credentials",
        sa.Column("provider", sa.String(30), primary_key=True),
        sa.Column("credentials_encrypted", sa.Text(), nullable=False),
        sa.Column("metadata_json", postgresql.JSONB(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("integration_credentials")
