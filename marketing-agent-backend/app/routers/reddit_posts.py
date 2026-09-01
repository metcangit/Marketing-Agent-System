from datetime import datetime, timezone
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.integrations import reddit_client
from app.models import Client, RedditPost, Website

router = APIRouter(tags=["reddit-posts"])

MAX_EXTRA_KEYWORDS = 4
TOP_N = 10


class RedditSearchRequest(BaseModel):
    keywords: list[str] = []


class RedditPostOut(BaseModel):
    id: int
    reddit_id: str
    title: str
    url: str
    subreddit: str | None
    score: int
    num_comments: int
    created_utc: datetime | None
    matched_query: str | None
    fetched_at: datetime

    model_config = {"from_attributes": True}


def _domain(url: str) -> str:
    netloc = urlparse(url if "//" in url else f"//{url}").netloc.lower()
    return netloc[4:] if netloc.startswith("www.") else netloc


@router.post("/websites/{website_id}/reddit-search", response_model=list[RedditPostOut])
async def search_reddit_posts(
    website_id: int, request: RedditSearchRequest, db: Session = Depends(get_db)
) -> list[RedditPost]:
    website = db.get(Website, website_id)
    if website is None:
        raise HTTPException(status_code=404, detail="Website not found")

    if not reddit_client.is_configured():
        raise HTTPException(
            status_code=400,
            detail=(
                "Reddit API credentials are not configured "
                "(REDDIT_CLIENT_ID/REDDIT_CLIENT_SECRET)."
            ),
        )

    client_row = db.get(Client, website.client_id)
    brand_name = client_row.name if client_row else None

    queries = [f"url:{_domain(website.url)}"]
    if brand_name:
        queries.append(brand_name)
    queries.extend(request.keywords[:MAX_EXTRA_KEYWORDS])

    try:
        posts = await reddit_client.search_posts_multi(queries, limit_per_query=10)
    except reddit_client.RedditClientError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    posts.sort(key=lambda p: p["score"], reverse=True)
    top_posts = posts[:TOP_N]

    stored: list[RedditPost] = []
    for post in top_posts:
        created_utc = (
            datetime.fromtimestamp(post["created_utc"], tz=timezone.utc)
            if post.get("created_utc")
            else None
        )

        existing = db.execute(
            select(RedditPost).where(
                RedditPost.website_id == website_id, RedditPost.reddit_id == post["reddit_id"]
            )
        ).scalar_one_or_none()

        if existing:
            existing.title = post["title"]
            existing.url = post["url"]
            existing.subreddit = post["subreddit"]
            existing.score = post["score"]
            existing.num_comments = post["num_comments"]
            existing.created_utc = created_utc
            existing.matched_query = post["matched_query"]
            existing.fetched_at = datetime.now(timezone.utc)
            stored.append(existing)
        else:
            row = RedditPost(
                website_id=website_id,
                reddit_id=post["reddit_id"],
                title=post["title"],
                url=post["url"],
                subreddit=post["subreddit"],
                score=post["score"],
                num_comments=post["num_comments"],
                created_utc=created_utc,
                matched_query=post["matched_query"],
            )
            db.add(row)
            stored.append(row)

    db.commit()
    for row in stored:
        db.refresh(row)

    stored.sort(key=lambda r: r.score, reverse=True)
    return stored


@router.get("/websites/{website_id}/reddit-posts", response_model=list[RedditPostOut])
def list_reddit_posts(website_id: int, db: Session = Depends(get_db)) -> list[RedditPost]:
    return list(
        db.execute(
            select(RedditPost)
            .where(RedditPost.website_id == website_id)
            .order_by(RedditPost.score.desc())
        ).scalars()
    )
