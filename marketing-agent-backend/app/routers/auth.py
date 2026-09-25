from datetime import datetime

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select

from app.auth import create_session, revoke_session, verify_password
from app.db import control_session
from app.models.saas_user import SaasUser

router = APIRouter(prefix="/auth", tags=["auth"])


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


@router.get("/me", response_model=UserOut)
def me(request: Request) -> SaasUser:
    return request.state.user


@router.post("/logout", status_code=204)
def logout(request: Request) -> None:
    authorization = request.headers.get("authorization", "")
    token = authorization[7:].strip()
    db = control_session()
    try:
        revoke_session(db, token)
    finally:
        db.close()
