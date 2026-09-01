from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import AuditRun

router = APIRouter(prefix="/audits", tags=["audits"])


class AuditRunDetail(BaseModel):
    id: int
    website_id: int
    status: str
    score: float | None
    issues_json: list | dict | None
    competitor_gaps_json: list | dict | None
    reddit_json: dict | None
    started_at: datetime
    completed_at: datetime | None

    model_config = {"from_attributes": True}


@router.get("/{run_id}", response_model=AuditRunDetail)
def get_audit_run(run_id: int, db: Session = Depends(get_db)) -> AuditRun:
    audit_run = db.get(AuditRun, run_id)
    if audit_run is None:
        raise HTTPException(status_code=404, detail="Audit run not found")
    return audit_run
