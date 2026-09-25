from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import ApprovalQueue, AuditLog, AuditRun, Client, GoogleAudit, InstagramAudit, Website
from app.models.approval_queue import ApprovalStatus

router = APIRouter(tags=["dashboard"])


def _client(db: Session, client_id: int | None) -> dict | None:
    if client_id is None:
        return None
    client = db.get(Client, client_id)
    return {"id": client.id, "name": client.name} if client else None


def _audit(run: AuditRun) -> dict:
    return {
        "id": run.id,
        "website_id": run.website_id,
        "status": run.status,
        "score": run.score,
        "issues_json": run.issues_json,
        "competitor_gaps_json": run.competitor_gaps_json,
        "reddit_json": run.reddit_json,
        "started_at": run.started_at,
        "completed_at": run.completed_at,
    }


def _google(audit: GoogleAudit) -> dict:
    return {column.name: getattr(audit, column.name) for column in audit.__table__.columns}


def _website(db: Session, website: Website, *, detail: bool = False) -> dict:
    runs = list(
        db.execute(
            select(AuditRun)
            .where(AuditRun.website_id == website.id)
            .order_by(AuditRun.started_at.desc())
            .limit(5 if detail else 1)
        ).scalars()
    )
    payload = {
        "id": website.id,
        "client_id": website.client_id,
        "url": website.url,
        "cms_type": website.cms_type,
        "wp_username": website.wp_username,
        "connection_status": website.connection_status,
        "created_at": website.created_at,
        "client": _client(db, website.client_id),
        "audit_runs": [_audit(run) for run in runs],
    }
    if detail:
        audits = db.execute(
            select(GoogleAudit)
            .where(GoogleAudit.website_id == website.id)
            .order_by(GoogleAudit.started_at.desc())
        ).scalars()
        payload["google_audits"] = [_google(audit) for audit in audits]
        instagram_audits = db.execute(
            select(InstagramAudit)
            .where(InstagramAudit.website_id == website.id)
            .order_by(InstagramAudit.started_at.desc())
        ).scalars()
        payload["instagram_audits"] = [
            {column.name: getattr(audit, column.name) for column in audit.__table__.columns}
            for audit in instagram_audits
        ]
    return payload


@router.get("/clients")
def list_clients(db: Session = Depends(get_db)) -> list[dict]:
    clients = db.execute(select(Client).order_by(Client.name)).scalars()
    return [{"id": client.id, "name": client.name} for client in clients]


@router.get("/websites")
def list_websites(db: Session = Depends(get_db)) -> list[dict]:
    websites = db.execute(select(Website).order_by(Website.created_at.desc())).scalars()
    return [_website(db, website) for website in websites]


@router.get("/websites/{website_id}")
def get_website(website_id: int, db: Session = Depends(get_db)) -> dict:
    website = db.get(Website, website_id)
    if website is None:
        raise HTTPException(status_code=404, detail="Website not found")
    return _website(db, website, detail=True)


@router.get("/approvals")
def list_approvals(status: str = "pending", db: Session = Depends(get_db)) -> list[dict]:
    query = select(ApprovalQueue).order_by(ApprovalQueue.created_at.asc())
    if status:
        query = query.where(ApprovalQueue.status == status)
    rows = db.execute(query).scalars()
    return [
        {
            "id": row.id,
            "agent_name": row.agent_name,
            "client_id": row.client_id,
            "client": _client(db, row.client_id),
            "payload_json": row.payload_json,
            "status": row.status.value,
            "created_at": row.created_at,
            "resolved_at": row.resolved_at,
        }
        for row in rows
    ]


class ApprovalUpdate(BaseModel):
    action: str


@router.post("/approvals/{approval_id}")
def update_approval(
    approval_id: int, payload: ApprovalUpdate, request: Request, db: Session = Depends(get_db)
) -> dict:
    if payload.action not in {"approve", "reject"}:
        raise HTTPException(status_code=400, detail="Action must be approve or reject")
    row = db.get(ApprovalQueue, approval_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Approval not found")
    row.status = ApprovalStatus.APPROVED if payload.action == "approve" else ApprovalStatus.REJECTED
    row.resolved_at = datetime.now(timezone.utc)
    db.commit()
    return {"id": row.id, "status": row.status.value, "resolved_at": row.resolved_at}


@router.get("/audit-log")
def list_audit_log(agent_name: str | None = None, db: Session = Depends(get_db)) -> dict:
    query = select(AuditLog).order_by(AuditLog.created_at.desc()).limit(100)
    if agent_name:
        query = query.where(AuditLog.agent_name == agent_name)
    entries = list(db.execute(query).scalars())
    names = list(
        db.execute(select(AuditLog.agent_name).distinct().order_by(AuditLog.agent_name)).scalars()
    )
    return {
        "entries": [
            {
                "id": row.id,
                "agent_name": row.agent_name,
                "client": _client(db, row.client_id),
                "status": row.status,
                "approved_by": row.approved_by,
                "created_at": row.created_at,
            }
            for row in entries
        ],
        "agent_names": names,
    }


class CompetitorUpdate(BaseModel):
    domain: str
    confirmed: bool


@router.post("/audit-runs/{run_id}/competitors")
def update_competitor(run_id: int, payload: CompetitorUpdate, db: Session = Depends(get_db)) -> dict:
    run = db.get(AuditRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Audit run not found")
    gaps = run.competitor_gaps_json if isinstance(run.competitor_gaps_json, list) else []
    found = False
    updated = []
    for gap in gaps:
        if isinstance(gap, dict) and gap.get("domain") == payload.domain:
            gap = {**gap, "confirmed": payload.confirmed}
            found = True
        updated.append(gap)
    if not found:
        raise HTTPException(status_code=404, detail="Domain not found in competitor gaps")
    run.competitor_gaps_json = updated
    db.commit()
    return _audit(run)
