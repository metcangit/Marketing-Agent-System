from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError

from app.agent_access import AGENT_CATALOG, AGENT_KEYS
from app.auth import hash_password
from app.db import control_session
from app.models.saas_user import AuthSession, SaasUser
from app.models.subscription import SubscriptionPlan, SubscriptionPlanAgent, TenantSubscription
from app.models.tenant_agent import AgentUsageEvent, TenantAgentAssignment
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
    agents: list[dict] = Field(default_factory=list)
    current_subscription: dict | None = None
    subscription_history: list[dict] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class StatusUpdate(BaseModel):
    is_active: bool


class PlanWrite(BaseModel):
    name: str
    price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    currency: str = "USD"
    duration_days: int = Field(ge=1, le=3650)
    agent_keys: list[str] = Field(min_length=1)

    @field_validator("name")
    @classmethod
    def valid_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Plan name is required")
        return value

    @field_validator("currency")
    @classmethod
    def valid_currency(cls, value: str) -> str:
        value = value.strip().upper()
        if len(value) != 3 or not value.isalpha():
            raise ValueError("Currency must be a three-letter code")
        return value

    @field_validator("agent_keys")
    @classmethod
    def valid_agents(cls, value: list[str]) -> list[str]:
        keys = list(dict.fromkeys(value))
        if invalid := set(keys) - AGENT_KEYS:
            raise ValueError(f"Unknown agents: {', '.join(sorted(invalid))}")
        return keys


class SubscriptionAssign(BaseModel):
    plan_id: int


def _require_super_admin(request: Request) -> None:
    if request.state.user.role != "super_admin":
        raise HTTPException(status_code=403, detail="Super administrator access required")


def _subscription_payload(row: TenantSubscription) -> dict:
    effective_status = row.status
    if row.status == "active" and row.expires_at <= datetime.now(timezone.utc):
        effective_status = "expired"
    return {
        "id": row.id,
        "plan_id": row.plan_id,
        "plan_name": row.plan_name,
        "price": row.price,
        "currency": row.currency,
        "duration_days": row.duration_days,
        "agent_keys": row.agent_keys,
        "status": effective_status,
        "change_type": row.change_type,
        "starts_at": row.starts_at,
        "expires_at": row.expires_at,
        "ended_at": row.ended_at,
        "created_at": row.created_at,
    }


def _plan_payload(db, plan: SubscriptionPlan) -> dict:
    agent_keys = list(
        db.execute(
            select(SubscriptionPlanAgent.agent_key)
            .where(SubscriptionPlanAgent.plan_id == plan.id)
            .order_by(SubscriptionPlanAgent.agent_key)
        ).scalars()
    )
    return {
        "id": plan.id,
        "name": plan.name,
        "price": plan.price,
        "currency": plan.currency,
        "duration_days": plan.duration_days,
        "is_active": plan.is_active,
        "agent_keys": agent_keys,
        "created_at": plan.created_at,
        "updated_at": plan.updated_at,
    }


def _user_payload(db, user: SaasUser) -> dict:
    assignments = list(
        db.execute(
            select(TenantAgentAssignment).where(TenantAgentAssignment.tenant_user_id == user.id)
        ).scalars()
    )
    cutoff = datetime.now(timezone.utc) - timedelta(days=30)
    usage_rows = db.execute(
        select(
            AgentUsageEvent.agent_key,
            func.count(AgentUsageEvent.id),
            func.count(AgentUsageEvent.id).filter(AgentUsageEvent.created_at >= cutoff),
            func.max(AgentUsageEvent.created_at),
        )
        .where(AgentUsageEvent.tenant_user_id == user.id)
        .group_by(AgentUsageEvent.agent_key)
    ).all()
    usage = {
        row[0]: {"total": row[1], "last_30_days": row[2], "last_used_at": row[3]}
        for row in usage_rows
    }
    subscriptions = list(
        db.execute(
            select(TenantSubscription)
            .where(TenantSubscription.tenant_user_id == user.id)
            .order_by(TenantSubscription.created_at.desc(), TenantSubscription.id.desc())
        ).scalars()
    )
    current = next((row for row in subscriptions if row.status == "active"), None)
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "tenant_schema": user.tenant_schema,
        "is_active": user.is_active,
        "created_at": user.created_at,
        "agents": [
            {
                "key": row.agent_key,
                "is_active": row.is_active,
                "assigned_at": row.assigned_at,
                "updated_at": row.updated_at,
                "usage": usage.get(
                    row.agent_key,
                    {"total": 0, "last_30_days": 0, "last_used_at": None},
                ),
            }
            for row in assignments
        ],
        "current_subscription": _subscription_payload(current) if current else None,
        "subscription_history": [_subscription_payload(row) for row in subscriptions],
    }


