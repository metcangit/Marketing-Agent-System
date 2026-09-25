from datetime import datetime

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.auth import hash_password
from app.db import control_session
from app.models.saas_user import SaasUser
from app.tenancy import new_tenant_schema, provision_tenant

router = APIRouter(prefix="/admin", tags=["admin"])


class UserCreate(BaseModel):
    email: str
    full_name: str
    password: str


class AdminUserOut(BaseModel):
    id: int
    email: str
    full_name: str
    role: str
    tenant_schema: str | None
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


@router.get("/users", response_model=list[AdminUserOut])
def list_users() -> list[SaasUser]:
    db = control_session()
    try:
        return list(db.execute(select(SaasUser).order_by(SaasUser.created_at.desc())).scalars())
    finally:
        db.close()


@router.post("/users", response_model=AdminUserOut, status_code=201)
def create_user(request: UserCreate) -> SaasUser:
    email = request.email.strip().lower()
    full_name = request.full_name.strip()
    if "@" not in email or not full_name:
        raise HTTPException(status_code=400, detail="A valid email and full name are required")
    try:
        password_hash = hash_password(request.password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    db = control_session()
    try:
        if db.execute(select(SaasUser.id).where(SaasUser.email == email)).scalar_one_or_none():
            raise HTTPException(status_code=409, detail="Email already exists")
    finally:
        db.close()

    schema = new_tenant_schema()
    provision_tenant(schema)
    db = control_session()
    try:
        user = SaasUser(
            email=email,
            full_name=full_name,
            password_hash=password_hash,
            role="user",
            tenant_schema=schema,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Email already exists") from exc
    finally:
        db.close()
