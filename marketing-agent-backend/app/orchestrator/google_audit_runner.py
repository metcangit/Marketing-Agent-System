from datetime import datetime, timezone

from app.agents.google_indexing_agent import GoogleIndexingAgent
from app.db import SessionLocal
from app.models import GoogleAudit

_agent = GoogleIndexingAgent()


async def run_google_audit(audit_id: int, website_id: int) -> None:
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
        await _agent.run({"website_id": website_id, "audit_id": audit_id})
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
