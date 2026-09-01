from datetime import datetime, timezone

from app.agents.audit_agent import AuditAgent
from app.db import SessionLocal
from app.models import AuditRun

_audit_agent = AuditAgent()


async def run_audit(
    audit_run_id: int, website_id: int, target_keywords: list[str] | None = None
) -> None:
    db = SessionLocal()
    try:
        audit_run = db.get(AuditRun, audit_run_id)
        if audit_run is None:
            return
        audit_run.status = "running"
        db.commit()
    finally:
        db.close()

    try:
        # The agent looks up the Website/Client itself and writes the final
        # result to this audit_runs row when it finishes.
        await _audit_agent.run(
            {
                "audit_run_id": audit_run_id,
                "website_id": website_id,
                "target_keywords": target_keywords or [],
            }
        )
    except Exception:
        db = SessionLocal()
        try:
            audit_run = db.get(AuditRun, audit_run_id)
            if audit_run is not None:
                audit_run.status = "failed"
                audit_run.completed_at = datetime.now(timezone.utc)
                db.commit()
        finally:
            db.close()
        raise
