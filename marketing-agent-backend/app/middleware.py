import logging
from datetime import datetime, timezone

from fastapi import Request
from fastapi.responses import JSONResponse
from sqlalchemy import select

from app.agent_access import agent_key_for_path, records_agent_usage
from app.auth import authenticate_session
from app.db import control_session, tenant_schema_context, user_id_context
from app.models.tenant_agent import AgentUsageEvent, TenantAgentAssignment
from app.models.subscription import TenantSubscription

logger = logging.getLogger(__name__)

PUBLIC_PATHS = {
    "/health",
    "/auth/login",
    "/auth/forgot-password",
    "/auth/reset-password",
    "/docs",
    "/openapi.json",
    "/redoc",
}
PUBLIC_PREFIXES = ("/webhooks/", "/generated-images/")


async def tenant_auth_middleware(request: Request, call_next):
    path = request.url.path
    if path in PUBLIC_PATHS or path.startswith(PUBLIC_PREFIXES):
        return await call_next(request)

    authorization = request.headers.get("authorization", "")
    token = authorization[7:].strip() if authorization.lower().startswith("bearer ") else ""
    if not token:
        return JSONResponse({"detail": "Authentication required"}, status_code=401)

    db = control_session()
    try:
        user = authenticate_session(db, token)
    finally:
        db.close()
    if user is None:
        return JSONResponse({"detail": "Invalid or expired session"}, status_code=401)
    if path.startswith("/admin/") and user.role not in {"admin", "super_admin"}:
        return JSONResponse({"detail": "Administrator access required"}, status_code=403)
    if user.role not in {"admin", "super_admin"} and not user.tenant_schema:
        return JSONResponse({"detail": "User has no tenant schema"}, status_code=403)

    agent_key = agent_key_for_path(path) if user.tenant_schema else None
    if agent_key:
        db = control_session()
        try:
            subscription_expires_at = db.execute(
                select(TenantSubscription.expires_at)
                .where(
                    TenantSubscription.tenant_user_id == user.id,
                    TenantSubscription.status == "active",
                )
                .order_by(TenantSubscription.id.desc())
                .limit(1)
            ).scalar_one_or_none()
            assignment = db.execute(
                select(TenantAgentAssignment.id).where(
                    TenantAgentAssignment.tenant_user_id == user.id,
                    TenantAgentAssignment.agent_key == agent_key,
                    TenantAgentAssignment.is_active.is_(True),
                )
            ).scalar_one_or_none()
        finally:
            db.close()
        if subscription_expires_at and subscription_expires_at <= datetime.now(timezone.utc):
            return JSONResponse({"detail": "Your subscription has expired"}, status_code=403)
        if assignment is None:
            return JSONResponse(
                {"detail": "This agent is not active for your account"}, status_code=403
            )

    request.state.user = user
    schema_token = tenant_schema_context.set(user.tenant_schema)
    user_token = user_id_context.set(user.id)
    try:
        response = await call_next(request)
    finally:
        tenant_schema_context.reset(schema_token)
        user_id_context.reset(user_token)

    if agent_key and records_agent_usage(request.method, path):
        db = control_session()
        try:
            db.add(
                AgentUsageEvent(
                    tenant_user_id=user.id,
                    agent_key=agent_key,
                    endpoint=path,
                    status_code=response.status_code,
                )
            )
            db.commit()
        except Exception:
            db.rollback()
            logger.exception("Could not record %s usage for user id %s", agent_key, user.id)
        finally:
            db.close()
    return response
