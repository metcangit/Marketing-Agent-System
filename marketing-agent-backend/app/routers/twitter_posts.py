from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.twitter_agent import TwitterAgent
from app.agents.twitter_runner import twitter_agent_runner
from app.db import get_db
from app.integrations import shipment_tracking_client, twitter_client
from app.models import Client, TwitterActivity, TwitterPost, Website

router = APIRouter(tags=["twitter-posts"])

MAX_KEYWORDS = 5
_agent = TwitterAgent()


class TwitterSearchRequest(BaseModel):
    keywords: list[str] = []
    topic: str | None = None


class TwitterPostOut(BaseModel):
    id: int
    post_id: str
    author_id: str | None
    text: str
    matched_query: str | None
    is_relevant: bool
    relevance_reason: str | None
    relevance_confidence: float | None
    posted_at: datetime | None
    fetched_at: datetime

    model_config = {"from_attributes": True}


class TwitterAgentStatus(BaseModel):
    running: bool
    website_id: int | None
    username: str | None
    started_at: str | None
    last_polled_at: str | None
    last_error: str | None
    items_stored: int
    poll_interval_seconds: int
    mode: str


class TwitterActivityOut(BaseModel):
    id: int
    event_id: str
    activity_type: str
    author_id: str | None
    author_username: str | None
    text: str
    status: str
    intent: str | None
    intent_confidence: float | None
    awb_number: str | None
    courier: str | None
    tracking_status: str | None
    tracking_json: dict | list | None
    tracking_error: str | None
    analyzed_at: datetime | None
    occurred_at: datetime | None
    stored_at: datetime

    model_config = {"from_attributes": True}


def _stored_posts(db: Session, website_id: int) -> list[TwitterPost]:
    return list(
        db.execute(
            select(TwitterPost)
            .where(TwitterPost.website_id == website_id)
            .order_by(TwitterPost.fetched_at.desc())
        ).scalars()
    )


@router.post("/websites/{website_id}/twitter-search", response_model=list[TwitterPostOut])
async def search_twitter_posts(
    website_id: int, request: TwitterSearchRequest, db: Session = Depends(get_db)
) -> list[TwitterPost]:
    website = db.get(Website, website_id)
    if website is None:
        raise HTTPException(status_code=404, detail="Website not found")

    if not twitter_client.is_read_configured():
        raise HTTPException(
            status_code=400,
            detail="X API credentials are not configured (X_BEARER_TOKEN).",
        )

    client_row = db.get(Client, website.client_id)
    brand_name = client_row.name if client_row else None

    keywords = [keyword.strip() for keyword in request.keywords if keyword and keyword.strip()][:MAX_KEYWORDS]
    if not keywords and brand_name:
        keywords = [brand_name]
    if not keywords:
        raise HTTPException(status_code=400, detail="Provide at least one keyword to search for.")

    topic = request.topic or (f"{brand_name}: {', '.join(keywords)}" if brand_name else ", ".join(keywords))

    try:
        result = await _agent.run(
            {
                "action": "search_posts",
                "website_id": website_id,
                "keywords": keywords,
                "topic": topic,
            }
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    # A search-unavailable issue with zero results means the X API call itself
    # failed (bad/missing credentials, rate limit, etc.) - surface that as an
    # error rather than silently returning whatever was already stored.
    blocking = next(
        (issue for issue in result["issues"] if issue["type"] == "x_search_unavailable"), None
    )
    if blocking and result["posts_found"] == 0:
        raise HTTPException(status_code=502, detail=blocking["detail"])

    return _stored_posts(db, website_id)


@router.get("/websites/{website_id}/twitter-posts", response_model=list[TwitterPostOut])
def list_twitter_posts(website_id: int, db: Session = Depends(get_db)) -> list[TwitterPost]:
    return _stored_posts(db, website_id)


@router.get(
    "/websites/{website_id}/twitter-activities", response_model=list[TwitterActivityOut]
)
def list_twitter_activities(
    website_id: int, activity_type: str | None = None, db: Session = Depends(get_db)
) -> list[TwitterActivity]:
    if db.get(Website, website_id) is None:
        raise HTTPException(status_code=404, detail="Website not found")
    query = select(TwitterActivity).where(TwitterActivity.website_id == website_id)
    if activity_type in {"dm", "comment", "mention"}:
        query = query.where(TwitterActivity.activity_type == activity_type)
    return list(
        db.execute(
            query.order_by(
                TwitterActivity.occurred_at.desc().nullslast(),
                TwitterActivity.stored_at.desc(),
            ).limit(200)
        ).scalars()
    )


@router.post(
    "/websites/{website_id}/twitter-activities/{activity_id}/refresh-tracking",
    response_model=TwitterActivityOut,
)
async def refresh_twitter_activity_tracking(
    website_id: int, activity_id: int, db: Session = Depends(get_db)
) -> TwitterActivity:
    activity = db.get(TwitterActivity, activity_id)
    if activity is None or activity.website_id != website_id:
        raise HTTPException(status_code=404, detail="Activity not found")
    if activity.activity_type not in {"mention", "comment"} or not activity.awb_number:
        raise HTTPException(status_code=400, detail="This activity has no tracking number.")

    try:
        payload = await shipment_tracking_client.track(activity.awb_number)
        activity.tracking_json = payload
        activity.tracking_status = shipment_tracking_client.status_from_payload(payload)
        activity.courier = payload.get("courier") or activity.courier
        activity.tracking_error = None
    except shipment_tracking_client.ShipmentTrackingError as exc:
        activity.tracking_error = str(exc)
    db.commit()
    db.refresh(activity)
    return activity


@router.get("/websites/{website_id}/twitter-agent", response_model=TwitterAgentStatus)
def get_twitter_agent_status(website_id: int, db: Session = Depends(get_db)) -> dict:
    if db.get(Website, website_id) is None:
        raise HTTPException(status_code=404, detail="Website not found")
    return twitter_agent_runner.status()


@router.post("/websites/{website_id}/twitter-agent/start", response_model=TwitterAgentStatus)
async def start_twitter_agent(website_id: int, db: Session = Depends(get_db)) -> dict:
    website = db.get(Website, website_id)
    if website is None:
        raise HTTPException(status_code=404, detail="Website not found")
    if not twitter_client.is_write_configured():
        raise HTTPException(status_code=400, detail="X user-context credentials are not configured.")
    try:
        return await twitter_agent_runner.start(website_id)
    except (twitter_client.TwitterClientError, RuntimeError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/websites/{website_id}/twitter-agent/stop", response_model=TwitterAgentStatus)
async def stop_twitter_agent(website_id: int, db: Session = Depends(get_db)) -> dict:
    if db.get(Website, website_id) is None:
        raise HTTPException(status_code=404, detail="Website not found")
    status = twitter_agent_runner.status()
    if status["running"] and status["website_id"] != website_id:
        raise HTTPException(status_code=409, detail="The X agent is running for another website.")
    return await twitter_agent_runner.stop()
