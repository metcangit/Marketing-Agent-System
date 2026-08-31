from datetime import datetime, timezone

from app.agents.audit_agent import AuditAgent
from app.db import SessionLocal
from app.models import AuditRun, Website
from app.security import decrypt_secret

_audit_agent = AuditAgent()


async def run_audit(
    audit_run_id: int, website_id: int, target_keywords: list[str] | None = None
) -> None:
    db = SessionLocal()
    try:
        audit_run = db.get(AuditRun, audit_run_id)
        if audit_run is None:
            return

        website = db.get(Website, website_id)
        if website is None:
            audit_run.status = "failed"
            audit_run.completed_at = datetime.now(timezone.utc)
            db.commit()
            return

        audit_run.status = "running"
        db.commit()

        payload = {
            "url": website.url,
            "cms_type": website.cms_type,
            "wp_username": website.wp_username,
            "wp_app_password": (
                decrypt_secret(website.wp_app_password_encrypted)
                if website.wp_app_password_encrypted
                else None
            ),
            "target_keywords": target_keywords or [],
        }

        try:
            result = await _audit_agent.run(payload)
        except Exception:
            audit_run.status = "failed"
            audit_run.completed_at = datetime.now(timezone.utc)
            db.commit()
            raise

        audit_run.status = "completed"
        audit_run.score = result.get("score")
        audit_run.issues_json = result.get("issues")
        audit_run.competitor_gaps_json = result.get("competitor_gaps")
        audit_run.completed_at = datetime.now(timezone.utc)
        db.commit()
    finally:
        db.close()
