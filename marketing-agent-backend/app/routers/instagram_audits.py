from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.integrations import instagram_client
from app.integration_credentials import load_tenant_credentials
from app.models import InstagramAudit, Website
from app.orchestrator.instagram_audit_runner import run_instagram_audit

router = APIRouter(tags=["instagram-audits"])


class InstagramAuditStart(BaseModel):
    instagram_account_id: str | None = None


class InstagramAuditOut(BaseModel):
    id: int
    website_id: int
    instagram_account_id: str | None
    status: str
    score: float | None
    report_json: dict | None
    posts_json: list | None
    comments_json: list | None
    messages_json: list | None
    flagged_comments_json: list | None
    started_at: datetime
    completed_at: datetime | None

    model_config = {"from_attributes": True}


class InstagramAuditSummary(BaseModel):
    id: int
    status: str
    score: float | None
    instagram_account_id: str | None
    started_at: datetime
    completed_at: datetime | None

    model_config = {"from_attributes": True}


class InstagramReplyRequest(BaseModel):
    recipient_id: str
    message: str


class InstagramCommentFlagRequest(BaseModel):
    comment_id: str
    hide: bool = True


@router.post(
    "/websites/{website_id}/instagram-audit",
    response_model=InstagramAuditSummary,
    status_code=202,
)
def trigger_instagram_audit(
    website_id: int,
    request: InstagramAuditStart,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> InstagramAudit:
    website = db.get(Website, website_id)
    if website is None:
        raise HTTPException(status_code=404, detail="Website not found")

    _, metadata = load_tenant_credentials("instagram")
    account_id = (
        request.instagram_account_id.strip()
        if request.instagram_account_id
        else metadata.get("account_id") or None
    )
    audit = InstagramAudit(
        website_id=website.id,
        instagram_account_id=account_id,
        status="pending",
    )
    db.add(audit)
    db.commit()
    db.refresh(audit)

    background_tasks.add_task(run_instagram_audit, audit.id, website.id, account_id)

    return audit


@router.get("/websites/{website_id}/instagram-audits", response_model=list[InstagramAuditSummary])
def list_instagram_audits(website_id: int, db: Session = Depends(get_db)) -> list[InstagramAudit]:
    return list(
        db.execute(
            select(InstagramAudit)
            .where(InstagramAudit.website_id == website_id)
            .order_by(InstagramAudit.started_at.desc())
        ).scalars()
    )


@router.get("/instagram-audits/{audit_id}", response_model=InstagramAuditOut)
def get_instagram_audit(audit_id: int, db: Session = Depends(get_db)) -> InstagramAudit:
    audit = db.get(InstagramAudit, audit_id)
    if audit is None:
        raise HTTPException(status_code=404, detail="Instagram audit not found")
    return audit


@router.post("/instagram-audits/reply")
async def reply_to_instagram_message(request: InstagramReplyRequest) -> dict:
    try:
        return await instagram_client.send_text_message(request.recipient_id, request.message)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/instagram-audits/flag-comment")
async def flag_instagram_comment(request: InstagramCommentFlagRequest) -> dict:
    try:
        return await instagram_client.hide_comment(request.comment_id, hidden=request.hide)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
