from datetime import datetime, timedelta, timezone
import logging
import secrets

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import delete, select

from app.auth import create_session, hash_password, revoke_session, token_hash, verify_password
from app.db import control_session
from app.email_service import send_password_reset_email
from app.models.saas_user import AuthSession, PasswordResetToken, SaasUser
from app.models.tenant_agent import TenantAgentAssignment

router = APIRouter(prefix="/auth", tags=["auth"])
logger = logging.getLogger(__name__)


class LoginRequest(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    role: str
    tenant_schema: str | None

    model_config = {"from_attributes": True}


class LoginResponse(BaseModel):
    token: str
    user: UserOut


class ForgotPasswordRequest(BaseModel):
    email: str


class ResetPasswordRequest(BaseModel):
    token: str
    password: str


@router.post("/login", response_model=LoginResponse)
def login(request: LoginRequest) -> LoginResponse:
    db = control_session()
    try:
        user = db.execute(
            select(SaasUser).where(SaasUser.email == request.email.strip().lower())
        ).scalar_one_or_none()
        if user is None or not user.is_active or not verify_password(request.password, user.password_hash):
            raise HTTPException(status_code=401, detail="Invalid email or password")
        token = create_session(db, user)
        return LoginResponse(token=token, user=UserOut.model_validate(user))
    finally:
        db.close()


@router.post("/forgot-password", status_code=202)
def forgot_password(request: ForgotPasswordRequest) -> dict:
    generic_response = {
        "message": "If an active account matches that email, a reset link has been sent."
    }
    db = control_session()
    try:
        user = db.execute(
            select(SaasUser).where(
                SaasUser.email == request.email.strip().lower(),
                SaasUser.is_active.is_(True),
            )
        ).scalar_one_or_none()
        if user is None:
            return generic_response

        now = datetime.now(timezone.utc)
        recent = db.execute(
            select(PasswordResetToken.token_hash).where(
                PasswordResetToken.user_id == user.id,
                PasswordResetToken.used_at.is_(None),
                PasswordResetToken.created_at > now - timedelta(seconds=60),
            )
        ).first()
        if recent:
            return generic_response

        raw_token = secrets.token_urlsafe(48)
        db.execute(
            delete(PasswordResetToken).where(PasswordResetToken.user_id == user.id)
        )
        db.add(
            PasswordResetToken(
                token_hash=token_hash(raw_token),
                user_id=user.id,
                expires_at=now + timedelta(minutes=30),
            )
        )
        db.commit()
        try:
            send_password_reset_email(user.email, user.full_name, raw_token)
        except Exception:
            logger.exception("Could not send password reset email for user id %s", user.id)
        return generic_response
    finally:
        db.close()


@router.post("/reset-password")
def reset_password(request: ResetPasswordRequest) -> dict:
    try:
        password_hash = hash_password(request.password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    now = datetime.now(timezone.utc)
    db = control_session()
    try:
        reset = db.execute(
            select(PasswordResetToken).where(
                PasswordResetToken.token_hash == token_hash(request.token),
                PasswordResetToken.used_at.is_(None),
                PasswordResetToken.expires_at > now,
            ).with_for_update()
        ).scalar_one_or_none()
        if reset is None:
            raise HTTPException(status_code=400, detail="Reset link is invalid or has expired")
        user = db.get(SaasUser, reset.user_id)
        if user is None or not user.is_active:
            raise HTTPException(status_code=400, detail="Reset link is invalid or has expired")

        user.password_hash = password_hash
        reset.used_at = now
        db.execute(delete(AuthSession).where(AuthSession.user_id == user.id))
        db.commit()
        return {"message": "Password updated. You can now sign in."}
    finally:
        db.close()


@router.get("/me", response_model=UserOut)
def me(request: Request) -> SaasUser:
    return request.state.user


@router.get("/agents", response_model=list[str])
def active_agents(request: Request) -> list[str]:
    if not request.state.user.tenant_schema:
        return []
    db = control_session()
    try:
        return list(
            db.execute(
                select(TenantAgentAssignment.agent_key)
                .where(
                    TenantAgentAssignment.tenant_user_id == request.state.user.id,
                    TenantAgentAssignment.is_active.is_(True),
                )
                .order_by(TenantAgentAssignment.agent_key)
            ).scalars()
        )
    finally:
        db.close()


@router.post("/logout", status_code=204)
def logout(request: Request) -> None:
    authorization = request.headers.get("authorization", "")
    token = authorization[7:].strip()
    db = control_session()
    try:
        revoke_session(db, token)
    finally:
        db.close()
