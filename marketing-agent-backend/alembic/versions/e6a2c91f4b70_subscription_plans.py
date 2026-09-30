"""subscription plans and tenant subscription history

Revision ID: e6a2c91f4b70
Revises: d7f4a21c8e30
"""

from alembic import context, op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "e6a2c91f4b70"
down_revision: str | None = "d7f4a21c8e30"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if context.config.attributes.get("tenant_schema"):
        return

    op.create_table(
        "subscription_plans",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False, unique=True),
        sa.Column("price", sa.Numeric(12, 2), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("duration_days", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        schema="public",
    )
    op.create_table(
        "subscription_plan_agents",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("plan_id", sa.Integer(), nullable=False),
        sa.Column("agent_key", sa.String(50), nullable=False),
        sa.ForeignKeyConstraint(["plan_id"], ["public.subscription_plans.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("plan_id", "agent_key", name="uq_subscription_plan_agent"),
        schema="public",
    )
    op.create_index("ix_subscription_plan_agents_plan_id", "subscription_plan_agents", ["plan_id"], schema="public")
    op.create_table(
        "tenant_subscriptions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tenant_user_id", sa.Integer(), nullable=False),
        sa.Column("plan_id", sa.Integer(), nullable=True),
        sa.Column("plan_name", sa.String(100), nullable=False),
        sa.Column("price", sa.Numeric(12, 2), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("duration_days", sa.Integer(), nullable=False),
        sa.Column("agent_keys", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("change_type", sa.String(20), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("assigned_by_user_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["tenant_user_id"], ["public.saas_users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["plan_id"], ["public.subscription_plans.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["assigned_by_user_id"], ["public.saas_users.id"], ondelete="SET NULL"),
        schema="public",
    )
    op.create_index("ix_tenant_subscriptions_tenant_user_id", "tenant_subscriptions", ["tenant_user_id"], schema="public")
    op.create_index("ix_tenant_subscriptions_expires_at", "tenant_subscriptions", ["expires_at"], schema="public")
    op.create_index(
        "uq_tenant_subscriptions_active",
        "tenant_subscriptions",
        ["tenant_user_id"],
        unique=True,
        schema="public",
        postgresql_where=sa.text("status = 'active'"),
    )


def downgrade() -> None:
    if context.config.attributes.get("tenant_schema"):
        return
    op.drop_table("tenant_subscriptions", schema="public")
    op.drop_table("subscription_plan_agents", schema="public")
    op.drop_table("subscription_plans", schema="public")
