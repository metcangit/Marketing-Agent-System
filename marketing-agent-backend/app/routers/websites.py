from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import AuditRun, Website
from app.orchestrator.audit_runner import run_audit
from app.security import encrypt_secret

router = APIRouter(prefix="/websites", tags=["websites"])


class WebsiteCreate(BaseModel):
    client_id: int
    url: str
    cms_type: str
    wp_username: str | None = None
    wp_app_password: str | None = None


class WebsiteOut(BaseModel):
    id: int
    client_id: int
    url: str
    cms_type: str
    wp_username: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class AuditTriggerRequest(BaseModel):
    target_keywords: list[str] = []


class AuditRunOut(BaseModel):
    id: int
    website_id: int
    status: str
    started_at: datetime

    model_config = {"from_attributes": True}


@router.post("", response_model=WebsiteOut, status_code=201)
def create_website(request: WebsiteCreate, db: Session = Depends(get_db)) -> Website:
    website = Website(
        client_id=request.client_id,
        url=request.url,
        cms_type=request.cms_type,
        wp_username=request.wp_username,
        wp_app_password_encrypted=(
            encrypt_secret(request.wp_app_password) if request.wp_app_password else None
        ),
    )
    db.add(website)
    db.commit()
    db.refresh(website)
    return website


@router.post("/{website_id}/audit", response_model=AuditRunOut, status_code=202)
def trigger_audit(
    website_id: int,
    background_tasks: BackgroundTasks,
    request: AuditTriggerRequest | None = None,
    db: Session = Depends(get_db),
) -> AuditRun:
    website = db.get(Website, website_id)
    if website is None:
        raise HTTPException(status_code=404, detail="Website not found")

    audit_run = AuditRun(website_id=website.id, status="pending")
    db.add(audit_run)
    db.commit()
    db.refresh(audit_run)

    target_keywords = request.target_keywords if request else []
    background_tasks.add_task(run_audit, audit_run.id, website.id, target_keywords)

    return audit_run
