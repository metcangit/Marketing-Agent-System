"""saas users and sessions

Revision ID: 7e62a890d4b1
Revises: c4e82a9271f0
"""

from alembic import context, op
import sqlalchemy as sa

revision: str = "7e62a890d4b1"
down_revision: str | None = "c4e82a9271f0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if context.config.attributes.get("tenant_schema"):
        return
    op.create_table(
        "saas_users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(20), nullable=False, server_default="user"),
        sa.Column("tenant_schema", sa.String(63), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("email"),
        sa.UniqueConstraint("tenant_schema"),
        schema="public",
    )
    op.create_index("ix_saas_users_email", "saas_users", ["email"], unique=True, schema="public")
    op.create_table(
        "auth_sessions",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["user_id"], ["public.saas_users.id"], ondelete="CASCADE"),
        schema="public",
    )
    op.create_index("ix_auth_sessions_user_id", "auth_sessions", ["user_id"], schema="public")


def downgrade() -> None:
    if context.config.attributes.get("tenant_schema"):
        return
    op.drop_table("auth_sessions", schema="public")
    op.drop_table("saas_users", schema="public")
