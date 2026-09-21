from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import GoogleAudit, Website
from app.orchestrator.brand_competitor_runner import run_brand_competitor_audit
from app.orchestrator.google_audit_runner import run_google_audit

router = APIRouter(tags=["google-audits"])


class GoogleAuditOut(BaseModel):
    id: int
    website_id: int
    status: str
    score: float | None
    issues_json: list | None
    robots_json: dict | None
    sitemap_json: dict | None
    indexing_json: dict | None
    pages_json: list | None
    started_at: datetime
    completed_at: datetime | None

    model_config = {"from_attributes": True}


class GoogleAuditSummary(BaseModel):
    id: int
    status: str
    score: float | None
    started_at: datetime
    completed_at: datetime | None

    model_config = {"from_attributes": True}


class BrandCompetitorAuditStart(BaseModel):
    target_keywords: list[str] = []


class BrandCompetitorAuditOut(BaseModel):
    id: int
    website_id: int
    status: str
    score: float | None
    issues_json: list | dict | None
    indexing_json: dict | None
    pages_json: list | dict | None
    started_at: datetime
    completed_at: datetime | None

    model_config = {"from_attributes": True}


@router.post("/websites/{website_id}/google-audit", response_model=GoogleAuditSummary, status_code=202)
def trigger_google_audit(
    website_id: int, background_tasks: BackgroundTasks, db: Session = Depends(get_db)
) -> GoogleAudit:
    website = db.get(Website, website_id)
    if website is None:
        raise HTTPException(status_code=404, detail="Website not found")

    audit = GoogleAudit(website_id=website.id, status="pending")
    db.add(audit)
    db.commit()
    db.refresh(audit)

    background_tasks.add_task(run_google_audit, audit.id, website.id)

    return audit


@router.post(
    "/websites/{website_id}/brand-competitor-audit",
    response_model=GoogleAuditSummary,
    status_code=202,
)
def trigger_brand_competitor_audit(
    website_id: int,
    background_tasks: BackgroundTasks,
    request: BrandCompetitorAuditStart | None = None,
    db: Session = Depends(get_db),
) -> GoogleAudit:
    website = db.get(Website, website_id)
    if website is None:
        raise HTTPException(status_code=404, detail="Website not found")

    audit = GoogleAudit(
        website_id=website.id,
        status="pending",
        indexing_json={"kind": "brand_competitor_analysis"},
    )
    db.add(audit)
    db.commit()
    db.refresh(audit)

    target_keywords = request.target_keywords if request else []
    background_tasks.add_task(
        run_brand_competitor_audit, audit.id, website.id, target_keywords
    )

    return audit


@router.get("/websites/{website_id}/google-audits", response_model=list[GoogleAuditSummary])
def list_google_audits(website_id: int, db: Session = Depends(get_db)) -> list[GoogleAudit]:
    return list(
        db.execute(
            select(GoogleAudit)
            .where(GoogleAudit.website_id == website_id)
            .order_by(GoogleAudit.started_at.desc())
        ).scalars()
    )


@router.get("/google-audits/{audit_id}", response_model=GoogleAuditOut)
def get_google_audit(audit_id: int, db: Session = Depends(get_db)) -> GoogleAudit:
    audit = db.get(GoogleAudit, audit_id)
    if audit is None:
        raise HTTPException(status_code=404, detail="Google audit not found")
    return audit


@router.get("/brand-competitor-audits/{audit_id}", response_model=BrandCompetitorAuditOut)
def get_brand_competitor_audit(audit_id: int, db: Session = Depends(get_db)) -> GoogleAudit:
    audit = db.get(GoogleAudit, audit_id)
    if audit is None:
        raise HTTPException(status_code=404, detail="Brand competitor audit not found")
    return audit
