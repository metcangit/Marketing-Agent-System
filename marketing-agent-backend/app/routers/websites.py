from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.integrations.wp_connector import fetch_pages
from app.models import AuditRun, Client, Website
from app.orchestrator.audit_runner import run_audit
from app.security import encrypt_secret

router = APIRouter(prefix="/websites", tags=["websites"])
# Deliberately a separate prefix, per spec: POST /api/websites/verify-connection.
api_router = APIRouter(prefix="/api/websites", tags=["websites"])


class WebsiteCreate(BaseModel):
    client_id: int | None = None
    client_name: str | None = None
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
    connection_status: str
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


class VerifyConnectionRequest(BaseModel):
    website_id: int
    access_token: str


class VerifyConnectionResponse(BaseModel):
    connection_status: str
    detail: str | None = None


@router.post("", response_model=WebsiteOut, status_code=201)
def create_website(request: WebsiteCreate, db: Session = Depends(get_db)) -> Website:
    try:
        client_id = request.client_id
        if client_id is None:
            client_name = request.client_name.strip() if request.client_name else ""
            if not client_name:
                raise HTTPException(
                    status_code=400,
                    detail="Choose an existing client or enter a client name.",
                )
            client = Client(name=client_name)
            db.add(client)
            db.flush()
            client_id = client.id
        elif db.get(Client, client_id) is None:
            raise HTTPException(status_code=400, detail="Client not found.")

        website = Website(
            client_id=client_id,
            url=request.url,
            cms_type=request.cms_type,
            wp_username=request.wp_username,
            wp_app_password_encrypted=(
                encrypt_secret(request.wp_app_password) if request.wp_app_password else None
            ),
        )
        db.add(website)
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail="Could not create website. Check that the client exists and migrations are up to date.",
        ) from exc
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


@router.delete("/{website_id}", status_code=204)
def delete_website(website_id: int, db: Session = Depends(get_db)) -> None:
    website = db.get(Website, website_id)
    if website is None:
        raise HTTPException(status_code=404, detail="Website not found")

    db.delete(website)
    db.commit()


@api_router.post("/verify-connection", response_model=VerifyConnectionResponse)
async def verify_connection(
    request: VerifyConnectionRequest, db: Session = Depends(get_db)
) -> VerifyConnectionResponse:
    website = db.get(Website, request.website_id)
    if website is None:
        raise HTTPException(status_code=404, detail="Website not found")

    data, error = await fetch_pages(website.url, request.access_token)

    website.access_token_encrypted = encrypt_secret(request.access_token)
    website.connection_status = "connected" if data is not None else "failed"
    db.commit()

    return VerifyConnectionResponse(connection_status=website.connection_status, detail=error)