@router.get("/users", response_model=list[AdminUserOut])
def list_users(request: Request) -> list[dict]:
    _require_super_admin(request)
    db = control_session()
    try:
        users = db.execute(select(SaasUser).order_by(SaasUser.created_at.desc())).scalars()
        return [_user_payload(db, user) for user in users]
    finally:
        db.close()


@router.get("/agents")
def list_agents(request: Request) -> tuple[dict, ...]:
    _require_super_admin(request)
    return AGENT_CATALOG


@router.get("/plans")
def list_plans(request: Request) -> list[dict]:
    _require_super_admin(request)
    db = control_session()
    try:
        plans = db.execute(
            select(SubscriptionPlan).order_by(SubscriptionPlan.created_at.desc())
        ).scalars()
        return [_plan_payload(db, plan) for plan in plans]
    finally:
        db.close()


@router.post("/plans", status_code=201)
def create_plan(payload: PlanWrite, request: Request) -> dict:
    _require_super_admin(request)
    db = control_session()
    try:
        plan = SubscriptionPlan(
            name=payload.name,
            price=payload.price,
            currency=payload.currency,
            duration_days=payload.duration_days,
        )
        db.add(plan)
        db.flush()
        db.add_all(
            [SubscriptionPlanAgent(plan_id=plan.id, agent_key=key) for key in payload.agent_keys]
        )
        db.commit()
        db.refresh(plan)
        return _plan_payload(db, plan)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="A plan with this name already exists") from exc
    finally:
        db.close()


@router.put("/plans/{plan_id}")
def update_plan(plan_id: int, payload: PlanWrite, request: Request) -> dict:
    _require_super_admin(request)
    db = control_session()
    try:
        plan = db.get(SubscriptionPlan, plan_id)
        if plan is None:
            raise HTTPException(status_code=404, detail="Plan not found")
        plan.name = payload.name
        plan.price = payload.price
        plan.currency = payload.currency
        plan.duration_days = payload.duration_days
        plan.updated_at = datetime.now(timezone.utc)
        db.execute(delete(SubscriptionPlanAgent).where(SubscriptionPlanAgent.plan_id == plan_id))
        db.add_all(
            [SubscriptionPlanAgent(plan_id=plan.id, agent_key=key) for key in payload.agent_keys]
        )
        db.commit()
        return _plan_payload(db, plan)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="A plan with this name already exists") from exc
    finally:
        db.close()


@router.patch("/plans/{plan_id}/status")
def set_plan_status(plan_id: int, payload: StatusUpdate, request: Request) -> dict:
    _require_super_admin(request)
    db = control_session()
    try:
        plan = db.get(SubscriptionPlan, plan_id)
        if plan is None:
            raise HTTPException(status_code=404, detail="Plan not found")
        plan.is_active = payload.is_active
        plan.updated_at = datetime.now(timezone.utc)
        db.commit()
        return _plan_payload(db, plan)
    finally:
        db.close()


@router.get("/users/{user_id}", response_model=AdminUserOut)
def get_user(user_id: int, request: Request) -> dict:
    _require_super_admin(request)
    db = control_session()
    try:
        user = db.get(SaasUser, user_id)
        if user is None:
            raise HTTPException(status_code=404, detail="User not found")
        return _user_payload(db, user)
    finally:
        db.close()


@router.post("/users", response_model=AdminUserOut, status_code=201)
def create_user(payload: UserCreate, request: Request) -> dict:
    _require_super_admin(request)
    email = payload.email.strip().lower()
    full_name = payload.full_name.strip()
    if "@" not in email or not full_name:
        raise HTTPException(status_code=400, detail="A valid email and full name are required")
    try:
        password_hash = hash_password(payload.password)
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
        return _user_payload(db, user)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Email already exists") from exc
    finally:
        db.close()


