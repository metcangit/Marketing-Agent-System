"""password reset tokens

Revision ID: b3d1e6c45a92
Revises: 93a4f2d71c80
"""

from alembic import context, op
import sqlalchemy as sa

revision: str = "b3d1e6c45a92"
down_revision: str | None = "93a4f2d71c80"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if context.config.attributes.get("tenant_schema"):
        return
    op.create_table(
        "password_reset_tokens",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["user_id"], ["public.saas_users.id"], ondelete="CASCADE"),
        schema="public",
    )
    op.create_index(
        "ix_password_reset_tokens_user_id",
        "password_reset_tokens",
        ["user_id"],
        schema="public",
    )


def downgrade() -> None:
    if context.config.attributes.get("tenant_schema"):
        return
    op.drop_table("password_reset_tokens", schema="public")
