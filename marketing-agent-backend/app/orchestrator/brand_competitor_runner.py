from datetime import datetime, timezone

from app.agents.brand_competitor_agent import BrandCompetitorAgent
from app.db import SessionLocal
from app.models import GoogleAudit

_agent = BrandCompetitorAgent()


async def run_brand_competitor_audit(
    audit_id: int, website_id: int, target_keywords: list[str]
) -> None:
    db = SessionLocal()
    try:
        audit = db.get(GoogleAudit, audit_id)
        if audit is None:
            return
        audit.status = "running"
        db.commit()
    finally:
        db.close()

    try:
        await _agent.run(
            {
                "audit_id": audit_id,
                "website_id": website_id,
                "target_keywords": target_keywords,
            }
        )
    except Exception:
        db = SessionLocal()
        try:
            audit = db.get(GoogleAudit, audit_id)
            if audit is not None:
                audit.status = "failed"
                audit.completed_at = datetime.now(timezone.utc)
                db.commit()
        finally:
            db.close()
        raise