def _tenant_user(db, user_id: int) -> SaasUser:
    user = db.get(SaasUser, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    if not user.tenant_schema:
        raise HTTPException(status_code=400, detail="Agents can only be assigned to tenant users")
    return user


@router.post("/users/{user_id}/subscription", response_model=AdminUserOut)
def assign_subscription(
    user_id: int, payload: SubscriptionAssign, request: Request
) -> dict:
    _require_super_admin(request)
    db = control_session()
    try:
        user = _tenant_user(db, user_id)
        plan = db.get(SubscriptionPlan, payload.plan_id)
        if plan is None or not plan.is_active:
            raise HTTPException(status_code=400, detail="Choose an active subscription plan")
        agent_keys = list(
            db.execute(
                select(SubscriptionPlanAgent.agent_key).where(
                    SubscriptionPlanAgent.plan_id == plan.id
                )
            ).scalars()
        )
        if not agent_keys:
            raise HTTPException(status_code=400, detail="The plan does not include any agents")

        now = datetime.now(timezone.utc)
        current = db.execute(
            select(TenantSubscription)
            .where(
                TenantSubscription.tenant_user_id == user_id,
                TenantSubscription.status == "active",
            )
            .order_by(TenantSubscription.id.desc())
            .with_for_update()
        ).scalars().first()
        has_history = db.execute(
            select(TenantSubscription.id)
            .where(TenantSubscription.tenant_user_id == user_id)
            .limit(1)
        ).first()
        change_type = "assigned"
        if current:
            change_type = "renewed" if current.plan_id == plan.id else "changed"
            current.status = "replaced"
            current.ended_at = now
        elif has_history:
            change_type = "changed"

        db.add(
            TenantSubscription(
                tenant_user_id=user_id,
                plan_id=plan.id,
                plan_name=plan.name,
                price=plan.price,
                currency=plan.currency,
                duration_days=plan.duration_days,
                agent_keys=agent_keys,
                status="active",
                change_type=change_type,
                starts_at=now,
                expires_at=now + timedelta(days=plan.duration_days),
                assigned_by_user_id=request.state.user.id,
            )
        )
        db.execute(
            delete(TenantAgentAssignment).where(
                TenantAgentAssignment.tenant_user_id == user_id
            )
        )
        db.add_all(
            [
                TenantAgentAssignment(tenant_user_id=user_id, agent_key=agent_key)
                for agent_key in agent_keys
            ]
        )
        db.commit()
        return _user_payload(db, user)
    finally:
        db.close()


@router.put("/users/{user_id}/agents/{agent_key}", response_model=AdminUserOut)
def assign_agent(user_id: int, agent_key: str, request: Request) -> dict:
    _require_super_admin(request)
    if agent_key not in AGENT_KEYS:
        raise HTTPException(status_code=404, detail="Agent not found")
    db = control_session()
    try:
        user = _tenant_user(db, user_id)
        assignment = db.execute(
            select(TenantAgentAssignment).where(
                TenantAgentAssignment.tenant_user_id == user_id,
                TenantAgentAssignment.agent_key == agent_key,
            )
        ).scalar_one_or_none()
        now = datetime.now(timezone.utc)
        if assignment:
            assignment.is_active = True
            assignment.updated_at = now
        else:
            db.add(TenantAgentAssignment(tenant_user_id=user_id, agent_key=agent_key))
        db.commit()
        return _user_payload(db, user)
    finally:
        db.close()


@router.patch("/users/{user_id}/agents/{agent_key}", response_model=AdminUserOut)
def set_agent_status(
    user_id: int, agent_key: str, payload: StatusUpdate, request: Request
) -> dict:
    _require_super_admin(request)
    db = control_session()
    try:
        user = _tenant_user(db, user_id)
        assignment = db.execute(
            select(TenantAgentAssignment).where(
                TenantAgentAssignment.tenant_user_id == user_id,
                TenantAgentAssignment.agent_key == agent_key,
            )
        ).scalar_one_or_none()
        if assignment is None:
            raise HTTPException(status_code=404, detail="Agent is not assigned")
        assignment.is_active = payload.is_active
        assignment.updated_at = datetime.now(timezone.utc)
        db.commit()
        return _user_payload(db, user)
    finally:
        db.close()


@router.delete("/users/{user_id}/agents/{agent_key}", response_model=AdminUserOut)
def remove_agent(user_id: int, agent_key: str, request: Request) -> dict:
    _require_super_admin(request)
    db = control_session()
    try:
        user = _tenant_user(db, user_id)
        assignment = db.execute(
            select(TenantAgentAssignment).where(
                TenantAgentAssignment.tenant_user_id == user_id,
                TenantAgentAssignment.agent_key == agent_key,
            )
        ).scalar_one_or_none()
        if assignment is None:
            raise HTTPException(status_code=404, detail="Agent is not assigned")
        db.delete(assignment)
        db.commit()
        return _user_payload(db, user)
    finally:
        db.close()


@router.patch("/users/{user_id}/status", response_model=AdminUserOut)
def set_user_status(user_id: int, payload: StatusUpdate, request: Request) -> dict:
    _require_super_admin(request)
    if request.state.user.id == user_id and not payload.is_active:
        raise HTTPException(status_code=400, detail="You cannot deactivate your own account")
    db = control_session()
    try:
        user = db.get(SaasUser, user_id)
        if user is None:
            raise HTTPException(status_code=404, detail="User not found")
        user.is_active = payload.is_active
        if not payload.is_active:
            db.execute(delete(AuthSession).where(AuthSession.user_id == user_id))
        db.commit()
        return _user_payload(db, user)
    finally:
        db.close()
