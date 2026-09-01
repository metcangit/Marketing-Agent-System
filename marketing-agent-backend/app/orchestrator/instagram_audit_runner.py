from datetime import datetime, timezone

from app.agents.instagram_audit_agent import InstagramAuditAgent
from app.db import SessionLocal
from app.models import InstagramAudit

_agent = InstagramAuditAgent()


async def run_instagram_audit(audit_id: int, website_id: int, instagram_account_id: str | None) -> None:
    db = SessionLocal()
    try:
        audit = db.get(InstagramAudit, audit_id)
        if audit is None:
            return
        audit.status = "running"
        db.commit()
    finally:
        db.close()

    try:
        await _agent.run(
            {
                "website_id": website_id,
                "audit_id": audit_id,
                "instagram_account_id": instagram_account_id,
            }
        )
    except Exception:
        db = SessionLocal()
        try:
            audit = db.get(InstagramAudit, audit_id)
            if audit is not None:
                audit.status = "failed"
                audit.completed_at = datetime.now(timezone.utc)
                db.commit()
        finally:
            db.close()
        raise
