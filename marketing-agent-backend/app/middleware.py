from fastapi import Request
from fastapi.responses import JSONResponse

from app.auth import authenticate_session
from app.db import control_session, tenant_schema_context, user_id_context

PUBLIC_PATHS = {"/health", "/auth/login", "/docs", "/openapi.json", "/redoc"}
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
    if path.startswith("/admin/") and user.role != "admin":
        return JSONResponse({"detail": "Administrator access required"}, status_code=403)
    if user.role != "admin" and not user.tenant_schema:
        return JSONResponse({"detail": "User has no tenant schema"}, status_code=403)

    request.state.user = user
    schema_token = tenant_schema_context.set(user.tenant_schema)
    user_token = user_id_context.set(user.id)
    try:
        return await call_next(request)
    finally:
        tenant_schema_context.reset(schema_token)
        user_id_context.reset(user_token)
