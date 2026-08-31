from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db import get_db
from app.orchestrator.dispatcher import dispatch

router = APIRouter(prefix="/internal", tags=["internal"])


class DispatchRequest(BaseModel):
    event_type: str
    payload: dict


@router.post("/dispatch")
async def dispatch_event(request: DispatchRequest, db: Session = Depends(get_db)) -> list[dict]:
    return await dispatch(request.event_type, request.payload, db)
