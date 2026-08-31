from sqlalchemy.orm import Session

from app.models import ApprovalQueue, AuditLog
from app.orchestrator.registry import AGENT_REGISTRY


def execute(agent_name: str, payload: dict, result: dict) -> None:
    """Stub for carrying out an agent's action once it's cleared for execution."""
    pass


async def dispatch(event_type: str, payload: dict, db: Session) -> list[dict]:
    agents = AGENT_REGISTRY.get(event_type, [])
    client_id = payload.get("client_id")
    results: list[dict] = []

    for agent in agents:
        result = await agent.run(payload)
        requires_approval = bool(result.get("requires_approval", False))

        db.add(
            AuditLog(
                agent_name=agent.name,
                client_id=client_id,
                input_json=payload,
                output_json=result,
                status="pending_approval" if requires_approval else "executed",
            )
        )

        if requires_approval:
            db.add(
                ApprovalQueue(
                    agent_name=agent.name,
                    client_id=client_id,
                    payload_json=result,
                )
            )
        else:
            execute(agent.name, payload, result)

        results.append(result)

    db.commit()
    return results
