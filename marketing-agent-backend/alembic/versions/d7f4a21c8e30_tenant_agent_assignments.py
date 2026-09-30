"""tenant agent assignments and usage

Revision ID: d7f4a21c8e30
Revises: b3d1e6c45a92
"""

from alembic import context, op
import sqlalchemy as sa

revision: str = "d7f4a21c8e30"
down_revision: str | None = "b3d1e6c45a92"
branch_labels = None
depends_on = None

AGENT_KEYS = (
    "site_audit",
    "brand_competitor",
    "google_audit",
    "instagram",
    "reddit",
    "twitter",
    "blog_writer",
)


def upgrade() -> None:
    if context.config.attributes.get("tenant_schema"):
        return

    op.create_table(
        "tenant_agent_assignments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tenant_user_id", sa.Integer(), nullable=False),
        sa.Column("agent_key", sa.String(50), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["tenant_user_id"], ["public.saas_users.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("tenant_user_id", "agent_key", name="uq_tenant_agent_assignment"),
        schema="public",
    )
    op.create_index(
        "ix_tenant_agent_assignments_tenant_user_id",
        "tenant_agent_assignments",
        ["tenant_user_id"],
        schema="public",
    )
    op.create_table(
        "agent_usage_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tenant_user_id", sa.Integer(), nullable=False),
        sa.Column("agent_key", sa.String(50), nullable=False),
        sa.Column("endpoint", sa.String(255), nullable=False),
        sa.Column("status_code", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["tenant_user_id"], ["public.saas_users.id"], ondelete="CASCADE"),
        schema="public",
    )
    op.create_index("ix_agent_usage_events_tenant_user_id", "agent_usage_events", ["tenant_user_id"], schema="public")
    op.create_index("ix_agent_usage_events_agent_key", "agent_usage_events", ["agent_key"], schema="public")
    op.create_index("ix_agent_usage_events_created_at", "agent_usage_events", ["created_at"], schema="public")

    users = sa.table("saas_users", sa.column("id", sa.Integer), sa.column("role", sa.String), sa.column("tenant_schema", sa.String), schema="public")
    assignments = sa.table("tenant_agent_assignments", sa.column("tenant_user_id", sa.Integer), sa.column("agent_key", sa.String), sa.column("is_active", sa.Boolean), schema="public")
    connection = op.get_bind()
    tenant_ids = connection.execute(sa.select(users.c.id).where(users.c.tenant_schema.is_not(None))).scalars()
    seed_rows = [
        {"tenant_user_id": tenant_id, "agent_key": agent_key, "is_active": True}
        for tenant_id in tenant_ids
        for agent_key in AGENT_KEYS
    ]
    if seed_rows:
        op.bulk_insert(assignments, seed_rows)
def downgrade() -> None:
    if context.config.attributes.get("tenant_schema"):
        return
    op.drop_table("agent_usage_events", schema="public")
    op.drop_table("tenant_agent_assignments", schema="public")
